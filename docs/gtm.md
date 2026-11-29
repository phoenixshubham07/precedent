# Go-to-market: who buys Precedent, how big the market is, how we reach it

This is a first go-to-market plan for Precedent as a product, written for the hackathon
presentation. Market figures come from published sources (linked at the end). Where a number
is our own assumption, it says so.

## The one-line pitch

Teams lose track of what they decided. Precedent reads a company's documents, chats and meeting
notes and answers with **the decision in force**, why it changed, and the records that prove it.
It only shows what the person asking may see.

## Why companies would pay

- **Searching is expensive.** IDC estimates that knowledge workers spend about 30% of their day
  (around 2.5 hours) looking for information.
- **Wrong answers cost more than slow ones.** On the released dataset, only 40 of 240 records that
  state a decision were correct today, and on all 20 projects the newest record was wrong.
  Someone who searches and acts on the newest message ships on the wrong day or keeps data too
  long.
- **People leave.** When someone leaves, their decisions stay behind in chat threads. Precedent's
  handover view lists the decisions only that person made.
- **AI assistants make it worse, not better.** We tested a typical "search + AI" chatbot on the
  same questions. It got 10 of 20 current answers right and leaked all 8 restricted answers, even
  when told the user's role.

## Market size: TAM, SAM, SOM

| | What it counts | Size | How it is worked out |
|---|---|---|---|
| **TAM**: total addressable market | Global spending on enterprise search software | **≈ $6.7 billion** (2025), growing about 9% a year to ≈ $14.5 billion by 2034 | IMARC Group estimate. Other firms put 2025 between $5.2B and $7.3B. |
| **SAM**: serviceable available market | Our first region: everyone working in India's tech industry, at our price | **≈ $700 million a year** | 5.8 million employees (NASSCOM, FY2025) × $120 per seat per year (our assumed price, below) |
| **SOM**: serviceable obtainable market | What we can realistically win in three years | **≈ $3.5 million a year** | 0.5% of SAM: about 29,000 seats, for example 100 companies with about 300 seats each |

Context: the wider knowledge management software market is much larger, roughly $15–35 billion in
2025 depending on the research firm. We do not count it in TAM, because Precedent is not a wiki or
a document store. It sits on top of them.

How to read these numbers:

- **TAM** is the whole pie: everything companies spend on finding information inside their own
  systems.
- **SAM** is the slice we can serve with the product we plan to build first: tech companies in
  India, where the founding team is, the hackathon is, and engineering teams already live in chat
  and documents.
- **SOM** is the slice we could actually win in three years with a small team. 0.5% is a
  deliberately cautious share.

## Who we sell to first (the beachhead)

- **Company:** software and IT companies in India with 200 to 2,000 employees, including global
  capability centres (GCCs) of foreign firms. They are large enough to lose track of decisions, and
  small enough to buy without a year-long procurement process.
- **Who feels the pain:** engineering managers, product managers, and new joiners in their first
  month.
- **Who pays:** VP Engineering or CTO. Later, compliance teams, who need "what was the rule on
  6 August, and who could see it?"
- **The trigger moments:** a release goes out on the wrong date, an audit asks for the decision
  history, or a key person resigns.

## Pricing (our assumption, to be tested)

| Plan | Price | For |
|---|---|---|
| **Free** | ₹0, up to 25 users and one workspace | Trying it on one team |
| **Team** | $10 (about ₹850) per user per month | Companies that connect Slack, Confluence or Google Drive |
| **Enterprise** | Custom, self-hosted | Regulated companies: PostgreSQL in their own cloud, models on their own hardware, single sign-on |

For comparison, enterprise search tools such as Glean are reported at roughly $35–75 per user per
month (third-party estimates; Glean does not publish prices). Precedent does one narrower job, so it
is priced well below them.

**The self-hosted plan is a real advantage.** Every model Precedent uses runs locally, so a
company's documents never have to leave its own servers.

## How we reach customers

