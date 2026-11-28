#!/bin/sh
# Train and evaluate the question parser in a GPU container.
# Usage (repo root, WSL/Linux): scripts/train_parser.sh <size: small|base> [epochs]
set -eu
size="${1:-small}"
epochs="${2:-10}"
cd "$(dirname "$0")/.."
export ML_IMAGE="${ML_IMAGE:-pytorch/pytorch:2.9.1-cuda12.8-cudnn9-runtime}"
mkdir -p runs
sh scripts/ml_container.sh sh -c "
  python3 -m precedent.ml.jobs train-parser --base-model models/hf/flan-t5-$size \
      --out models/parser-flan-t5-$size --epochs $epochs > /work/runs/train-$size.json &&
  python3 - <<'PY'
import json
d = json.load(open('/work/runs/train-$size.json'))
print('trained in', d['seconds'], 's on', d['device'], '| best validation exact', round(d['best_val_exact'], 3))
for h in d['history']:
    print('  epoch', h['epoch'], 'loss', round(h['train_loss'], 4), 'val_exact', round(h['val_exact'], 3))
PY
  python3 -m precedent.ml.jobs eval-parser --model models/parser-flan-t5-$size
" 2>&1 | grep -v -i -E 'warn|deprecat'
