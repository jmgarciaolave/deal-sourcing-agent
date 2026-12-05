"""Orchestrator: load -> score -> rank -> CHECKPOINT 1 -> draft -> CHECKPOINT 2.

Two human checkpoints are enforced in code:
  1. Outreach drafts are only produced for companies listed in approved.json
     (the human edits the shortlist and approves it).
  2. Drafts are written with status "pending_human_review"; the agent has no
     tool that can send anything.
Every step is appended to trace.jsonl so a run can be audited afterwards.
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Callable

from .data import load_companies, load_thesis
from .models import Company, ScoreCard
from .outreach import draft
from .scoring import Scorer, build_scorecard


class Trace:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, step: str, **data) -> None:
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 2), "step": step, **data}) + "\n")


def screen(companies: list[Company], scorer: Scorer, thesis: dict, trace: Trace | None = None,
           on_error: Callable[[Company, Exception], None] | None = None) -> list[ScoreCard]:
    cards: list[ScoreCard] = []
    for c in companies:
        try:
            card = build_scorecard(c, scorer, thesis)
        except Exception as e:  # one bad model reply must not kill the batch
            if on_error:
                on_error(c, e)
            if trace:
                trace.log("score_error", company=c.company, error=repr(e))
            continue
        cards.append(card)
        if trace:
            trace.log("score", company=c.company, total=card.total, decision=card.decision,
                      hard_fail=card.hard_fail, scorer=card.scorer)
    return cards


def rank(cards: list[ScoreCard]) -> list[ScoreCard]:
    order = {"pursue": 0, "review": 1, "drop": 2}
    return sorted(cards, key=lambda k: (order[k.decision], -k.total, k.company))


def write_shortlist(cards: list[ScoreCard], out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "shortlist.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "company", "decision", "score", "hard_fail", "flags",
                    "aviation_relevance", "recurring_revenue", "size_fit", "independence", "asset_light"])
        for i, k in enumerate(cards, 1):
            w.writerow([i, k.company, k.decision, k.total, k.hard_fail or "", "; ".join(k.flags)] +
                       [k.criteria[c].score for c in
                        ("aviation_relevance", "recurring_revenue", "size_fit", "independence", "asset_light")])
    return path


def write_profiles(cards: list[ScoreCard], companies: dict[int, Company], out: Path, top: int) -> Path:
    path = out / "profiles.md"
    lines = ["# Shortlist profiles\n"]
    for k in [c for c in cards if c.decision == "pursue"][:top]:
        c = companies[k.company_id]
        lines += [f"## {k.company} ({k.total}/100)", f"{c.description}", f"- HQ: {c.hq or 'unknown'}"]
        for name, cs in k.criteria.items():
            lines.append(f"- {name}: {cs.score}/5 - {cs.rationale}")
        if k.flags:
            lines.append(f"- Flags: {'; '.join(k.flags)}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_sources(cards: list[ScoreCard], profiles: dict[int, dict], out: Path) -> Path:
    """The research behind each decision: facts and the pages they came from, for the human to check."""
    out.mkdir(parents=True, exist_ok=True)
    path = out / "research_profiles.md"
    L = ["# Research profiles (web, from name + location only)\n"]
    for k in cards:
        d = profiles.get(k.company_id, {})
        L += [f"## {k.company}: {k.decision} ({k.total}/100)",
              f"- Found: {d.get('found')}; location matches export: {d.get('location_matches')}. {d.get('match_note', '')}",
              f"- What it does: {d.get('what_it_does', 'unknown')}"]
        for f in ("customers_in_aviation", "business_model", "revenue_type", "employees", "founded", "ownership"):
            L.append(f"- {f.replace('_', ' ').capitalize()}: {d.get(f, 'unknown')}")
        if k.hard_fail:
            L.append(f"- Deal-breaker: {k.hard_fail}")
        if k.flags:
            L.append(f"- Flags: {'; '.join(k.flags)}")
        L.append("- Sources: " + ", ".join(d.get("sources") or []) + "\n")
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def checkpoint_1_template(cards: list[ScoreCard], out: Path, top: int) -> Path:
    """Human checkpoint 1: write the proposed approval list for the human to edit."""
    path = out / "approved.json"
    proposed = [k.company_id for k in cards if k.decision == "pursue"][:top]
    path.write_text(json.dumps({"approved_company_ids": proposed,
                                "instructions": "Edit this list, then run `draft`."}, indent=2))
    return path


def draft_outreach(companies: dict[int, Company], cards: list[ScoreCard], out: Path) -> Path:
    """Checkpoint 2: only approved companies get drafts, and drafts stay unsent."""
    approved_file = out / "approved.json"
    if not approved_file.exists():
        raise FileNotFoundError("No approved.json: human approval (checkpoint 1) is required first.")
    approved = set(json.loads(approved_file.read_text())["approved_company_ids"])
    by_id = {k.company_id: k for k in cards}
    drafts = [draft(companies[i], by_id[i]) for i in sorted(approved) if i in by_id]
    path = out / "outbox_drafts.json"
    path.write_text(json.dumps(drafts, indent=2), encoding="utf-8")
    return path


def research_and_screen(export: list[tuple[int, str, str]], scorers: list[Scorer], thesis: dict,
                        trace: Trace | None = None) -> tuple[list[ScoreCard], dict[int, Company], dict]:
    """The research agent's pipeline: name + location -> web profile -> scored by each scorer -> majority."""
    from collections import Counter

    from .research import research, score_profile

    cards, companies, profiles = [], {}, {}
    for cid, name, hq in export:
        try:
            p = research(cid, name, hq)
        except Exception as e:  # one failed company must not stop the batch
            if trace:
                trace.log("research_error", company=name, error=repr(e)[:200])
            continue
        if trace:
            trace.log("research", company=name, found=p.found, tool_calls=[t["tool"] for t in p.tool_calls],
                      seconds=p.seconds, sources=len(p.data.get("sources") or []))
        runs = [score_profile(p, hq, s, thesis) for s in scorers]
        majority = Counter(k.decision for k in runs).most_common(1)[0][0]
        card = next(k for k in runs if k.decision == majority)
        cards.append(card)
        companies[cid] = p.as_company(hq)
        profiles[cid] = p.data
        if trace:
            trace.log("score", company=name, total=card.total, decision=card.decision,
                      votes=[k.decision for k in runs], hard_fail=card.hard_fail)
    return cards, companies, profiles


