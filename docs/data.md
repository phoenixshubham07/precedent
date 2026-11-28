# Data notes

All records are synthetic, supplied in `data/raw/PS01_Missing_Context.xlsx`. The organizer-only
validation workbook is never stored here (`.gitignore` blocks `JURY_ONLY*`).

## Sheets

| Sheet | Rows | Contents |
|---|---|---|
| People | 30 | 5 teams (Product, Engineering, Support, Security, Operations); 1 manager and 5 contributors each |
| Projects | 20 | `P001`–`P020` |
| Documents | 100 | 5 per project; status, visibility, `supersedes_doc`, body |
| Messages | 500 | chat 181, email 162, ticket comment 157 |
| Tasks | 50 | Open 20, In progress 16, Done 14; each linked to an approved document |
| Meetings | 20 | One review meeting per project |
| Practice_Queries | 14 | Project, viewer role, question, as-of time |
| Access_Rules | 3 | External: none; Staff: Internal; Manager: Internal + Restricted |

## The decision lifecycle (every project)

Each project has one decision attribute (10 distinct attributes across 20 projects: release
window, retention period, review requirement, retry limit, support coverage, pilot size, approval
owner, export format, rollout region, fallback policy). Each follows the same lifecycle:

| Day | Record | Status | What it says |
|---|---|---|---|
| 0 | Draft proposal | Draft | "Initial proposal: X = A. Subject to review." |
| +1 | Decision record v1 | Approved | "X approved as A for the initial pilot." |
| +2 | Handover guide | Reference | "Historical setup used A; check latest approved record" |
| +4 | Decision record v2 | Approved, supersedes v1 | "Final revision: X is B, replacing A; reason: R." |
| +4, 2 h later | Review meeting | – | "R. The manager confirmed B for X; alternative C remains unapproved." |
| +6 | Working note | Unapproved | "An alternative of C was discussed but not approved." |

Messages around each project add: questions ("Can we confirm X before the handoff?"), rumours
("We should consider C, but it is not signed off"), stale echoes ("Pilot notes mention A"),
evidence pointers ("Please attach evidence from D…") and unrelated noise.

## Why naive retrieval fails here

- The **most recent** document is always the unapproved working note.
- The **most similar** text to "what is the approved X" includes stale echoes of the old value.
- Rumours and stale echoes **outnumber** the decision records: in a typical project, 3 messages
  repeat the rejected alternative and 3 repeat the superseded value, against 1 current decision.
- Four projects are entirely Restricted; any leak of their content scores zero for that query.

## Classification results (rule layer, 2026-11-28)

| Record kind | Acts found |
|---|---|
| Documents (100) | proposal 20, decision 20, revision 20, stale 20, alternative 20; **all 100 agree with their status metadata** |
| Meetings (20) | confirmation 20 |
| Messages (500) | other 268, question 80, alternative 60, stale 60, pointer 32 |

## Practice queries

All 14 ask for the *current* approved value and the reason it changed, at an as-of time two days
after the unapproved working note. Q005 and Q010 come from External viewers on restricted
projects. The jury adds historical as-of times and restricted projects; our metadata-derived
suite covers both (see [evaluation.md](evaluation.md)).
