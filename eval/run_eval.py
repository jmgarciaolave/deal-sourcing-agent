"""Evaluate scorers against the searcher's own pre-outreach screening decisions.

Ground truth (data/targets.csv `screen_label`) is the searcher's decision in the
outreach tracker: pursue (emailed / engaged), review (put on hold), drop.
Scorers never see the label (see data.to_company).

IMPORTANT LIMITS (also stated in the README):
  * n = 57 and the classes are imbalanced (42 pursue / 7 review / 8 drop).
  * Descriptions and notes were written during screening, so some text leaks
    the decision. Treat results as an upper bound, not a blind test.
  * The thesis/rubric was written from the same tracker, so this is a
    consistency check against the searcher's judgment, not a held-out test.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from dealagent.data import ROOT, load_rows, load_thesis, to_company
from dealagent.scoring import STRONG_AVIATION, WEAK_AVIATION, LLMScorer, RulesScorer, build_scorecard

LABELS = ["pursue", "review", "drop"]


def keyword_baseline(company) -> str:
    """Naive business rule: any aviation word -> pursue, otherwise drop."""
    t = company.text
    return "pursue" if STRONG_AVIATION.search(t) or WEAK_AVIATION.search(t) else "drop"


def always_pursue(_company) -> str:
    return "pursue"


def metrics(truth: list[str], pred: list[str]) -> dict:
    n = len(truth)
    acc = sum(t == p for t, p in zip(truth, pred)) / n
    conf = {t: {p: 0 for p in LABELS} for t in LABELS}
    for t, p in zip(truth, pred):
        conf[t][p] += 1
    # Binary view: positive = "exclude" (review or drop), the thing a screener must catch.
    tp = sum(t != "pursue" and p != "pursue" for t, p in zip(truth, pred))
    fp = sum(t == "pursue" and p != "pursue" for t, p in zip(truth, pred))
    fn = sum(t != "pursue" and p == "pursue" for t, p in zip(truth, pred))
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    return {"n": n, "accuracy_3class": round(acc, 3), "confusion": conf,
            "exclude_precision": None if prec != prec else round(prec, 3),
            "exclude_recall": None if rec != rec else round(rec, 3),
            "wrongly_excluded_pursue": fp, "missed_exclusions": fn}


def main(scorer_names: list[str] | None = None, manual_minutes: int = 20) -> dict:
    scorer_names = scorer_names or ["rules"]
    thesis = load_thesis()
    rows = load_rows()
    companies = [to_company(r) for r in rows]
    truth = [r["screen_label"] for r in rows]

    results: dict = {"label_counts": dict(Counter(truth)), "systems": {}}
    results["systems"]["always_pursue (majority baseline)"] = metrics(truth, [always_pursue(c) for c in companies])
    results["systems"]["aviation_keyword_rule (business-rule baseline)"] = metrics(truth, [keyword_baseline(c) for c in companies])

    errors: dict[str, list[dict]] = {}
    for name in scorer_names:
        if name == "rules":
            scorer = RulesScorer(thesis)
        elif name == "claude":
            try:
                scorer = LLMScorer(thesis)
            except Exception as e:
                results["systems"]["claude"] = {"status": f"NOT RUN: {e!r}"}
                continue
        else:
            continue
        # Two views: with the searcher's notes (leaky: notes were written while screening)
        # and notes withheld (description + segment only; the fairer headline).
        variants = {
            f"{name}_scorer (notes withheld - headline)": [replace(c, staff_note="") for c in companies],
            f"{name}_scorer (with notes - leaky upper bound)": companies,
        }
        for label, comps in variants.items():
            cards = [build_scorecard(c, scorer, thesis) for c in comps]
            pred = [k.decision for k in cards]
            results["systems"][label] = metrics(truth, pred)
            errors[label] = [
                {"company": c.company, "truth": t, "pred": k.decision, "score": k.total, "hard_fail": k.hard_fail}
                for c, t, k in zip(comps, truth, cards) if t != k.decision
            ]

    results["impact_assumption"] = {
        "manual_minutes_per_company (ASSUMPTION - replace with your own)": manual_minutes,
        "companies_screened": len(companies),
        "manual_hours_equivalent": round(len(companies) * manual_minutes / 60, 1),
    }
    out = ROOT / "eval" / "reference"  # reference only: scores the searcher's own descriptions (leaky)
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps({"results": results, "errors": errors}, indent=2))
    (out / "results.md").write_text(render_md(results, errors))
    print(render_md(results, errors))
    return results


def render_md(results: dict, errors: dict) -> str:
    L = ["# Evaluation vs the searcher's screening decisions\n",
         f"Label counts: {results['label_counts']}\n",
         "| System | 3-class accuracy | Exclusion precision | Exclusion recall | Wrongly excluded (pursue) | Missed exclusions |",
         "|---|---|---|---|---|---|"]
    for name, m in results["systems"].items():
        if "status" in m:
            L.append(f"| {name} | {m['status']} | | | | |")
            continue
        L.append(f"| {name} | {m['accuracy_3class']} | {m['exclude_precision']} | {m['exclude_recall']} | "
                 f"{m['wrongly_excluded_pursue']} | {m['missed_exclusions']} |")
    L.append("\nExclusion = review or drop. Precision/recall treat 'exclude' as the positive class.\n")
    for name, errs in errors.items():
        L.append(f"## Disagreements: {name} scorer ({len(errs)})\n")
        L.append("| Company | Searcher | Agent | Score | Hard-fail reason |\n|---|---|---|---|---|")
        for e in errs:
            L.append(f"| {e['company']} | {e['truth']} | {e['pred']} | {e['score']} | {e['hard_fail'] or ''} |")
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main(sys.argv[1:] or ["rules"])
