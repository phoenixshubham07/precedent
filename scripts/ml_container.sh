#!/bin/sh
# Run an ML command in a GPU container with the repository mounted.
#
# The container only needs CUDA PyTorch and Transformers. ML_IMAGE selects the image:
# any image with them works, for example the official pytorch/pytorch CUDA runtime images.
# On a slow network, reuse an image that is already present locally.
#
# Usage (from the repo root, inside WSL or Linux):
#   ML_IMAGE=pytorch/pytorch:2.9.1-cuda12.8-cudnn9-runtime scripts/ml_container.sh \
#     python3 -m precedent.ml.jobs train-parser --base-model models/hf/flan-t5-small
set -eu
image="${ML_IMAGE:-pytorch/pytorch:2.9.1-cuda12.8-cudnn9-runtime}"
repo="$(cd "$(dirname "$0")/.." && pwd)"
exec docker run --rm --gpus all \
  -v "$repo:/work" -w /work \
  -v precedent-pip-cache:/root/.cache/pip \
  -e PYTHONPATH=/work/src -e PYTHONUNBUFFERED=1 -e HF_HUB_OFFLINE=1 \
  --entrypoint sh "$image" -c 'pip install -q openpyxl >/dev/null 2>&1 || true; exec "$@"' sh "$@"
