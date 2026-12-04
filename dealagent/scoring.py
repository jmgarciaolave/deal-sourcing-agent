"""Thesis scoring: a deterministic rules scorer and a Claude-backed scorer.

Both scorers return the same shape (per-criterion 0-5 scores with rationales
plus an optional hard-fail reason) and share one aggregation function, so the
decision logic is identical no matter which scorer produced the inputs.
"""
from __future__ import annotations

import json
import re
from typing import Optional, Protocol

from .models import Company, CriterionScore, ScoreCard

STRONG_AVIATION = re.compile(
    r"\b(aviation|aircraft|airline|airlines|airport|airports|avionics|helicopter|helicopters|"
    r"aerospace|flight|jet|jets|ads-b|fbo|runway|airfield|part 145|easa|rotables|pilot|pilots)\b",
    re.I,
)
WEAK_AVIATION = re.compile(r"\b(faa|dot|part 139|mro)\b", re.I)

RECURRING = re.compile(
    r"subscription|database|platform|saas|software|monitoring|per-sample|testing|compliance|"
    r"consortium|calibration|certification|data feed|analytics|marketplace|intelligence|"
    r"repair station|market data|escrow|title",
    re.I,
)
TRANSACTIONAL = re.compile(r"ad-funded|brokerage|advisory|listings|appraisal|journalism", re.I)
MANUFACTURING = re.compile(r"manufactur|makes/sells|makes |equipment manufacturer|product company", re.I)
GROUP_OWNED = re.compile(r"owned by larger|owned by .*group", re.I)
VC_BACKED = re.compile(r"venture|strategic investor|investment from", re.I)
STAFF = re.compile(r"(?:about|~)\s*(\d+)\s*(?:staff|employees)", re.I)
FOUNDED = re.compile(r"founded\s*(\d{4})", re.I)


class Scorer(Protocol):
    name: str

    def score(self, c: Company) -> tuple[dict[str, CriterionScore], Optional[str]]: ...


# --------------------------------------------------------------------------- rules
class RulesScorer:
    """Keyword/feature scorer. Fast, free, fully reproducible; the baseline."""

    name = "rules"

    def __init__(self, thesis: dict):
        self.filters = {k: re.compile(v, re.I) for k, v in thesis["hard_filters"].items()}

    def score(self, c: Company) -> tuple[dict[str, CriterionScore], Optional[str]]:
        text = c.text
        hard_fail = None
        for name, rx in self.filters.items():
            m = rx.search(text)
            if m:
                hard_fail = f"{name}: matched '{m.group(0)}'"
                break

        strong = len(STRONG_AVIATION.findall(text))
        weak = len(WEAK_AVIATION.findall(text))
        relevance = min(5.0, 2.0 * min(strong, 2) + 1.0 * min(weak, 2))
        if relevance == 0 and hard_fail is None:
            hard_fail = "not_aviation: no aviation terms found"

        rec = 3.0
        if RECURRING.search(text):
            rec = 4.5
        if TRANSACTIONAL.search(text):
            rec = min(rec, 2.5)

        m = STAFF.search(text)
        staff = int(m.group(1)) if m else None
        if staff is None:
            size = 3.0
        elif staff < 4:
            size = 2.0
        elif staff < 10:
            size = 3.5
        elif staff <= 60:
            size = 5.0
        else:
            size = 2.0
        f = FOUNDED.search(text)
        if f and int(f.group(1)) >= 2022:
            size = min(size, 1.5)

        if GROUP_OWNED.search(text):
            ind = 0.5
        elif VC_BACKED.search(text):
            ind = 2.0
        else:
            ind = 4.0

        if MANUFACTURING.search(text):
            asset = 1.5
        elif re.search(r"repair|overhaul|lab\b|laborator", text, re.I):
            asset = 3.0
        else:
            asset = 4.5

        crit = {
            "aviation_relevance": CriterionScore(
                relevance, f"{strong} strong and {weak} regulatory/weak aviation terms"
            ),
            "recurring_revenue": CriterionScore(rec, "recurring/compliance wording" if rec > 3 else "no clear recurring signal"),
            "size_fit": CriterionScore(size, f"staff={staff if staff is not None else 'unknown'}"),
            "independence": CriterionScore(ind, "ownership wording"),
            "asset_light": CriterionScore(asset, "software/data/service vs manufacturing"),
        }
        return crit, hard_fail


