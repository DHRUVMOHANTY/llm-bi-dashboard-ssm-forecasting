# Stay on cuda12.4 — devel gives us nvcc for CUDA kernel compilation.
# causal-conv1d <1.4.0 is the last series compatible with torch 2.4.1+cu124.
# mamba-ssm <2.2 accepts that older causal-conv1d without forcing a torch upgrade.
FROM pytorch/pytorch:2.4.1-cuda12.4-cudnn9-devel

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV TORCH_CUDA_ARCH_LIST="8.6"
ENV MAX_JOBS=2
ENV CUDA_HOME=/usr/local/cuda

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    ninja-build \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip packaging

# Pin transformers before mamba-ssm: mamba-ssm<2.2 imports GreedySearchDecoderOnlyOutput
# which was removed in transformers 4.44. Must be installed first so mamba-ssm sees it.
RUN pip install --no-cache-dir "transformers==4.43.4"

# Install kernel packages — pinned ranges prevent torch from being upgraded.
RUN pip install --no-cache-dir --no-build-isolation "causal-conv1d<1.4.0" "mamba-ssm<2.2.0"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8002

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8002", "--reload"]