1. **A free "decision drift audit" (months 0–12).** A company connects one Slack workspace and one
   documents tool. Precedent produces a one-page report: "of the records that state a decision,
   this many are wrong today, and these people are still repeating old answers." The report sells
   the product, because it shows the problem in the company's own data.
2. **Land in one team, then expand (months 6–24).**
   - A Slack and Microsoft Teams app, so people can ask Precedent where they already work.
   - A listing on the Atlassian Marketplace, beside Confluence and Jira.
   - One team's success spreads through the handover and catch-up features, which other teams see.
3. **Regulated industries (months 18–36).** Fintech, healthtech and GCCs, using the self-hosted
   plan. The selling point is the history: "what was the approved rule on any date, who approved
   it, and who could see it".
4. **Partners.** Indian IT services firms that already run knowledge-management projects for
   clients could resell Precedent.

## Competition and how we differ

| Alternative | What it does | Where it falls short for this problem |
|---|---|---|
| Enterprise search (Glean and others) | Finds every record that matches | Shows what was said, not which record is the decision in force |
| AI built into tools (Copilot, Notion AI, Confluence AI) | Answers from search results | Trusts relevant and recent records; our test found 10/20 correct and 8/8 restricted answers leaked |
| Wikis and verified-answer tools | People write the official answer by hand | Someone has to keep them updated, and they go stale |
| Asking a colleague | Works while that person is still at the company | Stops working when they leave |

**Precedent's edge:**
- it tracks **time, authority and access** together, not just text matches;
- every answer cites its records;
- it runs self-hosted.

## What has to be true first (honest gaps)

- **Connectors.** Today Precedent reads one workbook. Selling it needs connectors for Slack,
  Microsoft Teams, Confluence, Jira and Google Drive.
- **Proof on real data.** The 99% figures are on a synthetic dataset. Each early customer would
  label a few hundred of their own records so we can measure accuracy on real writing.
- **Security review.** Enterprise buyers will ask for a SOC 2 report and a penetration test before
  connecting their chat history.

## What we would measure

- Time from connecting a workspace to the first useful answer (target: under one day).
- Weekly active people asking questions.
- Correction notices sent from the drift view, which is a direct count of wrong answers caught.
- Paid conversion after the free audit.

## Sources

- Enterprise search market, $6.7B in 2025, about $14.5B by 2034:
  [IMARC Group, via GII Research](https://www.giiresearch.com/report/imarc1942359-enterprise-search-market-size-share-trends.html).
  Range of other estimates:
  [Coherent Market Insights](https://www.globenewswire.com/news-release/2025/07/15/3115794/0/en/Enterprise-Search-Market-Outlook-2025-2032-Projected-to-Reach-US-14-56-Billion-at-a-CAGR-of-11-1-Coherent-Market-Insights.html),
  [Market Research Future](https://www.marketresearchfuture.com/reports/enterprise-search-market-26448).
- Knowledge management software market:
  [Market Research Future](https://www.marketresearchfuture.com/reports/knowledge-management-software-market-4193),
  [Research and Markets](https://www.researchandmarkets.com/reports/5390468/knowledge-management-software-market-2026-2030).
- India tech workforce, about 5.8 million in FY2025:
  [NASSCOM Strategic Review 2025, via DD News](https://ddnews.gov.in/en/indian-tech-industry-to-hit-300-billion-revenue-in-fy26-workforce-to-reach-5-8-million-in-fy25/).
- Time spent searching for information (IDC):
  [Lucidworks summary of IDC research](https://lucidworks.com/blog/empowering-knowledge-workers-means-embracing-ai),
  [survey round-up](https://cottrillresearch.com/various-survey-statistics-workers-spend-too-much-time-searching-for-information/).
- Glean pricing estimates (third-party):
  [eesel.ai](https://eesel.ai/blog/glean-pricing),
  [Glean docs on per-seat licensing](https://docs.glean.com/glean-enterprise-flex-pricing).
- Precedent's own measurements: [evaluation.md](evaluation.md).