def run(scorer: Scorer, out: Path, top: int = 15, auto_approve_demo: bool = False,
        research_first: bool = False, export: Path | None = None, runs: int = 3) -> dict:
    thesis = load_thesis()
    trace = Trace(out / "trace.jsonl")
    if research_first:
        from .data import load_export
        from .scoring import LLMScorer

        rows = load_export(export)
        trace.log("start", mode="research", n=len(rows), runs=runs, thesis=thesis["name"])
        cards, by_id, profiles = research_and_screen(rows, [LLMScorer(thesis, run=k) for k in range(runs)], thesis, trace)
        cards = rank(cards)
        write_sources(cards, profiles, out)
    else:
        companies = load_companies()
        by_id = {c.id: c for c in companies}
        trace.log("start", scorer=scorer.name, n=len(companies), thesis=thesis["name"])
        cards = rank(screen(companies, scorer, thesis, trace))
    write_shortlist(cards, out)
    if not research_first:  # research mode already wrote research_profiles.md (with sources)
        write_profiles(cards, by_id, out, top)
    checkpoint_1_template(cards, out, top)
    trace.log("checkpoint_1_written", file="approved.json")
    result = {"scored": len(cards), "counts": {d: sum(1 for k in cards if k.decision == d)
                                               for d in ("pursue", "review", "drop")}}
    if auto_approve_demo:
        trace.log("checkpoint_1_auto_approved_DEMO_ONLY")
        draft_outreach(by_id, cards, out)
        trace.log("drafts_written", status="pending_human_review")
        result["drafts"] = "outbox_drafts.json (demo auto-approval; unsent)"
    return result