# --------------------------------------------------------------------------- Claude
SYSTEM_PROMPT = """You are a screening analyst for a search-fund investor.
Score ONE company against the thesis using only the facts given. Do not invent
facts. If a fact is missing, score neutrally (3) and say it is unknown.
Return ONLY JSON: {"criteria": {"<key>": {"score": 0-5, "rationale": "<=20 words"}, ...},
"hard_fail": null or "<reason>"}. Set hard_fail only for: not aviation-related,
one-person/dormant/early-stage, or an operator business (charter, flight school)."""


class LLMScorer:
    """Claude-backed scorer. Needs `anthropic` installed and ANTHROPIC_API_KEY set."""

    name = "claude"

    def __init__(self, thesis: dict, client=None, model: str = "claude-sonnet-5-5", run: int = 0):
        self.thesis = thesis
        self.model = model
        self.run = run  # repeat number for consistency tests (0 = the headline run)
        if client is None:
            from .llm_clients import default_client  # lazy: offline mode must not require an SDK

            client = default_client()
        self.client = client

    def _user_prompt(self, c: Company) -> str:
        crit = {k: v["question"] for k, v in self.thesis["criteria"].items()}
        return json.dumps(
            {
                "thesis": self.thesis["summary"],
                "criteria": crit,
                "company": {
                    "name": c.company,
                    "description": c.description,
                    "segment": c.segment,
                    "hq": c.hq,
                    "notes": c.staff_note,
                },
            },
            indent=2,
        )

    def score(self, c: Company) -> tuple[dict[str, CriterionScore], Optional[str]]:
        kw = dict(model=self.model, max_tokens=600, system=SYSTEM_PROMPT,
                  messages=[{"role": "user", "content": self._user_prompt(c)}])
        if self.run:
            kw["_run"] = self.run
        resp = self.client.messages.create(**kw)
        raw = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return parse_llm_json(raw, list(self.thesis["criteria"]))


def parse_llm_json(raw: str, keys: list[str]) -> tuple[dict[str, CriterionScore], Optional[str]]:
    """Parse model output defensively; a malformed reply must never crash a run."""
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        data = {}
    crit: dict[str, CriterionScore] = {}
    for k in keys:
        item = (data.get("criteria") or {}).get(k) or {}
        try:
            s = max(0.0, min(5.0, float(item.get("score", 3))))
        except (TypeError, ValueError):
            s = 3.0
        crit[k] = CriterionScore(s, str(item.get("rationale", "model gave no rationale")))
    if not data:
        return crit, None
    hf = data.get("hard_fail")
    return crit, (str(hf) if hf else None)


# --------------------------------------------------------------------------- aggregate
def build_scorecard(c: Company, scorer: Scorer, thesis: dict) -> ScoreCard:
    crit, hard_fail = scorer.score(c)
    weights = {k: v["weight"] for k, v in thesis["criteria"].items()}
    total = 100.0 * sum(weights[k] * crit[k].score / 5.0 for k in weights)
    dec = thesis["decision"]
    if hard_fail:
        decision = "drop"
    elif total >= dec["pursue_at_or_above"]:
        decision = "pursue"
    elif total < dec["drop_below"]:
        decision = "drop"
    else:
        decision = "review"
    flags = []
    if crit["independence"].score <= 2:
        flags.append("ownership: check for parent/investor before outreach")
    if crit["size_fit"].score <= 2:
        flags.append("size: likely too small or too large")
    if crit["asset_light"].score <= 2:
        flags.append("business model: manufacturing/equipment")
    return ScoreCard(c.id, c.company, crit, hard_fail, round(total, 1), decision, scorer.name, flags)
