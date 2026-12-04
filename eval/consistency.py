"""REFERENCE ONLY (scores the searcher's own descriptions, which carry the verdict; see README).

Consistency: run the Claude scorer 3 times on the same 57 companies (notes withheld, temperature 0)
and check how much the decisions and scores move between runs.

    python -m eval.consistency
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from statistics import mean

from dealagent.data import ROOT, load_rows, load_thesis, to_company
from dealagent.scoring import LLMScorer, build_scorecard
from eval.run_eval import metrics

RUNS = 3


def main() -> dict:
    thesis = load_thesis()
    rows = load_rows()
    truth = [r["screen_label"] for r in rows]
    companies = [replace(to_company(r), staff_note="") for r in rows]

    runs = []
    for run in range(RUNS):
        scorer = LLMScorer(thesis, run=run)
        runs.append([build_scorecard(c, scorer, thesis) for c in companies])

    per_run = [metrics(truth, [k.decision for k in cards]) for cards in runs]
    unstable = []
    for i, c in enumerate(companies):
        decisions = [cards[i].decision for cards in runs]
        scores = [cards[i].total for cards in runs]
        if len(set(decisions)) > 1:
            unstable.append({"company": c.company, "searcher": truth[i], "decisions": decisions, "scores": scores})
    spread = [max(cards[i].total for cards in runs) - min(cards[i].total for cards in runs)
              for i in range(len(companies))]
    # majority vote over the runs: the decision a cautious deployment would use
    vote = [Counter(cards[i].decision for cards in runs).most_common(1)[0][0] for i in range(len(companies))]

    out = {"runs": RUNS, "per_run": per_run, "majority_vote": metrics(truth, vote),
           "companies_with_changing_decision": len(unstable), "unstable": unstable,
           "mean_score_spread": round(mean(spread), 1), "max_score_spread": round(max(spread), 1)}

    L = ["# Consistency: Claude scorer, 3 runs (notes withheld, temperature 0)\n",
         "| Run | 3-class accuracy | Wrongly excluded (of 42 pursued) | Exclusions caught (of 15) |", "|---|---|---|---|"]
    for i, m in enumerate(per_run, 1):
        L.append(f"| {i} | {m['accuracy_3class']} | {m['wrongly_excluded_pursue']} | {15 - m['missed_exclusions']} |")
    v = out["majority_vote"]
    L.append(f"| Majority of 3 | {v['accuracy_3class']} | {v['wrongly_excluded_pursue']} | {15 - v['missed_exclusions']} |")
    L += ["", f"Companies whose decision changed between runs: {len(unstable)} of {len(companies)}.",
          f"Score spread across runs (0-100 scale): mean {out['mean_score_spread']}, max {out['max_score_spread']}.", ""]
    if unstable:
        L += ["| Company | Searcher | Decisions (runs 1-3) | Scores |", "|---|---|---|---|"]
        L += [f"| {u['company']} | {u['searcher']} | {', '.join(u['decisions'])} | {', '.join(map(str, u['scores']))} |"
              for u in unstable]
    (ROOT / "eval" / "reference" / "consistency.json").write_text(json.dumps(out, indent=2))
    (ROOT / "eval" / "reference" / "consistency.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return out


if __name__ == "__main__":
    main()
