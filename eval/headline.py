"""Headline evaluation: the research agent, starting from ONLY name + HQ (as in a platform export).

Every system below sees the same input. Baselines:
  * always "pursue" (no filter);
  * keyword rules applied to the SAME researched profiles (a cheap, non-LLM screener).
The searcher's own short descriptions are NOT used: they were written while deciding and carry
the verdict ("not aviation", "appears dormant", "one-person"), so scoring them would copy the answer.

A screener's job is to keep the good companies and catch the non-fits, so the main metrics are
binary (pursue vs not pursue): good kept, non-fits caught, and balanced accuracy (the mean of the two
rates; "always pursue" scores 50%). Uses only cached runs: free to re-run.

    python -m eval.headline
"""
from __future__ import annotations

import json
from collections import Counter

from dealagent.data import ROOT, load_rows, load_thesis
from dealagent.research import research, score_profile
from dealagent.scoring import LLMScorer, RulesScorer, build_scorecard

RUNS = 3


def binary(truth, pred) -> dict:
    good = [p for t, p in zip(truth, pred) if t == "pursue"]
    bad = [p for t, p in zip(truth, pred) if t != "pursue"]
    kept = sum(p == "pursue" for p in good)
    caught = sum(p != "pursue" for p in bad)
    sent_to_review = sum(p == "review" for p in good)
    return {"good_kept": kept, "good_total": len(good), "good_cut_to_review": sent_to_review,
            "good_cut_to_drop": len(good) - kept - sent_to_review,
            "nonfits_caught": caught, "nonfits_total": len(bad),
            "binary_accuracy": round((kept + caught) / len(truth), 3),
            "balanced_accuracy": round((kept / len(good) + caught / len(bad)) / 2, 3)}


def main() -> dict:
    thesis = load_thesis()
    rows = load_rows()
    truth = [r["screen_label"] for r in rows]
    profiles = [research(int(r["id"]), r["company"], r["hq"]) for r in rows]  # cached
    llm = [LLMScorer(thesis, run=k) for k in range(RUNS)]
    rules = RulesScorer(thesis)

    agent = [Counter(score_profile(p, r["hq"], s, thesis).decision for s in llm).most_common(1)[0][0]
             for p, r in zip(profiles, rows)]
    rule_dec = [build_scorecard(p.as_company(r["hq"]), rules, thesis).decision for p, r in zip(profiles, rows)]
    systems = {"Always pursue (no filter)": ["pursue"] * len(rows),
               "Keyword rules on the researched profiles": rule_dec,
               "Research agent (Claude, majority of 3)": agent}
    out = {name: binary(truth, pred) for name, pred in systems.items()}

    L = ["# Headline: research agent from name + HQ only (57 companies)\n",
         "| System | Good kept (of 42) | Non-fits caught (of 15) | Right overall | Balanced accuracy |",
         "|---|---|---|---|---|"]
    for name, m in out.items():
        L.append(f"| {name} | {m['good_kept']} | {m['nonfits_caught']} | {m['binary_accuracy']:.1%} | {m['balanced_accuracy']:.1%} |")
    a = out["Research agent (Claude, majority of 3)"]
    L += ["", f"Research agent: of the {a['good_total'] - a['good_kept']} good companies not kept, "
          f"{a['good_cut_to_review']} go to human review and {a['good_cut_to_drop']} "
          f"{'is' if a['good_cut_to_drop'] == 1 else 'are'} dropped.",
          "Not used: the searcher's own descriptions (they carry the verdict). For reference only, the same scorer on "
          "those descriptions reaches 89.5% right overall: an upper bound that copies part of the answer."]
    (ROOT / "eval" / "headline.json").write_text(json.dumps(out, indent=2))
    (ROOT / "eval" / "headline.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return out


if __name__ == "__main__":
    main()
