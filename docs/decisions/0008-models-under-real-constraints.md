# ADR 0008: Models chosen under real constraints; a fine-tuned FLAN-T5 parser

- **Status:** Accepted. Amends the model table in ADR 0007.
- **Date:** 2026-11-28

## Context

ADR 0007 listed the best open models that fit an 8 GB GPU. At the venue, the network measured
about 0.29 MB/s for most of the afternoon, and the Hugging Face client's Xet transfer stalled at
0 bytes. Plain HTTPS downloads with resume worked, and the network later improved. CUDA PyTorch
(about 3 GB) could not be downloaded at the time, but an existing local Docker image already had
PyTorch 2.9.1 with CUDA 12.8 and Transformers 4.51.

The largest benchmark risk is the jury's 16 unseen queries, whose phrasing we cannot see. The
rule parser gets every slot right on only 68% of held-out phrasings.

## Decision

1. **Fine-tune FLAN-T5-base as the question parser** (question → project as written, attribute,
   ISO date, intent). Train in a GPU container on the existing CUDA image, so no PyTorch download is
   needed; run inference on the CPU or GPU of the API process.
2. **Treat the model as an extractor, never an oracle.** Its project must appear in the question
   (grounding); a deterministic resolver maps the written name to a project; anything invalid
   falls back to the rules.
3. **Call the model only when the rules are unsure.** Exact project and attribute with no unread
   date phrase are parsed by rules alone, at no latency cost.
4. **Use the locally installed Qwen3-4B** (Ollama) wherever a generative model is needed:
   template generation for training data, and the RAG baseline.
5. Embedding, reranker, large-NLI and HHEM models stay planned. Each is added only when it can be
   downloaded, and only with an evaluation showing what it improves.

## Evidence

On 456 test questions using phrasing templates never seen in training, about projects never seen
in training (P015–P020):

| Parser | All slots correct |
|---|---|
| Rules | 68.0% |
| FLAN-T5-small, first dataset | 8.5% (shortcut learning, see the dev log) |
| FLAN-T5-small, fixed dataset | 61.8% |
| **FLAN-T5-base, fixed dataset** | **98.9%** |
| **Hybrid as deployed (gated, grounded, rule fallback)** | **99.1%** |

Training took 264 s on the RTX 5050.

## Consequences

- The parser is an optional dependency (`pip install -e ".[ml]"`); without it, everything works
  on rules.
- Weights are not committed. `scripts/fetch_hf_model.sh` and `scripts/train_parser.sh` reproduce
  them from the committed training data.
- The evaluation scores the exact production code path (`answer.parse_question`), not a copy.
