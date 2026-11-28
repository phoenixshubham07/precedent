#!/bin/sh
# Download a Hugging Face model's files over plain HTTPS with resume and retries.
#
# Why not `huggingface_hub`? On some networks its Xet transfer protocol stalls at 0 bytes
# while plain HTTPS works. This script needs only curl and resumes interrupted downloads.
#
# Usage: scripts/fetch_hf_model.sh google/flan-t5-small models/hf/flan-t5-small
set -eu
repo="$1"
dest="$2"
mkdir -p "$dest"
base="https://huggingface.co/$repo/resolve/main"
for f in config.json generation_config.json tokenizer_config.json special_tokens_map.json \
         tokenizer.json spiece.model model.safetensors; do
  echo "fetching $f"
  # -C - resumes a partial file; --retry covers dropped connections on slow networks.
  curl -fL -C - --retry 20 --retry-delay 3 --retry-all-errors --connect-timeout 20 \
       -o "$dest/$f" "$base/$f" || echo "  (skipped $f: not in this repository)"
done
echo "done: $dest"
ls -la "$dest"
