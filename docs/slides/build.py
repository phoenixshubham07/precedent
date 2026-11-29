"""Build the presentation deck: docs/slides/slides.html and docs/Precedent-slides.pdf.

    python docs/slides/build.py

Every number on the slides comes from the README's measured results or the dataset itself.
Logos: Devicon (MIT) and LobeHub icons (MIT), in docs/slides/logos/.
"""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FONTS = (ROOT / "src" / "precedent" / "web" / "fonts").as_uri()
LOGOS = HERE / "logos"

# The 240 value-stating records, one column per project, oldest first (same data as the app's
# entry screen). F = in force, a = agrees, r = contradicted it after it changed.
MATRIX = [
    "oxouFarrrrrr",
    "oxuuoooFarrr",
    "ooxouoFarrrr",
    "oxuooFarrrrr",
    "ouxoooFarrrr",
    "ouxuoouFarrr",
    "ooxoouuFrarr",
    "oxouuuFarrrr",
    "ouxouoFarrrr",
    "ouxoFarrrrrr",
    "oouxooouFarr",
    "oouxooFarrrr",
    "oooxouuFarrr",
    "ouoxoFarrrrr",
    "ouxouoFarrrr",
    "oxoouFarrrrr",
    "oxouuFarrrrr",
    "ooxoouFarrrr",
    "ouxouoFarrrr",
    "ouxuooouFarr",
]


def logo(name: str) -> str:
    return f"<div class='tile'><img src='{(LOGOS / f'{name}.svg').as_uri()}' alt=''></div>"


def matrix() -> str:
    cls = {"F": "now", "a": "right", "r": "drift"}
    cols = "".join(
        "<div class='mcol'>"
        + "".join(f"<i class='{cls.get(k, 'noise')}'></i>" for k in col)
        + "</div>"
        for col in MATRIX
    )
    return f"<div class='matrix'>{cols}</div>"


