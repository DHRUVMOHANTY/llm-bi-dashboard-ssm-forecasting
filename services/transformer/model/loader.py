"""
Model loader for flan-t5-xl (3B params) on RTX 3050 4 GB VRAM.

Loading strategy (in order of preference):

  1. INT4 nf4 — pure GPU, entirely on VRAM (~1.5 GB weights + ~1 GB activations)
       - bnb_4bit_quant_type="nf4" (NormalFloat4): better quality than standard int4
       - bnb_4bit_use_double_quant: adds ~0.4 bit overhead but improves accuracy
       - 2.09 GB VRAM headroom after loading — safe for beam search activations
       - All layers on GPU → no CPU↔GPU transfers during inference → fast

  2. INT8 with CPU offload fallback
       - load_in_8bit_fp32_cpu_offload=True: layers that don't fit GPU go to CPU FP32
       - Slower (CPU↔GPU transfer per offloaded layer) but robust
       - Used only if INT4 fails (shouldn't happen on 4 GB)

  3. CPU-only
       - Slow, but always correct
       - Triggered when CUDA is unavailable or both GPU paths fail

Architecture notes:
  - flan-t5-xl trained on ≤ 512 tokens; inputs beyond this degrade quality
  - bitsandbytes does NOT quantize embeddings/LayerNorm (stay FP16, ~130 MB)
  - With device_map="auto", inputs go to "cuda" — never call .to() on a split model
  - model.eval() is called after load; never call .train() in inference
"""

from __future__ import annotations

import contextlib
import logging

import torch
from transformers import AutoTokenizer, BitsAndBytesConfig, T5ForConditionalGeneration
from transformers.modeling_utils import PreTrainedModel

logger = logging.getLogger(__name__)


@contextlib.contextmanager
def _allow_tie_weights():
    """
    Patch PreTrainedModel.to() to silently absorb the bitsandbytes restriction
    during model loading only.

    Why this is needed:
      transformers 4.44.0 calls .to() on the lm_head during tie_weights() for T5
      models, AFTER bitsandbytes has already quantized and placed all layers on GPU.
      bitsandbytes blocks this .to() call because the model is already correctly
      placed — the call is redundant. We suppress it here during from_pretrained()
      only; after the context exits, PreTrainedModel.to() is restored to its
      original behaviour so any improper .to() calls elsewhere are still caught.
    """
    _original_to = PreTrainedModel.to

    def _patched_to(self, *args, **kwargs):
        try:
            return _original_to(self, *args, **kwargs)
        except ValueError as exc:
            if ".to` is not supported" in str(exc) or "4-bit" in str(exc) or "8-bit" in str(exc):
                return self   # model is already on the right device — safe to no-op
            raise

    PreTrainedModel.to = _patched_to
    try:
        yield
    finally:
        PreTrainedModel.to = _original_to

_MODEL_NAME = "google/flan-t5-xl"
_CACHE_DIR = "/app/model_cache"

_model = None
_tokenizer = None
_device: str = "cpu"
_quantization: str = "none"


def _load_int4() -> T5ForConditionalGeneration:
    """
    INT4 nf4, all layers on GPU 0 — primary path for 4 GB VRAM.

    device_map={"": 0} forces every layer onto GPU 0.
    This is correct because INT4 nf4 model is ~1.5 GB — well within 4.29 GB VRAM.

    Why NOT device_map="auto":
    accelerate calculates layout from unquantized FP16 weights (~6 GB), maps ~60%
    to GPU and the rest to CPU before bitsandbytes quantizes. bitsandbytes then
    rejects the CPU layers (it can only quantize GPU tensors), causing the
    "modules dispatched on CPU" error even though the quantized model fits on GPU.
    """
    logger.info("Loading flan-t5-xl INT4 nf4 — device_map={'': 0} (all on GPU) ...")
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    )
    with _allow_tie_weights():
        return T5ForConditionalGeneration.from_pretrained(
            _MODEL_NAME,
            cache_dir=_CACHE_DIR,
            quantization_config=bnb_config,
            device_map={"": 0},
            low_cpu_mem_usage=True,
        )


