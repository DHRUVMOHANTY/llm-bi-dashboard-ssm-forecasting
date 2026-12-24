#!/usr/bin/env bash
set -e

echo "============================================="
echo " AI BI Platform — GPU Verification"
echo "============================================="
echo ""

echo "[ 1/4 ] Host NVIDIA SMI..."
nvidia-smi
echo ""

echo "[ 2/4 ] Docker NVIDIA runtime test..."
docker run --rm --gpus all nvidia/cuda:12.1.0-base-ubuntu22.04 nvidia-smi
echo ""

echo "[ 3/4 ] CUDA in transformer container..."
docker compose exec transformer python3 -c "
import torch
print(f'  torch version : {torch.__version__}')
print(f'  CUDA available: {torch.cuda.is_available()}')
print(f'  CUDA version  : {torch.version.cuda}')
if torch.cuda.is_available():
    print(f'  GPU device    : {torch.cuda.get_device_name(0)}')
    x = torch.tensor([1.0]).cuda()
    print(f'  Tensor on GPU : {x.device}  PASS')
"
echo ""

echo "[ 4/4 ] CUDA in forecasting container..."
docker compose exec forecasting python3 -c "
import torch
print(f'  torch version : {torch.__version__}')
print(f'  CUDA available: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'  GPU device    : {torch.cuda.get_device_name(0)}')
    x = torch.tensor([1.0]).cuda()
    print(f'  Tensor on GPU : {x.device}  PASS')
"
echo ""

echo "============================================="
echo " GPU verification complete"
echo "============================================="
