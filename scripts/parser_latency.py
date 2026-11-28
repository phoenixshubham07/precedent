"""Measure question-parser latency on this machine (median of 10 warm runs).

python scripts/parser_latency.py [model_dir]
"""

import statistics
import sys
import time

import torch

from precedent.ml.parser_model import T5Parser

model_dir = sys.argv[1] if len(sys.argv) > 1 else "models/parser-flan-t5-base"
p = T5Parser(model_dir)
q = "who signs off on quartz these days"
p.raw([q])  # warm-up
runs = []
for _ in range(10):
    t = time.perf_counter()
    p.raw([q])
    if p.device == "cuda":
        torch.cuda.synchronize()
    runs.append(1000 * (time.perf_counter() - t))
median = statistics.median(runs)
print(f"{sys.platform} {p.device} torch {torch.__version__}: median {median:.0f} ms")
