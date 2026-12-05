"""Command line: python -m dealagent run|draft|eval

The main mode researches every company on the web from name + location only.
--legacy scores the export's own text descriptions instead (the first version; kept for reference).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .data import ROOT, load_companies, load_export, load_thesis
from .orchestrator import draft_outreach, research_and_screen, run
from .scoring import LLMScorer, RulesScorer, build_scorecard


def make_scorer(kind: str, thesis: dict):
    return LLMScorer(thesis) if kind == "claude" else RulesScorer(thesis)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="dealagent")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="research and screen the export, write the shortlist")
    r.add_argument("--export", default=None, help="platform export CSV (default: data/targets.csv)")
    r.add_argument("--out", default=str(ROOT / "outputs" / "research_run"))
    r.add_argument("--top", type=int, default=15, help="how many 'pursue' companies to propose for approval")
    r.add_argument("--runs", type=int, default=3, help="scoring runs per company; the majority decides")
    r.add_argument("--auto-approve-demo", action="store_true",
                   help="demo only: skip human checkpoint 1 (drafts stay unsent)")
    r.add_argument("--legacy", action="store_true", help="first version: score the export's own descriptions")
    r.add_argument("--scorer", choices=["rules", "claude"], default="claude", help="legacy mode only")

    d = sub.add_parser("draft", help="draft outreach for the companies in approved.json (checkpoint 1)")
    d.add_argument("--export", default=None)
    d.add_argument("--out", default=str(ROOT / "outputs" / "research_run"))
    d.add_argument("--runs", type=int, default=3)
    d.add_argument("--legacy", action="store_true")
    d.add_argument("--scorer", choices=["rules", "claude"], default="claude", help="legacy mode only")

    e = sub.add_parser("eval", help="reference only: score the searcher's own descriptions (see README)")
    e.add_argument("--scorers", default="rules", help="comma list: rules,claude")

    a = p.parse_args(argv)
    thesis = load_thesis()
    export = Path(a.export) if getattr(a, "export", None) else None
    if a.cmd == "run":
        scorer = make_scorer(a.scorer, thesis) if a.legacy else None
        print(json.dumps(run(scorer, Path(a.out), a.top, a.auto_approve_demo, research_first=not a.legacy,
                             export=export, runs=a.runs), indent=2))
    elif a.cmd == "draft":
        if a.legacy:
            companies = {c.id: c for c in load_companies()}
            scorer = make_scorer(a.scorer, thesis)
            cards = [build_scorecard(c, scorer, thesis) for c in companies.values()]
        else:  # same research and scores as `run` (read back from the cache, no new model calls)
            cards, companies, _ = research_and_screen(load_export(export),
                                                      [LLMScorer(thesis, run=k) for k in range(a.runs)], thesis)
        print(draft_outreach(companies, cards, Path(a.out)))
    else:
        from eval.run_eval import main as eval_main

        eval_main([s for s in a.scorers.split(",") if s])


if __name__ == "__main__":
    main()