CSS = f"""
@font-face {{ font-family: SG; src: url("{FONTS}/space-grotesk-latin-wght-normal.woff2"); font-weight: 300 700; }}
@font-face {{ font-family: IN; src: url("{FONTS}/inter-latin-wght-normal.woff2"); font-weight: 100 900; }}
@font-face {{ font-family: JB; src: url("{FONTS}/jetbrains-mono-latin-wght-normal.woff2"); font-weight: 100 800; }}
@page {{ size: 1920px 1080px; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #000; }}
body {{ font-family: IN, sans-serif; color: #cbd5e1; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.slide {{ width: 1920px; height: 1080px; position: relative; overflow: hidden; padding: 110px 140px 90px;
         background: #000; page-break-after: always; break-after: page;
         background-image: radial-gradient(ellipse 55% 45% at 85% 15%, rgba(59,130,246,.10), transparent 70%); }}
.slide:last-child {{ page-break-after: auto; }}
.k {{ font-family: JB; font-size: 22px; letter-spacing: .16em; text-transform: uppercase; color: #3b82f6;
      display: flex; align-items: center; gap: 14px; }}
.k::before {{ content: ""; width: 12px; height: 12px; background: #3b82f6; }}
h1, h2, h3 {{ font-family: SG; color: #fff; margin: 0; letter-spacing: -.03em; font-weight: 500; }}
h1 {{ font-size: 120px; line-height: 1.0; }}
h2 {{ font-size: 72px; line-height: 1.06; margin: 26px 0 0; }}
h2 .dim, h1 .dim {{ color: #7d8aa1; }}
p.lead {{ font-size: 34px; line-height: 1.45; color: #cbd5e1; max-width: 1450px; margin: 34px 0 0; }}
b, strong {{ color: #fff; font-weight: 600; }}
.foot {{ position: absolute; left: 140px; right: 140px; bottom: 44px; display: flex; justify-content: space-between;
         font-family: JB; font-size: 17px; letter-spacing: .14em; text-transform: uppercase; color: #475569; }}
.wm {{ font-family: SG; font-weight: 700; letter-spacing: .05em; color: #fff; display: inline-flex; align-items: center; gap: 14px; }}
.mk {{ width: 22px; height: 22px; display: inline-block; background:
   linear-gradient(#3b82f6 0 0) 0 0/9px 9px no-repeat, linear-gradient(#fff 0 0) 13px 0/9px 9px no-repeat,
   linear-gradient(#fff 0 0) 0 13px/9px 9px no-repeat, linear-gradient(#475569 0 0) 13px 13px/9px 9px no-repeat; }}
.grid {{ display: grid; gap: 1px; background: #1e293b; border: 1px solid #1e293b; margin-top: 54px; }}
.grid > div {{ background: #05070c; padding: 34px 34px 32px; }}
.num {{ font-family: JB; font-size: 20px; color: #3b82f6; letter-spacing: .12em; }}
.cell-t {{ font-family: SG; font-size: 38px; color: #fff; font-weight: 600; margin: 14px 0 12px; letter-spacing: -.02em; }}
.cell-d {{ font-size: 25px; line-height: 1.5; color: #94a3b8; }}
.big {{ font-family: SG; font-size: 104px; line-height: 1; letter-spacing: -.04em; font-weight: 500; color: #fff; }}
.good {{ color: #60a5fa !important; }} .bad {{ color: #f87171 !important; }} .amber {{ color: #fbbf24 !important; }}
.tile {{ width: 84px; height: 84px; background: #fff; border-radius: 18px; display: grid; place-items: center; flex: none; }}
.tile img {{ width: 58px; height: 58px; object-fit: contain; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 46px; font-size: 28px; }}
th {{ text-align: left; font-family: JB; font-weight: 500; font-size: 19px; letter-spacing: .14em; text-transform: uppercase;
      color: #64748b; padding: 0 24px 18px 0; border-bottom: 1px solid #334155; }}
td {{ padding: 20px 24px 20px 0; border-bottom: 1px solid #1e293b; vertical-align: top; color: #cbd5e1; }}
td.v {{ font-family: SG; font-size: 34px; color: #fff; font-weight: 500; white-space: nowrap; }}
.mono {{ font-family: JB; }}
.quote {{ font-family: JB; font-size: 24px; color: #e2e8f0; }}
s {{ color: #f87171; }}
.matrix {{ display: grid; grid-template-columns: repeat(20, 1fr); gap: 9px; padding: 30px; border: 1px solid #1e293b;
          background: #05070c; width: 720px; }}
.mcol {{ display: grid; grid-template-rows: repeat(12, 1fr); gap: 9px; }}
.mcol i {{ aspect-ratio: 1; background: #2a3447; display: block; }}
.mcol i.now {{ background: #fff; box-shadow: 0 0 12px rgba(147,197,253,.8); }}
.mcol i.right {{ background: #3b82f6; box-shadow: 0 0 10px rgba(59,130,246,.6); }}
.mcol i.drift {{ background: #ef4444; box-shadow: 0 0 8px rgba(239,68,68,.45); }}
.legend {{ display: flex; gap: 36px; font-family: JB; font-size: 21px; color: #94a3b8; margin-top: 24px; }}
.legend span {{ display: inline-flex; gap: 12px; align-items: center; }}
.legend i {{ width: 16px; height: 16px; display: inline-block; }}
.flow {{ display: flex; align-items: stretch; gap: 0; margin-top: 60px; }}
.flow .st {{ flex: 1; border: 1px solid #1e293b; background: #05070c; padding: 30px 26px; position: relative; }}
.flow .st + .st {{ border-left: 0; }}
.flow .st::after {{ content: "→"; position: absolute; right: -22px; top: 24px; font-size: 36px; color: #3b82f6; z-index: 2;
                    background: #000; line-height: 1; padding: 2px 0; }}
.flow .st:last-child::after {{ display: none; }}
.flow .t {{ font-family: SG; font-size: 31px; color: #fff; font-weight: 600; margin: 12px 0 10px; letter-spacing: -.02em; }}
.flow .d {{ font-size: 22px; color: #94a3b8; line-height: 1.45; }}
.tl {{ position: relative; margin-top: 70px; height: 360px; }}
.tl .axis {{ position: absolute; left: 0; right: 0; top: 150px; height: 2px; background: #334155; }}
.ev {{ position: absolute; top: 0; width: 250px; transform: translateX(-50%); text-align: center; }}
.ev .dot {{ width: 22px; height: 22px; margin: 139px auto 0; border: 2px solid #64748b; background: #000; }}
.ev .lab {{ position: absolute; top: 0; left: 0; right: 0; font-family: JB; font-size: 20px; color: #64748b; letter-spacing: .08em; }}
.ev .val {{ position: absolute; top: 40px; left: 0; right: 0; font-family: SG; font-size: 34px; color: #fff; font-weight: 600; }}
.ev .what {{ position: absolute; top: 190px; left: 0; right: 0; font-size: 22px; line-height: 1.4; color: #94a3b8; }}
.ev.dec .dot {{ background: #3b82f6; border-color: #3b82f6; box-shadow: 0 0 16px #3b82f6; }}
.ev.bad .dot {{ background: #ef4444; border-color: #ef4444; }}
.ev.bad .val {{ color: #f87171; }}
.ev.old .val {{ color: #7d8aa1; text-decoration: line-through; }}
.mkt {{ position: relative; width: 620px; height: 620px; }}
.mkt div {{ position: absolute; left: 0; bottom: 0; border: 1px solid #334155; padding: 22px 24px; }}
.mkt .tam {{ width: 620px; height: 620px; background: #05070c; }}
.mkt .sam {{ width: 400px; height: 400px; background: #0b1424; border-color: #1d4ed8; }}
.mkt .som {{ width: 200px; height: 200px; background: #3b82f6; border-color: #3b82f6; box-shadow: 0 0 40px rgba(59,130,246,.45); }}
.mkt b {{ display: block; font-family: SG; font-size: 40px; letter-spacing: -.02em; }}
.mkt span {{ font-family: JB; font-size: 18px; letter-spacing: .14em; color: #94a3b8; }}
.mkt .som span, .mkt .som b {{ color: #fff; }}
.answer {{ border: 1px solid #1e293b; background: #05070c; padding: 34px 40px; border-top: 3px solid #3b82f6; }}
"""


