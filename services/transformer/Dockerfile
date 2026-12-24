# Transformer inference container — uses official PyTorch image to guarantee CUDA alignment
FROM pytorch/pytorch:2.4.1-cuda12.4-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
# Suppress bitsandbytes and transformers advisory banners in logs
ENV BITSANDBYTES_NOWELCOME=1
ENV TRANSFORMERS_NO_ADVISORY_WARNINGS=1
# Use safetensors format for faster, safer model loading
ENV SAFETENSORS_FAST_GPU=1

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001

# No --reload: the model_cache volume (~6 GB) exhausts WSL2 inotify limits.
# Restart the container manually when changing transformer code.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
