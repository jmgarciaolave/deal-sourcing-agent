# Deal-Sourcing Research Agent

MIT 15.071 The AI Edge, Fall 2026, Project 2 (generative and agentic AI). Team 23: Arthur Luetkemeyer,
Jonathan Severns, Jose Manuel Garcia Olave. For: a data or ML engineer at a search fund.

**Start here.** See what the agent produces in `outputs/research_run/research_profiles.md` (every company,
its profile, sources and decision) and `outbox_drafts.json` (draft emails). The headline result is in
`eval/headline.md`; the agent itself is `dealagent/research.py`.

**Problem.** A searcher looking for an aviation-services company to buy exports long company lists from a
sourcing platform. Each name must be researched on the web and judged against the fund's thesis (is it
aviation, recurring revenue, 10 to 60 staff, independent, asset-light): about 20 minutes per company.

**What the agent does.** From **only the name and location** in the export, Claude researches each company
with two tools our code runs (`web_search`, `read_page`), writes a profile with sources, scores it against
`thesis.yaml` three times (majority decides), ranks the list, and drafts owner outreach. Two human
checkpoints are enforced in code: no drafts until the searcher approves the shortlist (`approved.json`),
and drafts stay `pending_human_review`; the agent has no send, pay or write tool. Every search, page read
and score is logged to `trace.jsonl`.

```
export (name, city) -> research agent (Claude + web_search/read_page, <= 8 tool calls) -> profile + sources
  -> scorer (Claude x3, majority) -> rank -> CHECKPOINT 1: searcher approves -> drafts -> CHECKPOINT 2: searcher sends
```

**Results** (57 companies from one real search; label = the searcher's own decision; `eval/headline.md`).
All systems start from name + location only.

| System | Good kept (of 42) | Non-fits caught (of 15) | Balanced accuracy |
|---|---|---|---|
| Always "pursue" | 42 | 0 | 50.0% |
| Keyword rules on the researched profiles | 39 | 6 | 66.4% |
| **Research agent (majority of 3)** | **37** | **11** | **80.7%** |

- Of the 5 good companies not kept, 4 go to review and 1 is dropped but shown to the searcher (the runs
  disagreed): no good company is lost silently. All 57 were found; 10 had a different location than the
  export (e.g. QOCO Systems: Finland, not Florida), which the agent flags (`eval/research_results.md`).
- Impact (`eval/impact.md`): about 71% less searcher time (19 h to 5.5 h for 57 companies, assuming 20 min
  per company by hand and a third of that to check a sourced profile); about $0.04 and 40 s per company.
- Consistency: 11 of 57 decisions change across 3 scoring runs (close calls), hence the majority vote.
- Not used as a result: the searcher's short descriptions in `data/targets.csv`. They were written while
  deciding and carry the verdict ("not aviation", "appears dormant"); scoring them reaches 89.5% but copies
  part of the answer (`eval/reference/`).

**Failure modes.** The scorer follows the thesis literally (a 2 to 10 person firm scored "pursue" because
size weighs 15%; a good repair station was cut because the thesis says "no MROs"); it was generous with two
calibration labs with no clear aviation customers; web facts can be old or contradictory (employee counts
differ by source); the free search rate-limits (retries and a tool budget handle it); labels are one
person's judgment on one search (n = 57), not ground truth.

**Design notes.** The MIT Parley gateway drops built-in server tools: asked to "search", a model answered
from memory and gave three different websites for one firm. So search and page reads run in our code and
Claude calls them by function calling. Guardrails: confirm the company (name and business must match, else
"not found" goes to review, never "pursue"); a location mismatch is flagged; web text is data, not
instructions; names of people, personal profile URLs, emails and phone numbers are removed in code
(`scrub_people`).

**Setup and usage** (Python 3.11+). Put a Parley key in `~/.parley_key.txt` or `PARLEY_API_KEY`
(or set `ANTHROPIC_API_KEY` and `pip install anthropic`).

```bash
pip install -r requirements.txt
python -m dealagent run --export my_export.csv --out outputs/run1             # research, score, shortlist
# edit outputs/run1/approved.json (checkpoint 1), then:
python -m dealagent draft --export my_export.csv --out outputs/run1           # drafts, never sent
python -m eval.run_research && python -m eval.headline && python -m eval.impact # evaluation
python -m pytest -q                                                             # 15 tests, no network
```

Any CSV works: the loader finds the name and location columns ("Company Name", "HQ Location", ...).
`--legacy` runs the first version (scores the export's own descriptions); `eval/reference/` holds its
results, kept only for comparison.
`outputs/research_run/` holds a full sample run (shortlist, `research_profiles.md` with sources, drafts,
trace). Model replies are cached in `.cache/` (not in git); a fresh run searches the live web, so results
can differ.

**Layout.** `dealagent/research.py` (research agent, tools, guardrails) · `scoring.py` (Claude scorer,
rules baseline) · `orchestrator.py` (pipeline, checkpoints, trace) · `outreach.py` (draft-only emails) ·
`data.py` (export loader) · `llm_clients.py` (Parley or Anthropic, cache) · `eval/` · `tests/`.

**Data.** `data/targets.csv`: 57 companies from one searcher's outreach tracker, company-level only, shared
with permission; columns other than name and location are used only as labels. **Use of AI:** Claude was
used heavily to write code and documents; the team reviewed the code and results and is responsible for both.
