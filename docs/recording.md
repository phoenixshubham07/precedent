# Recording the demo video, and submitting

A step-by-step guide for a 6–7 minute screen recording that follows the jury's 8-minute
structure (problem, architecture, live demo, unseen test), followed by the submission checklist.
For the live presentation and the questions to expect, see [demo.md](demo.md).

## 1. Set up (15 minutes before recording)

**Machine**

1. Close everything you will not show: chat apps, other browser windows, games.
2. Turn on Do Not Disturb: Windows Settings → System → Notifications.
3. Set the display to 1920×1080 at 100–125% scaling.
4. Plug in the laptop. The models run on the GPU, which is slower on battery.

**Start the product.** In PowerShell, from the repo root:

```powershell
.\scripts\demo.ps1
```

Wait for the last line:

```text
READY: every demo step checks out (18/18 pass)
```

The script does the following:

- Keeps WSL awake.
- Starts PostgreSQL in Docker.
- Serves the API from the venv, with the FLAN-T5 parser and HHEM-2.1 on the GPU.
- Checks that Qwen3-4B is available in Ollama.
- Runs the 18 preflight checks.
- Opens the UI and the slides.

If a line says FAIL, fix that line first; see [Troubleshooting](#5-troubleshooting).

**Browser**

1. Use one window with two tabs: `http://127.0.0.1:8000/deck.html` and `http://127.0.0.1:8000/`.
2. Set the zoom to 110% (Ctrl and +).
3. Hide the bookmarks bar (Ctrl+Shift+B).
4. In the UI, pick **Atlas checkout**, role **Staff**, time **Now**.

**Terminal for the unseen-test scene**

1. Open a second PowerShell window.
2. Activate the venv: `.venv\Scripts\activate`.
3. Set the font to 18 pt or larger.
4. Run `cls`.

**Recorder.** OBS Studio is the safest choice.

1. Add a Display Capture source, so it follows you between the browser and the terminal.
2. Add your microphone.
3. Set the output to MP4 at 1080p and 30 fps.
4. Record a 10-second test and play it back. Check that the voice is clear and the text is
   readable.

The Windows 11 Snipping Tool (Win+Shift+R) also records the screen. Xbox Game Bar records only
one window, so it is not suitable here.

**Warm-up.** Run `precedent preflight` once more right before you press record. It also loads
Qwen into memory, so the rewrite in scene 7 takes about 2 seconds instead of about 12.

## 2. The script

Times are targets. The bold numbers are exactly what the product shows, and the preflight checks
them.

### Scene 1 · The problem (0:00–1:00) · slides

Open the deck tab. Show slide 1, then slide 2.

> "When people leave, their decisions stay behind in documents, chats and meetings. Search finds
> those records, but it can't tell an approved decision from a draft, a rumour or an outdated
> copy. In this dataset **240** records state a decision value, and only **40** are right today.
> On **every one** of the 20 projects, the newest record is a wrong one. And **80** records
> contradict a decision after it was made. Those are people still working from the old answer.
> A RAG system answers from whichever record looks most relevant, and here that is usually the
> wrong one."

### Scene 2 · How it works (1:00–2:00) · slides

Show slide 3, "How it works".

> "Four ideas. One: access comes first. PostgreSQL row-level security returns only the rows the
> viewer may read. With no role set, it returns zero rows. Two: every record is classified by
> what it does to knowledge: decision, revision, proposal, rumour, outdated repeat, question.
> Three: a time-aware ledger replays what existed at any moment. Approved documents outrank
> meetings, which outrank proposals, and a later decision replaces an earlier one. Four: models
> help but never decide. A fine-tuned FLAN-T5 reads messy questions. A local Qwen3 can rephrase
> answers, but only if every sentence passes a hallucination detector and a fact lock."

Show slide 4, "Results":

> "We measured it against a typical RAG pipeline on the same questions. RAG got **10 of 20**
> current answers and **4 of 20** historical ones right, and it leaked **all 8** restricted
> questions, even with the user's role in the prompt. Precedent gets 20, 20 and 0 leaks."

### Scene 3 · The ruling (2:00–2:30) · UI, Decisions tab

Switch to the UI tab: Atlas checkout, Staff, Now.

> "Atlas checkout, reading as Staff. The ruling is **Tuesday 10:00**, in force since 8 August,
> set by **D003**. It shows what the decision replaced, why it changed, and the meeting that
> confirmed it."

### Scene 4 · The noise (2:30–3:15) · scroll down

Scroll to **What a search would have shown you**.

> "**Twelve** records state a release window. **Two** of them match the decision. The newest is
> a suggestion nobody approved, and that is the record a RAG system would answer from."

Scroll to **Still in circulation**.

> "And **six** people kept stating something else after the change. Precedent names them and
> drafts the correction notice from the records, not from a model, so the notice cannot invent a
> value."

### Scene 5 · Time travel (3:15–3:45) · timeline

On the timeline, click **D**, then **P**.

> "Go back to 6 August and the answer was **Friday 18:00**. Go back before that and nothing had
> been approved yet. Precedent says so, and names the pending proposal as a proposal, instead of
> guessing."

Click **Now**.

### Scene 6 · Access control (3:45–4:15)

Pick **Ember mobile**, still as Staff.

> "Ember mobile is restricted. Staff get a refusal with nothing inside it: no value, no record
> IDs, no reason. The database enforces this, not just the UI."

Switch the role to **Manager**.

> "A manager gets the answer: **24-hour coverage**."

### Scene 7 · A messy question, verified plain English (4:15–5:00)

Switch back to **Staff** and **Atlas checkout**. Tick **Plain English (verified)**. Type:

```text
why did the launch window for atlas chekout change?
```

> "A typo, and 'launch' instead of 'release'. The fine-tuned FLAN-T5 still reads it as Atlas
> checkout's release window. The ledger answers it, and Qwen3 rephrases it in about two seconds.
> The plain-English version is shown only because every sentence passed HHEM-2.1 and our fact
> lock. When we measured all 40 answers, every rewrite the verifier withheld was genuinely wrong.
> The model had turned 'as of' into an approval date, or invented a time."

If the rewrite is withheld on camera, say this instead:

> "...and here verification withheld it, so you see the cited answer. That's the point: a
> rephrasing that can't be proven never reaches the user."

### Scene 8 · Catch up and handover (5:00–5:40)

Open the **Catch up** tab, as Staff.

> "Back from leave, 7 to 12 August: every decision I'm allowed to see that changed, why, and how
> many people are still on the old value. Four projects I can't see are counted, not shown."

Open the **Handover** tab. Switch to **Manager**, then pick **Staff 01**.

> "And when someone leaves: the projects where only they made decisions, and their open tasks to
> reassign."

### Scene 9 · An unseen test (5:40–6:30) · terminal

Switch to the terminal and run:

```powershell
precedent benchmark --self-check
```

> "On evaluation day the jury gives us questions we haven't seen. This runs the practice sheet
> and a 900-case suite derived independently from the metadata: **900 out of 900**."

Then run:

```powershell
precedent ask "who approved the retention period for Beacon analytics and when?" --role Staff
```

> "Any question, any role, any moment in time, with sources."

### Scene 10 · Engineering (6:30–7:00) · optional

1. Show the GitHub Actions page with green runs.
2. Show the README's Results section.

> "262 tests, a red-team suite with zero leaks on both backends, browser tests, a container
> image, and CI that runs this whole demo script inside the container on every push."

**Close:**

> "Precedent: organizational memory that knows what was decided, when, why, and who is allowed
> to know."

## 3. After recording

1. Watch the whole video once at normal speed. Check that the text is readable and the audio is
   clean.
2. Cut dead time, such as waiting or typing, but don't cut answers: the timing is part of the
   point. Any editor works; Clipchamp ships with Windows 11.
3. Export as MP4 at 1080p.
4. Upload, for example as an unlisted YouTube video or a Drive file shared as "anyone with the
   link". Open the link in a private window to check it plays without signing in.

## 4. Submission checklist

These are the required deliverables from the Challenge Book:

| Required | Minimum requirement | Where it is |
|---|---|---|
| Source repository | Runnable code and commit history from the event window | GitHub `phoenixshubham07/precedent` (renamed from `netrunners`; old links redirect). **The repo is private.** Make it public, or add the judges as collaborators, before you submit the link |
| Working prototype | Local or hosted, with setup instructions, demoed on the released data | Live: https://precedent-black-omega.vercel.app (rules only); full stack: README → Quickstart, `.\scripts\demo.ps1`; container image on GHCR |
| README / architecture | Scope, assumptions, data model, dependencies | [README](../README.md), [architecture.md](architecture.md), [data.md](data.md), [rules.md](rules.md), [decisions/](decisions/) |
| Evaluation evidence | Normal and failure scenarios, metrics, limitations | [evaluation.md](evaluation.md); README → Results and Limitations |
| Contribution and disclosure | Individual roles; third-party libraries, models, tools and reused code | [contributions.md](contributions.md) |

Before you submit:

- [ ] `.\scripts\demo.ps1` ends with 18/18 PASS.
- [ ] Latest CI run on `main` is green, and release `v1.2.0` exists on GitHub.
- [ ] Repository visibility is sorted (public, or the judges invited).
- [ ] Video link plays in a private window.
- [ ] The submission form has the repo link, the video link, and the track, PS-01 "The Missing
      Context".
- [ ] No `JURY_ONLY*` file is anywhere in the repo: `git ls-files | findstr /i jury` prints
      nothing.

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| `docker compose ... failed` | Start WSL: `wsl -d Ubuntu-26.04`, then run `docker ps`, then run the script again |
| Port 8000 is in use | `.\scripts\demo.ps1 -Stop`, then start again |
| WARN `question parser` or `answer verifier` | The models are still loading. Wait a minute and run `precedent preflight` |
| WARN `7 verified rewrite`: Ollama not reachable | Start Ollama. The rest of the demo works; the cited answer is shown |
| Rewrite takes about 12 s | The model was unloaded. Run `precedent preflight` once to warm it up |
| Something breaks mid-recording | Stop and re-record the scene. The screenshots in `docs/img/` show every view |
