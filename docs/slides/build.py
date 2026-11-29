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
.lane {{ font-family: JB; font-size: 20px; letter-spacing: .14em; text-transform: uppercase; color: #94a3b8;
         margin: 40px 0 0; display: flex; align-items: center; gap: 14px; }}
.lane b {{ color: #fff; font-weight: 500; }}
.flow.tight {{ margin-top: 16px; }}
.flow.tight .st {{ padding: 24px 24px 22px; }}
.flow.tight .t {{ font-size: 28px; margin: 10px 0 8px; }}
.flow.tight .d {{ font-size: 21px; }}
.flow .st.hl {{ border-color: #3b82f6; background: #0b1424; }}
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


TOTAL = 17


def foot(n: int, label: str) -> str:
    return f"<div class='foot'><span class='wm' style='font-size:18px'><span class='mk'></span>PRECEDENT</span><span>{label}</span><span>{n:02d} / {TOTAL}</span></div>"


SLIDES = [
    # 1 Title
    """
<section class="slide" style="padding-top:200px">
  <div class="wm" style="font-size:34px"><span class="mk" style="width:30px;height:30px;background-size:13px 13px"></span>PRECEDENT
    <span class="mono" style="font-size:22px;color:#3b82f6;font-weight:400">.ledger</span></div>
  <h1 style="margin-top:70px"><span class="dim">Search finds what was said.</span><br>Precedent knows what was decided.</h1>
  <p class="lead">Companies make decisions in documents, chats and meetings. Later, nobody knows which one is the real
    answer. Precedent finds the official answer, shows the proof, and only shows you what you are allowed to see.</p>
  <div class="foot"><span>INNOVEDAM 2026 · Track PS-01 "The Missing Context"</span><span>Team Netrunners</span><span>01 / 17</span></div>
</section>""",
    # 2 One question
    f"""
<section class="slide">
  <div class="k">The problem, in one question</div>
  <h2>&ldquo;What is the release window for Atlas checkout?&rdquo;</h2>
  <p style="font-size:27px;color:#94a3b8;margin:16px 0 0">Release window = the time a new version of the app goes live.</p>
  <div class="tl" style="margin-top:44px">
    <div class="axis"></div>
    <div class="ev" style="left:7%"><div class="lab">4 AUG · D001</div><div class="val">Friday 18:00</div><div class="dot"></div><div class="what">Just an idea,<br>not decided</div></div>
    <div class="ev dec old" style="left:25%"><div class="lab">5 AUG · D002</div><div class="val">Friday 18:00</div><div class="dot"></div><div class="what">Approved&hellip;<br>then changed</div></div>
    <div class="ev dec" style="left:47%"><div class="lab">8 AUG · D003</div><div class="val">Tuesday 10:00</div><div class="dot"></div><div class="what"><b class="good">&#10003; The official answer</b><br>(confirmed in a meeting)</div></div>
    <div class="ev bad" style="left:71%"><div class="lab">10 AUG · D004</div><div class="val">Friday 20:00</div><div class="dot"></div><div class="what">Newest document:<br>nobody approved this</div></div>
    <div class="ev bad" style="left:92%"><div class="lab">11 AUG · M003</div><div class="val">Friday 20:00</div><div class="dot"></div><div class="what">Newest message:<br>just a rumour</div></div>
  </div>
  <p class="lead" style="margin-top:0;font-size:31px">Three different times are going around. The official one is <b class="good">Tuesday 10:00</b>.
    The newest records say <b class="bad">Friday 20:00</b>, but nobody ever approved it. Some people still mentioned the old
    <b>Friday 18:00</b> even after it was changed.</p>
  {foot(2, "Real records from the dataset, project P001")}
</section>""",
    # 3 Every project
    f"""
<section class="slide">
  <div class="k">It happens on every project</div>
  <div style="display:grid;grid-template-columns:1fr 760px;gap:90px;align-items:center;margin-top:34px">
    <div>
      <h2 style="margin-top:0">Most messages give an old or wrong answer.</h2>
      <div class="grid" style="grid-template-columns:1fr 1fr">
        <div><div class="big">240</div><div class="cell-d">documents and messages give an answer (a time, a number, a rule)</div></div>
        <div><div class="big good">40</div><div class="cell-d">of them give today&rsquo;s official answer (white + blue)</div></div>
        <div><div class="big bad">20 / 20</div><div class="cell-d">projects where the newest one is wrong</div></div>
        <div><div class="big bad">80</div><div class="cell-d">times someone said something different after the decision was made</div></div>
      </div>
    </div>
    <div>{matrix()}
      <div class="legend" style="flex-wrap:wrap;gap:14px 30px;font-family:IN;font-size:23px"><span><i style="background:#fff"></i>the official decision</span><span><i style="background:#3b82f6"></i>agrees with it</span><span><i style="background:#ef4444"></i>said later, but different</span><span><i style="background:#2a3447"></i>old or never approved</span></div>
      <p style="font-size:21px;color:#64748b;margin-top:16px">Each column is one project. Each square is one document or message, oldest at the top.</p>
    </div>
  </div>
  {foot(3, "Counted on the hackathon's dataset")}
</section>""",
    # 4 Why search and chatbots fail
    f"""
<section class="slide">
  <div class="k">Why search and chatbots get it wrong</div>
  <h2>They pick what looks newest or most similar.<br><span class="dim">Here, that is usually wrong, and sometimes secret.</span></h2>
  <table>
    <tr><th>We asked both the same questions</th><th>Today&rsquo;s answer</th><th>Past answers</th><th>Secret questions</th></tr>
    <tr><td>A normal chatbot (search + AI)</td><td class="v bad">10 / 20</td><td class="v bad">4 / 20</td><td class="v bad">leaked 8 of 8</td></tr>
    <tr><td>Same chatbot, told who is asking</td><td class="v bad">10 / 20</td><td class="v bad">4 / 20</td><td class="v bad">leaked 8 of 8</td></tr>
    <tr><td><b>Precedent</b></td><td class="v good">20 / 20</td><td class="v good">20 / 20</td><td class="v good">0 leaked</td></tr>
  </table>
  <p class="lead">Telling an AI the rules does not make it follow them. <b>Secret records must be removed before the AI sees anything.</b></p>
  {foot(4, "The chatbot: keyword search, top 5 results, Qwen3-4B")}
</section>""",
    # 5 Our idea
    f"""
<section class="slide">
  <div class="k">Our idea</div>
  <h2>A record book of decisions, not a search engine.</h2>
  <p class="lead">Think of a court clerk. The clerk checks who is asking, reads every file, keeps only the official rulings
    in date order, and answers with the latest official ruling, showing the file it came from.</p>
  <div class="grid" style="grid-template-columns:repeat(4,1fr)">
    <div><div class="num">01</div><div class="cell-t">Check who is asking</div><div class="cell-d">You only get the records your role is allowed to read.</div></div>
    <div><div class="num">02</div><div class="cell-t">Sort every record</div><div class="cell-d">Is it a decision, a change, an idea, a rumour, an old repeat, or a question?</div></div>
    <div><div class="num">03</div><div class="cell-t">Replay in date order</div><div class="cell-d">Approved decisions count. A newer approval replaces an older one.</div></div>
    <div><div class="num">04</div><div class="cell-t">Answer with proof</div><div class="cell-d">The answer, why it changed, and which records prove it.</div></div>
  </div>
  {foot(5, "How Precedent thinks")}
</section>""",
    # 6 Access and labels
    f"""
<section class="slide">
  <div class="k">Steps 1 and 2: who may read, and what each record is</div>
  <div style="display:grid;grid-template-columns:600px 1fr;gap:80px;margin-top:40px">
    <div>
      <h3 style="font-size:44px">Who may read what</h3>
      <table style="margin-top:26px">
        <tr><th>Role</th><th>Can read</th></tr>
        <tr><td class="v">External</td><td>nothing (an outsider)</td></tr>
        <tr><td class="v">Staff</td><td>normal records</td></tr>
        <tr><td class="v">Manager</td><td>normal + secret records</td></tr>
      </table>
      <p style="font-size:25px;line-height:1.5;color:#94a3b8;margin-top:30px">The <b>database itself</b> hides the rows you may not
        read (this is called <b>row-level security</b>). If nobody says who is asking, it shows <b class="good">nothing at all</b>.</p>
    </div>
    <div>
      <h3 style="font-size:44px">What each record is</h3>
      <table style="margin-top:26px;font-size:24px">
        <tr><th>Type</th><th>Example from the data</th></tr>
        <tr><td class="v" style="font-size:28px">Idea</td><td class="quote">"Initial proposal: &hellip; Friday 18:00. Subject to review."</td></tr>
        <tr><td class="v good" style="font-size:28px">Decision</td><td class="quote">"Release window approved as Friday 18:00 &hellip;"</td></tr>
        <tr><td class="v good" style="font-size:28px">Change</td><td class="quote">"Final revision: &hellip; Tuesday 10:00, replacing Friday 18:00 &hellip;"</td></tr>
        <tr><td class="v amber" style="font-size:28px">Not approved</td><td class="quote">"We should consider Friday 20:00, but it is not signed off."</td></tr>
        <tr><td class="v" style="font-size:28px;color:#94a3b8">Old repeat</td><td class="quote">"Pilot notes mention Friday 18:00; check the approved decision."</td></tr>
      </table>
    </div>
  </div>
  {foot(6, "Simple rules first; a small trained AI model (FLAN-T5) helps with messy text")}
</section>""",
    # 7 Ledger replays time
    f"""
<section class="slide">
  <div class="k">Step 3: going back in time</div>
  <h2>Ask about any date. <span class="dim">You get the answer that was true on that date.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div class="num">ON 4 AUG</div><div class="cell-t amber">Nothing decided yet</div><div class="cell-d">Only an idea existed. Precedent says so, instead of guessing.</div></div>
    <div><div class="num">ON 6 AUG</div><div class="cell-t">Friday 18:00</div><div class="cell-d">Approved in D002, the first decision.</div></div>
    <div><div class="num">ON 12 AUG</div><div class="cell-t good">Tuesday 10:00</div><div class="cell-d">D003 changed it and a meeting confirmed it. Friday 20:00 never counts, because nobody approved it.</div></div>
  </div>
  <p class="lead">Four rules, in order: <b>who is asking</b> &rarr; <b>what existed by then</b> &rarr; <b>approved beats suggested</b> &rarr;
    <b>a newer approval replaces an older one</b>. If two approvals disagree, Precedent says <b class="amber">they conflict</b> instead of picking one.</p>
  {foot(7, "Same question, same answer, every time")}
</section>""",
    # 8 Question to answer
    f"""
<section class="slide">
  <div class="k">Steps 4 and 5: from a messy question to an answer with proof</div>
  <div class="flow">
    <div class="st"><div class="num">YOU TYPE</div><div class="t">&ldquo;why did the launch window for atlas chekout change?&rdquo;</div><div class="d">A typo, and "launch" instead of "release".</div></div>
    <div class="st"><div class="num">PRECEDENT UNDERSTANDS</div><div class="t">Atlas checkout · release window · today</div><div class="d">Simple rules first; a small trained AI model when unsure.</div></div>
    <div class="st"><div class="num">THE RECORD BOOK ANSWERS</div><div class="t" style="color:#60a5fa">Tuesday 10:00</div><div class="d">Set by D003, confirmed in meeting N001.</div></div>
  </div>
  <div class="answer" style="margin-top:44px">
    <p style="font-size:27px;line-height:1.55;margin:0;color:#e2e8f0">&ldquo;The release window for Atlas checkout is <b>Tuesday 10:00</b>. It replaced Friday 18:00 on
      8 Aug because the customer&rsquo;s requirements changed. Proof: <b>D003, N001</b>. Not approved, don&rsquo;t use: Friday 20:00.&rdquo;</p>
  </div>
  <p class="lead" style="font-size:30px">The program writes this answer from the record book. <b>No AI writes it, so it cannot make up a time.</b></p>
  {foot(8, "Understanding messy questions: 68% &rarr; 99.1%")}
</section>""",
    # 9 Beyond the answer
    f"""
<section class="slide">
  <div class="k">Step 6: more than one answer</div>
  <h2>Show the confusion, not just the answer.</h2>
  <div class="grid" style="grid-template-columns:repeat(2,1fr)">
    <div><div class="num">SEARCH CHECK</div><div class="cell-t">What a search would show you</div><div class="cell-d">Every record about this decision, marked right or wrong. Atlas checkout: only <b>2 of 12</b> are right.</div></div>
    <div><div class="num">STILL WRONG</div><div class="cell-t">Who is still saying the wrong thing</div><div class="cell-d"><b>6 people</b> kept saying something else after the change. Precedent writes the correction message.</div></div>
    <div><div class="num">CATCH UP</div><div class="cell-t">Back from a holiday?</div><div class="cell-d">Every decision that changed while you were away, and why.</div></div>
    <div><div class="num">HANDOVER</div><div class="cell-t">Someone is leaving?</div><div class="cell-d">The decisions only they made, and the tasks someone else must take over.</div></div>
  </div>
  {foot(9, "All of these use the same record book")}
</section>""",
    # 10 Where AI is
    f"""
<section class="slide">
  <div class="k">Where AI is used, and how we keep it honest</div>
  <h2>The record book decides. <span class="dim">AI only reads and rewords, and is checked.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div style="display:flex;gap:12px">{logo("huggingface-color")}{logo("pytorch")}</div><div class="cell-t">Reads your question</div>
      <div class="cell-d">A small AI model we trained (FLAN-T5).<br>New ways of asking: <b>68% &rarr; 99.1%</b> right</div></div>
    <div><div style="display:flex;gap:12px">{logo("huggingface-color")}{logo("qwen")}</div><div class="cell-t">Reads messy records</div>
      <div class="cell-d">The same kind of model, trained on 574 records reworded by Qwen3.<br>Reworded records: <b>12.6% &rarr; 99.3%</b> right</div></div>
    <div><div style="display:flex;gap:12px">{logo("qwen")}{logo("ollama")}</div><div class="cell-t">Says it in plain English</div>
      <div class="cell-d">Qwen3 rewords the answer; a checker model (HHEM) and our own fact check test every sentence.<br>Wrong times let through: <b>29 of 30 &rarr; 0 of 30</b></div></div>
  </div>
  <p class="lead" style="font-size:30px">All AI runs <b>on our own laptop</b>, every model was <b>tested</b>, and if a check fails you get the original answer with proof.</p>
  {foot(10, "No paid AI service, no internet needed")}
</section>""",
    # 11 Security
    f"""
<section class="slide">
  <div class="k">Keeping secrets safe</div>
  <h2>One leak and you score zero. <span class="dim">So the database guards the secrets.</span></h2>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:80px;margin-top:20px">
    <table>
      <tr><th>Who is asking</th><th>Records they can read</th></tr>
      <tr><td class="v">(nobody said)</td><td class="v good">0</td></tr>
      <tr><td class="v">External</td><td class="v">0</td></tr>
      <tr><td class="v">Staff</td><td class="v">536</td></tr>
      <tr><td class="v">Manager</td><td class="v">670 (all)</td></tr>
    </table>
    <div style="margin-top:46px">
      <div style="display:flex;gap:14px;align-items:center">{logo("postgresql")}<span class="cell-t" style="margin:0">The database checks every row</span></div>
      <p class="cell-d" style="margin-top:26px">We built <b>automatic attack tests</b> that try to trick the app (fake instructions, look-alike
        letters, guessing record IDs) every time we change the code.</p>
      <div class="big good" style="margin-top:26px">0 leaks</div>
      <p class="cell-d" style="margin-top:20px">In a real company your role comes from your <b>login</b>, using a signed token. Fake ones are rejected.</p>
    </div>
  </div>
  {foot(11, "134 secret records, never shown to Staff")}
</section>""",
    # 12 Results
    f"""
<section class="slide">
  <div class="k">Results</div>
  <h2>We measured everything.</h2>
  <table>
    <tr><th>What we checked</th><th>Result</th></tr>
    <tr><td>900 test questions made from the dataset&rsquo;s own facts</td><td class="v good">900 / 900</td></tr>
    <tr><td>Today&rsquo;s and past answers, compared with a normal chatbot (10/20 and 4/20)</td><td class="v good">20/20 · 20/20</td></tr>
    <tr><td>Secret answers leaked: chatbot vs Precedent, and in our attack tests</td><td class="v good">8 vs 0 · 0</td></tr>
    <tr><td>Understanding new ways of asking a question</td><td class="v good">99.1%</td></tr>
    <tr><td>Plain-English answers that passed every check, and time taken</td><td class="v good">36 of 40 · 1.3 s</td></tr>
    <tr><td>Automatic tests run on every code change</td><td class="v good">266</td></tr>
  </table>
  {foot(12, "Anyone can re-run every number from our code")}
</section>""",
    # 13 Search and backend
    f"""
<section class="slide">
  <div class="k">Under the hood: the backend and search</div>
  <h2 style="font-size:62px">What happens when you press <span class="good">Ask</span> or <span class="good">Search</span>.</h2>
  <div class="lane"><b>When you ask a question</b></div>
  <div class="flow tight">
    <div class="st"><div class="num">1 · WEBSITE</div><div class="t">You ask</div><div class="d">The page sends your question and your role to our server.</div></div>
    <div class="st"><div class="num">2 · SERVER</div><div class="t">Who are you?</div><div class="d">FastAPI (Python) gets your role from your login (in the demo: the role you picked), never from the question.</div></div>
    <div class="st hl"><div class="num">3 · DATABASE</div><div class="t">Only your rows</div><div class="d">PostgreSQL hands over only the records your role may read.</div></div>
    <div class="st"><div class="num">4 · RECORD BOOK</div><div class="t">Pick the answer</div><div class="d">Understands the question, replays the decisions, finds the official one.</div></div>
    <div class="st"><div class="num">5 · BACK TO YOU</div><div class="t">Answer + proof</div><div class="d">The answer, why it changed, and the record IDs that prove it.</div></div>
  </div>
  <div class="lane"><b>When you search with words</b></div>
  <div class="flow tight">
    <div class="st"><div class="num">1 · YOU TYPE</div><div class="t">&ldquo;Friday 20:00&rdquo;</div><div class="d">Any words, like a normal search box.</div></div>
    <div class="st hl"><div class="num">2 · ONLY YOUR ROWS</div><div class="t">Search your records only</div><div class="d">Built fresh for your role, so secret records can&rsquo;t even affect the ranking.</div></div>
    <div class="st"><div class="num">3 · RANK</div><div class="t">Best matches first</div><div class="d">BM25, the classic way search engines score how well words match.</div></div>
    <div class="st"><div class="num">4 · LABEL</div><div class="t">Trust or not?</div><div class="d">Each result is tagged: <b class="good">official</b>, <b>replaced</b>, <b class="amber">never approved</b> or <b>old</b>.</div></div>
  </div>
  <p class="lead" style="font-size:29px;margin-top:40px">A normal search shows you the matches. <b>Ours also tells you which ones to believe.</b></p>
  {foot(13, "Python · FastAPI · PostgreSQL (in Docker)")}
</section>""",
    # 14 How it's built
    f"""
<section class="slide">
  <div class="k">How it is built</div>
  <div class="flow" style="margin-top:46px">
    <div class="st"><div class="num">DATA</div><div class="t">Excel file</div><div class="d">100 documents, 500 messages, 20 meetings, 50 tasks</div></div>
    <div class="st"><div class="num">STORE</div><div class="t">PostgreSQL database</div><div class="d">Hides secret rows by role</div></div>
    <div class="st"><div class="num">BRAIN</div><div class="t">The record book</div><div class="d">Python: sorts records, replays time, picks the official answer</div></div>
    <div class="st"><div class="num">AI</div><div class="t">FLAN-T5 · HHEM · Qwen3</div><div class="d">Runs on our laptop; every output checked</div></div>
    <div class="st"><div class="num">WAYS TO USE IT</div><div class="t">4 ways in</div><div class="d">Website, command line, API and AI agents. Same answer everywhere.</div></div>
  </div>
  <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:70px">
    {"".join(f"<div style='display:flex;flex-direction:column;align-items:center;gap:12px;width:112px'>{logo(k)}<span style='font-size:19px;color:#94a3b8;white-space:nowrap'>{n}</span></div>" for k, n in [("python", "Python"), ("fastapi", "FastAPI"), ("postgresql", "PostgreSQL"), ("pytorch", "PyTorch"), ("huggingface-color", "Hugging Face"), ("qwen", "Qwen3"), ("ollama", "Ollama"), ("docker", "Docker"), ("githubactions", "Actions"), ("vercel", "Vercel"), ("pytest", "pytest"), ("playwright", "Playwright")])}
  </div>
  <p class="lead" style="font-size:31px;margin-top:64px">Everything runs on one laptop. The database runs in <b>Docker</b>, the AI runs on the
    <b>graphics card</b>, and Qwen3 runs through <b>Ollama</b>. The same code is also live on <b>Vercel</b> (without the AI) for anyone to try.</p>
  {foot(14, "Free, open-source tools")}
</section>""",
    # 15 Market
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
      <tr><th>Size</th><th>What it means</th></tr>
      <tr><td class="v">$6.7B</td><td><b>Whole market (TAM):</b> what companies worldwide spend each year on tools to find their own information</td></tr>
      <tr><td class="v">$700M</td><td><b>Who we can serve (SAM):</b> India&rsquo;s 5.8 million tech workers &times; $10 a month</td></tr>
      <tr><td class="v good">$3.5M</td><td><b>What we can win in 3 years (SOM):</b> 0.5% of that, about 100 companies of 300 people</td></tr>
    </table>
    </div>
  </div>
  <p class="lead" style="font-size:29px;margin-top:44px">Why they would pay: office workers spend about <b>30% of their day</b> looking for information,
    and on our data the newest message was <b class="bad">wrong on all 20 projects</b>.</p>
  {foot(15, "Sources and assumptions: docs/gtm.md")}
</section>""",
    # 16 Go-to-market
    f"""
<section class="slide">
  <div class="k">How we would sell it</div>
  <h2>Start with a free report. <span class="dim">Grow team by team.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(4,1fr)">
    <div><div class="num">WHO</div><div class="cell-t">Indian tech companies, 200&ndash;2,000 people</div><div class="cell-d">Used by engineering and product teams. Paid for by the head of engineering.</div></div>
    <div><div class="num">HOW WE GET IN</div><div class="cell-t">A free check-up</div><div class="cell-d">Connect your Slack and documents; see which decisions people still get wrong.</div></div>
    <div><div class="num">PRICE</div><div class="cell-t">Free, then $10 per person a month</div><div class="cell-d">Free for up to 25 people. Big companies can run it on their own servers.</div></div>
    <div><div class="num">HOW WE GROW</div><div class="cell-t">Inside Slack, Teams and Jira</div><div class="cell-d">People ask where they already work. Later: banks, health companies and audit teams.</div></div>
  </div>
  <p class="lead" style="font-size:29px;margin-top:48px">Search tools show what was said; Precedent shows <b>the official answer, and who is allowed to know it</b>.
    <span class="dim">Still to build: links to Slack, Confluence, Jira and Google Drive, and testing on real company data.</span></p>
  {foot(16, "The price is our guess, to test with the first customers")}
</section>""",
    # 17 Engineering + close
    f"""
<section class="slide">
  <div class="k">Built like a real product</div>
  <h2>Tested on every change. <span class="dim">Live for anyone to try.</span></h2>
  <div class="grid" style="grid-template-columns:repeat(3,1fr)">
    <div><div style="display:flex;gap:12px">{logo("pytest")}{logo("playwright")}</div><div class="cell-t">266 tests</div><div class="cell-d">Small checks, database checks, attack tests, and a robot browser that clicks through the demo.</div></div>
    <div><div style="display:flex;gap:12px">{logo("githubactions")}{logo("docker")}</div><div class="cell-t">Automatic checks (CI/CD)</div><div class="cell-d">Every time the code changes: style check, tests, build, and a check of every demo step.</div></div>
    <div><div style="display:flex;gap:12px">{logo("vercel")}{logo("github")}</div><div class="cell-t">Live and open</div><div class="cell-d">precedent-black-omega.vercel.app<br>github.com/phoenixshubham07/precedent</div></div>
  </div>
  <p class="lead" style="font-size:40px;margin-top:70px"><span class="dim">Search finds what was said.</span> <b>Precedent knows what was decided.</b></p>
  {foot(17, "Thank you")}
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
