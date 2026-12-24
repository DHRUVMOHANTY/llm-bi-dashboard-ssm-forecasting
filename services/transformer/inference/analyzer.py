from __future__ import annotations

import json
import logging
from typing import Any

import torch

from model.loader import _MODEL_NAME, get_model

logger = logging.getLogger(__name__)

# T5-XL was trained on sequences ≤ 512 tokens.
# Inputs longer than this degrade output quality and increase VRAM pressure.
_MAX_INPUT_TOKENS = 512
_MAX_NEW_TOKENS = 256

# 2 beams: meaningfully better than greedy, safe on 4 GB VRAM.
# 4 beams at flan-t5-xl scale would require ~2 GB of decoder state alone.
_NUM_BEAMS = 2


def _safe_generate(
    model,
    inputs: dict,
    max_new_tokens: int,
    device: str,
) -> torch.Tensor:
    """
    Generate with automatic OOM recovery.
    On OutOfMemoryError: clear cache, drop to greedy (1 beam), retry once.
    """
    generate_kwargs = dict(
        **inputs,
        max_new_tokens=min(max_new_tokens, _MAX_NEW_TOKENS),
        num_beams=_NUM_BEAMS,
        early_stopping=True,
        no_repeat_ngram_size=3,
        length_penalty=1.0,
        repetition_penalty=1.2,
    )
    try:
        with torch.no_grad():
            return model.generate(**generate_kwargs)
    except (RuntimeError, torch.cuda.OutOfMemoryError) as e:
        if "out of memory" in str(e).lower() and device == "cuda":
            logger.warning("OOM during generation — clearing cache and retrying with greedy decoding.")
            torch.cuda.empty_cache()
            generate_kwargs["num_beams"] = 1
            generate_kwargs.pop("early_stopping", None)
            with torch.no_grad():
                return model.generate(**generate_kwargs)
        raise


def generate_text(prompt: str, max_new_tokens: int = 80) -> dict[str, Any]:
    """
    Focused single-prompt text generation for the prompt builder pipeline.
    One call per schema text field.
    """
    model, tokenizer, device = get_model()

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        max_length=_MAX_INPUT_TOKENS,
        truncation=True,
    ).to(device)

    input_token_count = int(inputs["input_ids"].shape[1])

    output_ids = _safe_generate(model, inputs, max_new_tokens, device)
    text = tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()
    output_token_count = int(output_ids.shape[1])

    return {
        "text": text,
        "model": _MODEL_NAME,
        "device": device,
        "input_tokens": input_token_count,
        "output_tokens": output_token_count,
    }


def analyze_dataset(
    dataset_sample: list[dict],
    prompt: str,
    analysis_type: str = "general",
) -> dict[str, Any]:
    model, tokenizer, device = get_model()

    columns = list(dataset_sample[0].keys()) if dataset_sample else []
    n_rows = len(dataset_sample)
    # Only use first 3 rows to stay within 512-token input budget
    sample_str = json.dumps(dataset_sample[:3], indent=2, default=str)

    full_prompt = (
        f"You are a business intelligence analyst. "
        f"Analyze the following dataset and answer the question.\n\n"
        f"Dataset columns: {', '.join(columns)}\n"
        f"Number of rows in sample: {n_rows}\n"
        f"Sample data:\n{sample_str}\n\n"
        f"Question: {prompt}\n\n"
        f"Provide a concise, actionable business insight:"
    )

    inputs = tokenizer(
        full_prompt,
        return_tensors="pt",
        max_length=_MAX_INPUT_TOKENS,
        truncation=True,
    ).to(device)

    output_ids = _safe_generate(model, inputs, _MAX_NEW_TOKENS, device)
    insight = tokenizer.decode(output_ids[0], skip_special_tokens=True)

    return {
        "analysis_type": analysis_type,
        "prompt": prompt,
        "insight": insight,
        "columns_analyzed": columns,
        "rows_in_sample": n_rows,
        "model": _MODEL_NAME,
        "device": device,
    }