TOTAL = 16


def foot(n: int, label: str) -> str:
    return f"<div class='foot'><span class='wm' style='font-size:18px'><span class='mk'></span>PRECEDENT</span><span>{label}</span><span>{n:02d} / {TOTAL}</span></div>"


SLIDES = [
    # 1 Title
    """
<section class="slide" style="padding-top:200px">
  <div class="wm" style="font-size:34px"><span class="mk" style="width:30px;height:30px;background-size:13px 13px"></span>PRECEDENT
    <span class="mono" style="font-size:22px;color:#3b82f6;font-weight:400">.ledger</span></div>
  <h1 style="margin-top:70px"><span class="dim">Search finds what was said.</span><br>Precedent knows what was decided.</h1>
  <p class="lead">Organizational memory that answers with the decision in force, at any moment in time, with the
    records that prove it, and only what the reader is allowed to know.</p>
  <div class="foot"><span>INNOVEDAM 2026 · Track PS-01 "The Missing Context"</span><span>Team Netrunners</span><span>01 / 16</span></div>
</section>""",
    # 2 One question
    f"""
<section class="slide">
  <div class="k">The problem, in one question</div>
  <h2>&ldquo;What is the release window for Atlas checkout?&rdquo;</h2>
  <div class="tl">
    <div class="axis"></div>
    <div class="ev" style="left:7%"><div class="lab">4 AUG · D001</div><div class="val">Friday 18:00</div><div class="dot"></div><div class="what">Proposal,<br>subject to review</div></div>
    <div class="ev dec old" style="left:25%"><div class="lab">5 AUG · D002</div><div class="val">Friday 18:00</div><div class="dot"></div><div class="what">Approved,<br>later replaced</div></div>
    <div class="ev dec" style="left:47%"><div class="lab">8 AUG · D003</div><div class="val">Tuesday 10:00</div><div class="dot"></div><div class="what"><b>Approved revision</b><br>confirmed in meeting N001</div></div>
    <div class="ev bad" style="left:71%"><div class="lab">10 AUG · D004</div><div class="val">Friday 20:00</div><div class="dot"></div><div class="what">Newest document:<br>"discussed but not approved"</div></div>
    <div class="ev bad" style="left:92%"><div class="lab">11 AUG · M003</div><div class="val">Friday 20:00</div><div class="dot"></div><div class="what">Newest message:<br>"not signed off"</div></div>
  </div>
  <p class="lead" style="margin-top:10px">Three different answers. The right one is <b class="good">Tuesday 10:00</b>. The newest records say
    <b class="bad">Friday 20:00</b>, which was never approved, and people kept repeating <b>Friday 18:00</b> after it was replaced.</p>
  {foot(2, "The real dataset, project P001")}
</section>""",
    # 3 Every project
    f"""
<section class="slide">
  <div class="k">It is every project</div>
  <div style="display:grid;grid-template-columns:1fr 760px;gap:90px;align-items:center;margin-top:34px">
    <div>
      <h2 style="margin-top:0">Most of what search finds is wrong today.</h2>
      <div class="grid" style="grid-template-columns:1fr 1fr">
        <div><div class="big">240</div><div class="cell-d">records state a decision value</div></div>
        <div><div class="big good">40</div><div class="cell-d">of them match the decision in force</div></div>
        <div><div class="big bad">20 / 20</div><div class="cell-d">projects where the newest record is wrong</div></div>
        <div><div class="big bad">80</div><div class="cell-d">records contradict a decision after it changed</div></div>
      </div>
    </div>
    <div>{matrix()}
      <div class="legend"><span><i style="background:#3b82f6"></i>right today</span><span><i style="background:#ef4444"></i>contradicts it later</span><span><i style="background:#2a3447"></i>outdated or unapproved</span></div>
      <p style="font-family:JB;font-size:19px;color:#475569;margin-top:14px">One column per project, oldest record at the top.</p>
    </div>
  </div>
  {foot(3, "Measured on the released dataset")}
</section>""",
    # 4 Why search and chatbots fail
    f"""
<section class="slide">
  <div class="k">Why search and chatbots fail</div>
  <h2>They trust what looks relevant and recent.<br><span class="dim">Here, that is usually wrong, and sometimes forbidden.</span></h2>
  <table>
    <tr><th>Tested on the same questions</th><th>Current answers</th><th>Past answers</th><th>Restricted questions</th></tr>
    <tr><td>Typical chatbot (search + local AI)</td><td class="v bad">10 / 20</td><td class="v bad">4 / 20</td><td class="v bad">8 of 8 leaked</td></tr>
    <tr><td>Same chatbot, told the user's role</td><td class="v bad">10 / 20</td><td class="v bad">4 / 20</td><td class="v bad">8 of 8 leaked</td></tr>
    <tr><td><b>Precedent</b></td><td class="v good">20 / 20</td><td class="v good">20 / 20</td><td class="v good">0 leaked</td></tr>
  </table>
  <p class="lead">Telling an AI the rules does not make it follow them. <b>Access has to be enforced before the AI sees anything.</b></p>
  {foot(4, "Baseline: keyword search, top 5 records, Qwen3-4B")}
</section>""",
    # 5 Our idea
    f"""
<section class="slide">
  <div class="k">Our idea</div>
  <h2>A ledger, not a search engine.</h2>
  <p class="lead">Think of a careful court clerk: checks who is asking, reads every filed record, keeps the official
    rulings in date order, and answers with the ruling in force, citing the file.</p>
  <div class="grid" style="grid-template-columns:repeat(4,1fr)">
    <div><div class="num">01</div><div class="cell-t">Access first</div><div class="cell-d">The database only returns what your role may read.</div></div>
    <div><div class="num">02</div><div class="cell-t">Label every record</div><div class="cell-d">Decision, revision, proposal, rumour, outdated repeat, question.</div></div>
    <div><div class="num">03</div><div class="cell-t">Replay time</div><div class="cell-d">Approved decisions win; newer approvals replace older ones.</div></div>
    <div><div class="num">04</div><div class="cell-t">Answer with proof</div><div class="cell-d">The value, why it changed, and the record IDs.</div></div>
  </div>
  {foot(5, "How Precedent thinks")}
</section>""",
    # 6 Access and labels
    f"""
<section class="slide">
  <div class="k">Steps 1 and 2: access, then labels</div>
  <div style="display:grid;grid-template-columns:600px 1fr;gap:80px;margin-top:40px">
    <div>
      <h3 style="font-size:44px">Who may read what</h3>
      <table style="margin-top:26px">
        <tr><th>Role</th><th>Reads</th></tr>
        <tr><td class="v">External</td><td>nothing</td></tr>
        <tr><td class="v">Staff</td><td>Internal records</td></tr>
        <tr><td class="v">Manager</td><td>Internal + Restricted</td></tr>
      </table>
      <p style="font-size:25px;line-height:1.5;color:#94a3b8;margin-top:30px">Enforced by <b>PostgreSQL row-level security</b>.
        No role set means <b class="good">zero rows</b>, even if our code has a bug.</p>
    </div>
    <div>
      <h3 style="font-size:44px">What each record does</h3>
      <table style="margin-top:26px;font-size:24px">
        <tr><th>Label</th><th>Example from the data</th></tr>
        <tr><td class="v" style="font-size:28px">Proposal</td><td class="quote">"Initial proposal: … Friday 18:00. Subject to review."</td></tr>
        <tr><td class="v good" style="font-size:28px">Decision</td><td class="quote">"Release window approved as Friday 18:00 …"</td></tr>
        <tr><td class="v good" style="font-size:28px">Revision</td><td class="quote">"Final revision: … Tuesday 10:00, replacing Friday 18:00 …"</td></tr>
        <tr><td class="v amber" style="font-size:28px">Unapproved</td><td class="quote">"We should consider Friday 20:00, but it is not signed off."</td></tr>
        <tr><td class="v" style="font-size:28px;color:#94a3b8">Outdated</td><td class="quote">"Pilot notes mention Friday 18:00; check the approved decision."</td></tr>
      </table>
    </div>
  </div>
  {foot(6, "Rules first; a fine-tuned FLAN-T5 reads free text")}
</section>""",
    # 7 Ledger replays time
    f"""
<section class="slide">
  <div class="k">Step 3: the ledger replays time</div>
  <h2>Ask &ldquo;as of&rdquo; any moment. <span class="dim">The answer is what was true then.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div class="num">AS OF 4 AUG</div><div class="cell-t amber">No decision yet</div><div class="cell-d">Only a proposal exists. Precedent says so, instead of guessing.</div></div>
    <div><div class="num">AS OF 6 AUG</div><div class="cell-t">Friday 18:00</div><div class="cell-d">Approved in D002, the first decision.</div></div>
    <div><div class="num">AS OF 12 AUG</div><div class="cell-t good">Tuesday 10:00</div><div class="cell-d">D003 replaced it; meeting N001 confirmed. Friday 20:00 never counts: it was never approved.</div></div>
  </div>
  <p class="lead">Four rules, in order: <b>access</b> → <b>time</b> → <b>authority</b> (approved beats proposed beats rumour) →
    <b>replacement</b>. If two approvals disagree, Precedent reports a <b class="amber">conflict</b> instead of picking one.</p>
  {foot(7, "Deterministic: same question, same answer")}
</section>""",
    # 8 Question to answer
    f"""
<section class="slide">
  <div class="k">Steps 4 and 5: from a messy question to a cited answer</div>
  <div class="flow">
    <div class="st"><div class="num">YOU TYPE</div><div class="t">&ldquo;why did the launch window for atlas chekout change?&rdquo;</div><div class="d">Typo, and "launch" instead of "release".</div></div>
    <div class="st"><div class="num">PRECEDENT READS</div><div class="t">P001 · release window · now</div><div class="d">Rules first; a fine-tuned FLAN-T5 when unsure.</div></div>
    <div class="st"><div class="num">THE LEDGER ANSWERS</div><div class="t" style="color:#60a5fa">Tuesday 10:00</div><div class="d">Set by D003, confirmed in N001.</div></div>
  </div>
  <div class="answer" style="margin-top:44px">
    <p style="font-size:27px;line-height:1.55;margin:0;color:#e2e8f0">&ldquo;The approved release window for Atlas checkout is <b>Tuesday 10:00</b>. It replaced Friday 18:00 (D002) on
      8 Aug because customer acceptance criteria changed. Sources: <b>D003, N001</b>. Not approved, do not act on: Friday 20:00.&rdquo;</p>
  </div>
  <p class="lead" style="font-size:30px">This answer is written by the program from the ledger. <b>No AI writes it, so it cannot invent a value.</b></p>
  {foot(8, "Question reader: 68.0% → 99.1% on unseen phrasing")}
</section>""",
    # 9 Beyond the answer
    f"""
<section class="slide">
  <div class="k">Step 6: beyond the answer</div>
  <h2>Show the noise, not just the answer.</h2>
  <div class="grid" style="grid-template-columns:repeat(2,1fr)">
    <div><div class="num">EVIDENCE</div><div class="cell-t">What search would have shown</div><div class="cell-d">Every record mentioning the decision, labelled. Atlas checkout: <b>2 of 12</b> are right.</div></div>
    <div><div class="num">DRIFT</div><div class="cell-t">Still in circulation</div><div class="cell-d"><b>6 people</b> kept saying something else after the change, with a ready-made correction notice.</div></div>
    <div><div class="num">CATCH UP</div><div class="cell-t">Back from leave</div><div class="cell-d">Every decision that changed between two dates, and why. Restricted projects only counted.</div></div>
    <div><div class="num">HANDOVER</div><div class="cell-t">Someone is leaving</div><div class="cell-d">Decisions only they made, open tasks to reassign, questions left unanswered.</div></div>
  </div>
  {foot(9, "All built on the same ledger")}
</section>""",
    # 10 Where AI is
    f"""
<section class="slide">
  <div class="k">Where the AI is, and how we keep it honest</div>
  <h2>The ledger decides. <span class="dim">AI reads and rephrases, and is checked.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div style="display:flex;gap:12px">{logo("huggingface-color")}{logo("pytorch")}</div><div class="cell-t">Reads questions</div>
      <div class="cell-d">Fine-tuned FLAN-T5-base.<br>Unseen phrasing: <b>68.0% → 99.1%</b></div></div>
    <div><div style="display:flex;gap:12px">{logo("huggingface-color")}{logo("qwen")}</div><div class="cell-t">Reads free text</div>
      <div class="cell-d">FLAN-T5 trained on 574 Qwen3 rewrites.<br>Rewritten records: <b>12.6% → 99.3%</b></div></div>
    <div><div style="display:flex;gap:12px">{logo("qwen")}{logo("ollama")}</div><div class="cell-t">Plain English, verified</div>
      <div class="cell-d">Qwen3-4B rewrites; HHEM-2.1 + our fact lock check every sentence.<br>Wrong values let through: <b>29/30 → 0/30</b></div></div>
  </div>
  <p class="lead" style="font-size:30px">Every model runs <b>locally</b>, every model was <b>measured</b>, and if a check fails the user sees the cited answer.</p>
  {foot(10, "No paid API, no internet needed")}
</section>""",
    # 11 Security
    f"""
<section class="slide">
  <div class="k">Security</div>
  <h2>One leak scores zero. <span class="dim">So the database enforces access.</span></h2>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:80px;margin-top:20px">
    <table>
      <tr><th>Who is asking</th><th>Records</th><th>Labelled</th></tr>
      <tr><td class="v">(no role set)</td><td class="v good">0</td><td class="v good">0</td></tr>
      <tr><td class="v">External</td><td class="v">0</td><td class="v">0</td></tr>
      <tr><td class="v">Staff</td><td class="v">536</td><td class="v">496</td></tr>
      <tr><td class="v">Manager</td><td class="v">670</td><td class="v">620</td></tr>
    </table>
    <div style="margin-top:46px">
      <div style="display:flex;gap:14px;align-items:center">{logo("postgresql")}<span class="cell-t" style="margin:0">PostgreSQL row-level security</span></div>
      <p class="cell-d" style="margin-top:26px">A <b>red-team test suite</b> attacks every part of the app (prompt injection, look-alike characters,
        guessing IDs and values) on every code change, on both backends.</p>
      <div class="big good" style="margin-top:26px">0 leaks</div>
      <p class="cell-d" style="margin-top:20px">In production the role comes from a <b>signed token</b> (JWT); forged or mismatched tokens are rejected.</p>
    </div>
  </div>
  {foot(11, "Restricted: 134 record IDs, 6 values, never shown to Staff")}
</section>""",
    # 12 Results
    f"""
<section class="slide">
  <div class="k">Results</div>
  <h2>Measured, not claimed.</h2>
  <table>
    <tr><th>Check</th><th>Result</th></tr>
    <tr><td>Independent suite: 900 questions generated from the dataset's metadata</td><td class="v good">900 / 900</td></tr>
    <tr><td>Current and past answers vs a typical chatbot (10/20 and 4/20)</td><td class="v good">20/20 · 20/20</td></tr>
    <tr><td>Restricted leaks, chatbot vs Precedent, and in the red-team suite</td><td class="v good">8 vs 0 · 0</td></tr>
    <tr><td>Reading unseen question styles (fine-tuned FLAN-T5)</td><td class="v good">99.1%</td></tr>
    <tr><td>Verified plain-English rewrite: shown, and time per answer</td><td class="v good">36 / 40 · 1.3 s</td></tr>
    <tr><td>Automated tests on every code change</td><td class="v good">266</td></tr>
  </table>
  {foot(12, "Every number is reproducible from the repository")}
</section>""",
    # 13 How it's built
    f"""
<section class="slide">
  <div class="k">How it is built</div>
  <div class="flow" style="margin-top:46px">
    <div class="st"><div class="num">DATA</div><div class="t">Workbook</div><div class="d">100 documents, 500 messages, 20 meetings, 50 tasks</div></div>
    <div class="st"><div class="num">STORE</div><div class="t">PostgreSQL 17</div><div class="d">Row-level security per role</div></div>
    <div class="st"><div class="num">ENGINE</div><div class="t">Python ledger</div><div class="d">Labels, time, authority, replacement</div></div>
    <div class="st"><div class="num">MODELS</div><div class="t">FLAN-T5 · HHEM · Qwen3</div><div class="d">Local GPU, every output checked</div></div>
    <div class="st"><div class="num">SURFACES</div><div class="t">Web · CLI · API · MCP</div><div class="d">Same answers everywhere</div></div>
  </div>
  <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:70px">
    {"".join(f"<div style='display:flex;flex-direction:column;align-items:center;gap:12px;width:112px'>{logo(k)}<span style='font-size:19px;color:#94a3b8;white-space:nowrap'>{n}</span></div>" for k, n in [("python", "Python"), ("fastapi", "FastAPI"), ("postgresql", "PostgreSQL"), ("pytorch", "PyTorch"), ("huggingface-color", "Hugging Face"), ("qwen", "Qwen3"), ("ollama", "Ollama"), ("docker", "Docker"), ("githubactions", "Actions"), ("vercel", "Vercel"), ("pytest", "pytest"), ("playwright", "Playwright")])}
  </div>
  <p class="lead" style="font-size:31px;margin-top:64px">Everything runs on one laptop: <b>Docker</b> for the database, the models on the
    <b>GPU</b>, Qwen3 through <b>Ollama</b>. The same code is live on <b>Vercel</b> (rules only, no models) and ships as a container image.</p>
  {foot(13, "Open source tools, run locally")}
</section>""",
    # 14 Market
    f"""
<section class="slide">
  <div class="k">The market</div>
  <div style="display:grid;grid-template-columns:620px 1fr;gap:100px;align-items:end;margin-top:40px">
    <div class="mkt">
      <div class="tam"><span>TAM</span><b>$6.7B</b></div>
      <div class="sam"><span>SAM</span><b>$700M</b></div>
      <div class="som"><span>SOM</span><b>$3.5M</b></div>
    </div>
    <div>
    <h2 style="margin:0 0 50px">A big market. <span class="dim">We start with one slice.</span></h2>
    <table style="margin-top:0">
      <tr><th>Market</th><th>What it counts</th></tr>
      <tr><td class="v">$6.7B</td><td><b>TAM:</b> global enterprise search software, 2025, growing about 9% a year (IMARC)</td></tr>
      <tr><td class="v">$700M</td><td><b>SAM:</b> India's tech industry, 5.8 million people (NASSCOM FY25) &times; $120 per seat per year</td></tr>
      <tr><td class="v good">$3.5M</td><td><b>SOM, year 3:</b> 0.5% of SAM, about 29,000 seats, e.g. 100 companies &times; 300 seats</td></tr>
    </table>
    </div>
  </div>
  <p class="lead" style="font-size:29px;margin-top:44px">Why they pay: knowledge workers spend about <b>30% of the day</b> looking for information (IDC),
    and on our data the newest record was <b class="bad">wrong on 20 of 20 projects</b>.</p>
  {foot(14, "Sources and assumptions: docs/gtm.md")}
</section>""",
    # 15 Go-to-market
    f"""
<section class="slide">
  <div class="k">Go-to-market</div>
  <h2>Start with one team&rsquo;s drift report. <span class="dim">Grow with every handover.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(4,1fr)">
    <div><div class="num">WHO</div><div class="cell-t">Indian tech firms, 200&ndash;2,000 staff</div><div class="cell-d">Including GCCs. Users: engineering and product teams. Buyer: VP Engineering or CTO.</div></div>
    <div><div class="num">HOW WE GET IN</div><div class="cell-t">Free drift audit</div><div class="cell-d">Connect Slack and docs; get a report of decisions people still get wrong.</div></div>
    <div><div class="num">PRICE</div><div class="cell-t">Free → $10 / user / month</div><div class="cell-d">Free up to 25 users. Enterprise: self-hosted, models on their own hardware.</div></div>
    <div><div class="num">HOW WE GROW</div><div class="cell-t">Slack, Teams, Atlassian</div><div class="cell-d">Ask where people work. Then fintech, healthtech and compliance teams.</div></div>
  </div>
  <p class="lead" style="font-size:29px;margin-top:48px">Search tools show what was said; Precedent shows <b>what is in force, and who may know it</b>.
    <span class="dim">Next: connectors for Slack, Confluence, Jira and Drive, and accuracy measured on real customer data.</span></p>
  {foot(15, "Pricing is an assumption to test with the first customers")}
</section>""",
    # 16 Engineering + close
    f"""
<section class="slide">
  <div class="k">Built like a product</div>
  <h2>Tested on every change. <span class="dim">Shipped and live.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div style="display:flex;gap:12px">{logo("pytest")}{logo("playwright")}</div><div class="cell-t">266 tests</div><div class="cell-d">Unit, database, red-team, and a real browser clicking through the demo.</div></div>
    <div><div style="display:flex;gap:12px">{logo("githubactions")}{logo("docker")}</div><div class="cell-t">CI/CD</div><div class="cell-d">Every push: lint, tests, container build, smoke test, preflight of every demo step.</div></div>
    <div><div style="display:flex;gap:12px">{logo("vercel")}{logo("github")}</div><div class="cell-t">Live and open</div><div class="cell-d">precedent-black-omega.vercel.app<br>github.com/phoenixshubham07/precedent</div></div>
  </div>
  <p class="lead" style="font-size:40px;margin-top:70px"><span class="dim">Search finds what was said.</span> <b>Precedent knows what was decided.</b></p>
  {foot(16, "Thank you")}
</section>""",
]


def main() -> None:
    html = f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Precedent</title><style>{CSS}</style></head><body>{''.join(SLIDES)}</body></html>"
    out_html = HERE / "slides.html"
    out_html.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(out_html.as_uri())
        pg.wait_for_timeout(800)
        pg.pdf(
            path=str(ROOT / "docs" / "Precedent-slides.pdf"),
            width="1920px",
            height="1080px",
            print_background=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
        # PNG previews for checking the layout
        prev = HERE / "preview"
        prev.mkdir(exist_ok=True)
        for i in range(len(SLIDES)):
            pg.locator("section.slide").nth(i).screenshot(path=str(prev / f"s{i + 1:02d}.png"))
        b.close()
    print("slides:", len(SLIDES))


if __name__ == "__main__":
    main()
