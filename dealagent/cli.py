"""Command line: python -m dealagent run|draft|eval"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .data import ROOT, load_companies, load_thesis
from .orchestrator import draft_outreach, run
from .scoring import LLMScorer, RulesScorer, build_scorecard


def make_scorer(kind: str, thesis: dict):
    if kind == "claude":
        return LLMScorer(thesis)
    return RulesScorer(thesis)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="dealagent")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="screen the target list and write the shortlist")
    r.add_argument("--scorer", choices=["rules", "claude"], default="rules")
    r.add_argument("--top", type=int, default=15)
    r.add_argument("--out", default=str(ROOT / "outputs" / "sample_run"))
    r.add_argument("--auto-approve-demo", action="store_true",
                   help="demo only: skip human checkpoint 1 (drafts stay unsent)")
    r.add_argument("--research", action="store_true",
                   help="research each company on the web from name + location only (the main mode)")
    r.add_argument("--export", default=None, help="platform export CSV (default: data/targets.csv)")
    r.add_argument("--runs", type=int, default=3, help="scoring runs per company; the majority decides")

    d = sub.add_parser("draft", help="draft outreach for companies in approved.json")
    d.add_argument("--scorer", choices=["rules", "claude"], default="rules")
    d.add_argument("--out", default=str(ROOT / "outputs" / "research_run"))
    d.add_argument("--legacy", action="store_true", help="score the export's own descriptions instead of researching")
    d.add_argument("--export", default=None)
    d.add_argument("--runs", type=int, default=3)

    e = sub.add_parser("eval", help="compare scorers with the searcher's screening decisions")
    e.add_argument("--scorers", default="rules", help="comma list: rules,claude")

    a = p.parse_args(argv)
    thesis = load_thesis()
    if a.cmd == "run":
        scorer = None if a.research else make_scorer(a.scorer, thesis)
        print(json.dumps(run(scorer, Path(a.out), a.top, a.auto_approve_demo, research_first=a.research,
                             export=Path(a.export) if a.export else None, runs=a.runs), indent=2))
    elif a.cmd == "draft":
        if a.legacy:
            companies = {c.id: c for c in load_companies()}
            scorer = make_scorer(a.scorer, thesis)
            cards = [build_scorecard(c, scorer, thesis) for c in companies.values()]
        else:  # same research and scores as `run --research` (read back from the cache, no new cost)
            from .data import load_export
            from .orchestrator import research_and_screen
            from .scoring import LLMScorer

            cards, companies, _ = research_and_screen(load_export(Path(a.export) if a.export else None),
                                                      [LLMScorer(thesis, run=k) for k in range(a.runs)], thesis)
        print(draft_outreach(companies, cards, Path(a.out)))
    else:
        from eval.run_eval import main as eval_main

        eval_main([s for s in a.scorers.split(",") if s])


if __name__ == "__main__":
    main()
