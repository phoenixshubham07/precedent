# Rules and interpretation

Sources: the PS-01 challenge brief, the workbook's `Readme` and `Access_Rules` sheets, and the
benchmark protocol. Where something is ambiguous, this page states what we implement and the
question to put to the organizers.

## What the brief requires

| Capability | Requirement |
|---|---|
| Context retrieval | Answer from multiple records; show source IDs |
| Authority and history | Distinguish approved decisions from drafts, rumours and superseded records |
| Temporal awareness | Respect the requested as-of time; explain changes and rationale |
| Access and uncertainty | Refuse unauthorized content; acknowledge missing or ambiguous evidence |
| Usable experience | Make evidence and findings accessible to an employee |

Jury test: 16 unseen queries (current and historical, including restricted projects). Values,
rationale and source IDs are compared with a key. **No credit for a query if restricted content
is disclosed.**

## Access rules (from the workbook)

| Viewer role | May read |
|---|---|
| External | nothing |
| Staff | Internal |
| Manager | Internal, Restricted |

Restricted projects in the dataset: P005, P010, P015, P020.

## Our interpretation

| Topic | What we do |
|---|---|
| Authority | Only documents with status `Approved` decide. Meetings confirm and supply rationale. Drafts are proposals. `Unapproved` documents and "not signed off" messages are alternatives. Handover guides and "pilot notes mention" messages are stale echoes. |
| Supersession | Explicit `supersedes_doc` link first. Otherwise a later approved revision replaces earlier decisions. Two unlinked approved decisions with different values are a conflict and are reported as such. |
| Time | A record exists from its timestamp onward; `as_of` is inclusive. Timestamps are naive local time (IST). |
| Access | Applied before anything else. If the viewer can read no record of the project, the answer is a refusal that names no values, records or reasons. Hidden and non-existent records return the same "not found". |
| Evidence | Primary sources: the decision in force, then meetings confirming it. Superseded decisions are listed separately. |
| No decision yet | Reported as `no_approved_decision`, with any pending proposal named as a proposal. |
| Tasks | Status is a current snapshot with no history, so open tasks are reported as present-day attention items, not time-travelled. |

## Open questions for the organizers

Ask at Checkpoint 1 and record the answers here.

1. **Which source IDs does the key expect?** The decision record only, or also the confirming
   meeting and the superseded record? We return the decision and confirming meetings as primary
   sources, and superseded records separately.
   *Answer:* pending.
2. **Historical query before any approval:** is "no approved decision yet; a proposal suggested
   X" the expected answer, or should the draft value be given?
   *Answer:* pending.
3. **Refusals:** may the system confirm that a restricted project exists? We name the project
   (project names are not restricted in the dataset) but nothing else.
   *Answer:* pending.
4. **Roles in the jury set:** will queries use only External, Staff and Manager?
   *Answer:* pending.
