# Data

`raw/PS04_Before_It_Breaks.xlsx` is the INNOVEDAM 2026 PS-04 participant workbook, copied
unchanged from the official participant pack. All records are fictional and synthetic.

- Do not edit the raw workbook. Derived files go in `data/processed/` and must be reproducible
  from code.
- Never add the organizer-only `JURY_ONLY_Validation.xlsx` or any held-out answer key.
  `.gitignore` blocks files named `JURY_ONLY*`.
- Set `AFTERSHOCK_DATASET` to point the app at a different workbook with the same schema, such as
  the jury's held-out inputs on evaluation day.

Contents and analysis: [docs/data.md](../docs/data.md).