def _load_int8_cpu_offload() -> T5ForConditionalGeneration:
    """
    INT8 with explicit max_memory + CPU offload — fallback only.
    max_memory tells accelerate how much GPU is available AFTER quantization
    so it doesn't pre-emptively map layers to CPU based on FP16 size.
    load_in_8bit_fp32_cpu_offload=True handles any layers that still overflow.
    """
    logger.info("Loading flan-t5-xl INT8 + CPU offload fallback ...")
    bnb_config = BitsAndBytesConfig(
        load_in_8bit=True,
        llm_int8_threshold=6.0,
        llm_int8_has_fp16_weight=False,
        load_in_8bit_fp32_cpu_offload=True,
    )
    # Explicit memory map: use 3.5 GB GPU + unlimited CPU RAM
    max_memory = {0: "3500MiB", "cpu": "30GiB"}
    with _allow_tie_weights():
        return T5ForConditionalGeneration.from_pretrained(
            _MODEL_NAME,
            cache_dir=_CACHE_DIR,
            quantization_config=bnb_config,
            device_map="auto",
            max_memory=max_memory,
            low_cpu_mem_usage=True,
        )


def _load_cpu() -> T5ForConditionalGeneration:
    logger.warning("Loading flan-t5-xl on CPU (no CUDA). Inference will be slow.")
    return T5ForConditionalGeneration.from_pretrained(
        _MODEL_NAME,
        cache_dir=_CACHE_DIR,
        torch_dtype=torch.float32,
        low_cpu_mem_usage=True,
    )


def _warmup(model: T5ForConditionalGeneration, tokenizer: AutoTokenizer, device: str) -> None:
    """Pre-allocate CUDA memory to avoid first-request latency spike."""
    try:
        dummy = tokenizer("Explain revenue growth.", return_tensors="pt").to(device)
        with torch.no_grad():
            model.generate(**dummy, max_new_tokens=8)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Model warmup complete.")
    except Exception as e:
        logger.warning(f"Warmup skipped (non-fatal): {e}")


def get_model():
    global _model, _tokenizer, _device, _quantization

    if _model is not None:
        return _model, _tokenizer, _device

    _tokenizer = AutoTokenizer.from_pretrained(
        _MODEL_NAME, cache_dir=_CACHE_DIR, legacy=False
    )

    cuda_ok = torch.cuda.is_available()

    if cuda_ok:
        # Primary: INT4 nf4 — should always fit on 4 GB VRAM
        try:
            _model = _load_int4()
            _device = "cuda"
            _quantization = "int4_nf4"
            vram_used = torch.cuda.memory_allocated() / 1e9
            logger.info(
                f"flan-t5-xl ready: INT4 nf4, device=cuda, "
                f"VRAM allocated={vram_used:.2f} GB"
            )
        except (RuntimeError, torch.cuda.OutOfMemoryError) as e:
            logger.warning(f"INT4 load failed ({e}). Trying INT8 + CPU offload ...")
            torch.cuda.empty_cache()
            try:
                _model = _load_int8_cpu_offload()
                _device = "cuda"
                _quantization = "int8_cpu_offload"
                vram_used = torch.cuda.memory_allocated() / 1e9
                logger.info(
                    f"flan-t5-xl ready: INT8+CPU-offload, device=cuda, "
                    f"VRAM allocated={vram_used:.2f} GB"
                )
            except Exception as e2:
                logger.error(f"GPU load failed ({e2}). Falling back to CPU.")
                torch.cuda.empty_cache()
                _model = _load_cpu()
                _device = "cpu"
                _quantization = "fp32_cpu"
    else:
        _model = _load_cpu()
        _device = "cpu"
        _quantization = "fp32_cpu"

    _model.eval()
    _warmup(_model, _tokenizer, _device)
    return _model, _tokenizer, _device


def get_model_info() -> dict:
    return {
        "model_name": _MODEL_NAME,
        "quantization": _quantization,
        "device": _device,
        "loaded": _model is not None,
        "vram_allocated_gb": round(torch.cuda.memory_allocated() / 1e9, 3) if torch.cuda.is_available() else 0,
        "vram_reserved_gb": round(torch.cuda.memory_reserved() / 1e9, 3) if torch.cuda.is_available() else 0,
    }
