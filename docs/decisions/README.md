# Architecture decision records

One file per decision that is costly to reverse: context, decision, reasons, consequences.
Records are numbered sequentially and never edited after acceptance; a later record supersedes
an earlier one instead.

| ADR | Decision |
|---|---|
| 0001–0004 | PS-04 decisions. Superseded by 0005; preserved at git tag `ps04-final` |
| [0005](0005-switch-to-ps01.md) | Switch from PS-04 to PS-01 |
| [0006](0006-ledger-is-the-source-of-truth.md) | The ledger decides; models assist and are verified |
| [0007](0007-data-and-model-stack.md) | PostgreSQL + pgvector + row-level security; local models on the GPU |
| [0008](0008-models-under-real-constraints.md) | Models chosen under real constraints; a fine-tuned FLAN-T5 parser |
| [0009](0009-evidence-drift-catch-up.md) | Show the noise: evidence profile, drift and catch-up |
| [0010](0010-learned-act-classifier.md) | A learned act classifier, trained on paraphrases, behind the rules |
