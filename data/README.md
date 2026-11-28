# Data

`raw/PS01_Missing_Context.xlsx` is the INNOVEDAM 2026 PS-01 participant workbook, copied
unchanged from the official participant pack. All records are fictional and synthetic.

- Do not edit the raw workbook. Derived files go in `data/processed/` and must be reproducible
  from code.
- Never add the organizer-only `JURY_ONLY_Validation.xlsx` or any held-out answer key.
  `.gitignore` blocks files named `JURY_ONLY*`.
- Set `PRECEDENT_DATASET` to point the app at a different workbook with the same schema.
- On evaluation day, run the jury's held-out query sheet with
  `precedent benchmark --queries <file>`.

Contents and analysis: [docs/data.md](../docs/data.md).
