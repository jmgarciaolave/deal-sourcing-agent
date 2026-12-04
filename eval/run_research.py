"""Full test of the research agent: 57 companies, starting from ONLY name + HQ.

The agent researches each company on the web (one research run), then Claude scores the
profile 3 times (majority vote, as in eval/consistency.py). We compare with the searcher's
decisions and with the description-based agent (the searcher's own short descriptions).

    python -m eval.run_research
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import replace

from dealagent.data import ROOT, load_rows, load_thesis, to_company
from dealagent.research import research, score_profile
from dealagent.scoring import LLMScorer, build_scorecard
from eval.run_eval import metrics

RUNS = 3
PRICE_IN, PRICE_OUT = 2.0, 10.0  # Claude Sonnet 5.5 list price, $ per million tokens
CHARS_PER_TOKEN = 4


def vote(decisions):
    return Counter(decisions).most_common(1)[0][0]


def main():
    thesis = load_thesis()
    rows = load_rows()
    truth = [r["screen_label"] for r in rows]
    scorers = [LLMScorer(thesis, run=k) for k in range(RUNS)]

    res_dec, desc_dec, recs, failures = [], [], [], []
    for i, r in enumerate(rows, 1):
        try:
            p = research(int(r["id"]), r["company"], r["hq"])
        except Exception as e:  # one failed company must not stop the batch
            failures.append({"company": r["company"], "error": repr(e)[:200]})
            print(f"[{i}/{len(rows)}] {r['company']}: RESEARCH FAILED {e!r}"[:200], flush=True)
            res_dec.append("review")
            desc_dec.append(vote([build_scorecard(replace(to_company(r), staff_note=""), s, thesis).decision for s in scorers]))
            continue
        cards = [score_profile(p, r["hq"], s, thesis) for s in scorers]
        d = vote([c.decision for c in cards])
        res_dec.append(d)
        desc_dec.append(vote([build_scorecard(replace(to_company(r), staff_note=""), s, thesis).decision for s in scorers]))
        recs.append({"company": r["company"], "hq": r["hq"], "searcher": r["screen_label"], "agent": d,
                     "scores": [c.total for c in cards], "hard_fail": cards[0].hard_fail, "flags": cards[0].flags,
                     "found": p.found, "seconds": p.seconds, "n_tool_calls": len(p.tool_calls),
                     "chars": p.chars, "profile": p.data})
        print(f"[{i}/{len(rows)}] {r['company']}: searcher={r['screen_label']} agent={d} found={p.found} "
              f"tools={len(p.tool_calls)} {p.seconds}s", flush=True)

    m_res, m_desc = metrics(truth, res_dec), metrics(truth, desc_dec)
    chars_in = sum((x["chars"] or {}).get("in", 0) for x in recs)
    chars_out = sum((x["chars"] or {}).get("out", 0) for x in recs)
    measured = sum(1 for x in recs if x["chars"])
    cost = (chars_in / CHARS_PER_TOKEN * PRICE_IN + chars_out / CHARS_PER_TOKEN * PRICE_OUT) / 1e6
    found = sum(x["found"] for x in recs)
    summary = {
        "n": len(rows), "found_on_web": found, "research_failures": failures,
        "research_based": m_res, "description_based": m_desc,
        "mean_seconds": round(sum(x["seconds"] for x in recs) / max(len(recs), 1), 1),
        "mean_tool_calls": round(sum(x["n_tool_calls"] for x in recs) / max(len(recs), 1), 1),
        "research_cost_estimate_usd": {"companies_measured": measured, "total": round(cost, 2),
                                       "per_company": round(cost / max(measured, 1), 3),
                                       "method": "characters sent and received / 4, at list price"},
    }
    (ROOT / "eval" / "research_results.json").write_text(json.dumps({"summary": summary, "companies": recs}, indent=2))

    L = ["# Research agent: 57 companies from name + HQ only\n",
         f"Found and confirmed on the web: {found} of {len(rows)}. Research failures: {len(failures)}.",
         f"Mean time {summary['mean_seconds']} s and {summary['mean_tool_calls']} tool calls per company.",
         f"Research cost estimate: ${summary['research_cost_estimate_usd']['total']} for {measured} companies "
         f"(${summary['research_cost_estimate_usd']['per_company']} each; characters / 4 at list price).\n",
         "| Agent input | Agrees with searcher | Good companies wrongly cut (of 42) | Non-fits caught (of 15) |",
         "|---|---|---|---|"]
    for name, m in [("Searcher's short description (majority of 3)", m_desc), ("Web research from name + HQ (majority of 3)", m_res)]:
        L.append(f"| {name} | {m['accuracy_3class']} | {m['wrongly_excluded_pursue']} | {15 - m['missed_exclusions']} |")
    L += ["", "## Disagreements with the searcher (research agent)\n",
          "| Company | Searcher | Agent | Found | Hard fail / flags |", "|---|---|---|---|---|"]
    for x in recs:
        if x["agent"] != x["searcher"]:
            L.append(f"| {x['company']} | {x['searcher']} | {x['agent']} | {x['found']} | "
                     f"{(x['hard_fail'] or '; '.join(x['flags']) or '')[:120]} |")
    (ROOT / "eval" / "research_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    sys.exit(main())
