"""Impact of the research agent: searcher time and model cost per batch, plus run-to-run consistency.

Uses only cached runs (free to re-run).

Workflow WITHOUT the agent: for each company in the export the searcher researches it on the web and
judges it against the thesis.
Workflow WITH the agent: the agent researches and scores every company unattended (~40 s each). The
searcher then reads the agent's profile, with its sources, for every company proposed for outreach or
sent to review, and for every drop the three scoring runs disagreed on; it skims the one-line reason of
the stable drops.

ASSUMPTIONS (replace with the searcher's own numbers):
  * minutes to research and screen one company by hand: 10 / 20 / 30
  * checking an agent profile with sources takes one third of that
  * skimming a clear drop takes 30 seconds
Model cost: research measured by characters sent/received (the gateway's token counts are unreliable),
plus 3 scoring calls per company (~400 input and ~270 output tokens each), at Claude Sonnet 5.5 list price.
"""
from __future__ import annotations

import json
from collections import Counter
from statistics import mean

from dealagent.data import ROOT, load_rows, load_thesis
from dealagent.research import research, score_profile
from dealagent.scoring import LLMScorer

RUNS = 3
MANUAL_MIN = (10, 20, 30)
SKIM_MIN = 0.5
PRICE_IN, PRICE_OUT = 2.0, 10.0  # $ per million tokens
SCORE_TOKENS_IN, SCORE_TOKENS_OUT = 400, 270


def main() -> dict:
    thesis = load_thesis()
    rows = load_rows()
    truth = [r["screen_label"] for r in rows]
    profiles = [research(int(r["id"]), r["company"], r["hq"]) for r in rows]
    scorers = [LLMScorer(thesis, run=k) for k in range(RUNS)]
    runs = [[score_profile(p, r["hq"], s, thesis) for s in scorers] for p, r in zip(profiles, rows)]
    n = len(rows)

    vote = [Counter(k.decision for k in rr).most_common(1)[0][0] for rr in runs]
    unstable = [len({k.decision for k in rr}) > 1 for rr in runs]
    # read every company not dropped, and every drop the runs disagreed on; skim the stable drops
    read = [v != "drop" or u for v, u in zip(vote, unstable)]
    skim = n - sum(read)
    silent = [r["company"] for r, v, rd in zip(rows, vote, read) if truth[rows.index(r)] == "pursue" and v != "pursue" and not rd]

    chars_in = sum(p.chars.get("in", 0) for p in profiles)
    chars_out = sum(p.chars.get("out", 0) for p in profiles)
    research_cost = (chars_in / 4 * PRICE_IN + chars_out / 4 * PRICE_OUT) / 1e6
    scoring_cost = n * RUNS * (SCORE_TOKENS_IN * PRICE_IN + SCORE_TOKENS_OUT * PRICE_OUT) / 1e6
    agent_minutes = sum(p.seconds for p in profiles) / 60

    scen = []
    for m in MANUAL_MIN:
        manual = n * m / 60
        agent = (sum(read) * m / 3 + skim * SKIM_MIN) / 60
        scen.append({"manual_min_per_company": m, "manual_hours": round(manual, 1), "agent_hours": round(agent, 1),
                     "saved_pct": round(100 * (1 - agent / manual))})

    out = {"n": n, "read_by_searcher": sum(read), "skimmed_drops": skim, "silent_misses": silent,
           "unstable_decisions": sum(unstable),
           "unstable_companies": [r["company"] for r, u in zip(rows, unstable) if u],
           "mean_score_spread": round(mean(max(k.total for k in rr) - min(k.total for k in rr) for rr in runs), 1),
           "agent_unattended_minutes": round(agent_minutes, 1),
           "mean_agent_seconds_per_company": round(agent_minutes * 60 / n, 1),
           "cost_usd": {"research": round(research_cost, 2), "scoring_3_runs": round(scoring_cost, 2),
                        "total": round(research_cost + scoring_cost, 2),
                        "per_company": round((research_cost + scoring_cost) / n, 3)},
           "scenarios": scen}
    L = ["# Impact and consistency: research agent (57 companies, name + location only)\n",
         f"The agent works unattended for about {out['mean_agent_seconds_per_company']} s per company "
         f"({out['agent_unattended_minutes']} min for the batch). The searcher then reads {sum(read)} profiles "
         f"(outreach, review, or a drop the runs disagreed on) and skims {skim} stable drops.\n",
         "| Manual minutes per company (assumption) | By hand (hours) | With agent (hours) | Searcher time saved |",
         "|---|---|---|---|"]
    L += [f"| {s['manual_min_per_company']} | {s['manual_hours']} | {s['agent_hours']} | {s['saved_pct']}% |" for s in scen]
    L += ["", f"Model cost: ${out['cost_usd']['total']} for the batch (${out['cost_usd']['per_company']} per company): "
          f"research ${out['cost_usd']['research']}, scoring 3 runs ${out['cost_usd']['scoring_3_runs']}.",
          f"Good companies dropped without any flag: {len(silent)}" + (f" ({', '.join(silent)})" if silent else "") + ".",
          f"Consistency (3 scoring runs on the same profile): {sum(unstable)} of {n} companies change decision; "
          f"scores move {out['mean_score_spread']} points on average."]
    (ROOT / "eval" / "impact.json").write_text(json.dumps(out, indent=2))
    (ROOT / "eval" / "impact.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return out


if __name__ == "__main__":
    main()
