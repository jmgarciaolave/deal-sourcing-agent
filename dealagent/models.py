"""Plain data structures shared across the agent."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Company:
    id: int
    company: str
    description: str
    segment: str = ""
    hq: str = ""
    staff_note: str = ""

    @property
    def text(self) -> str:
        """All free text the scorer is allowed to see (never the label)."""
        return " ".join(x for x in (self.description, self.segment, self.staff_note) if x)


@dataclass
class CriterionScore:
    score: float  # 0-5
    rationale: str


@dataclass
class ScoreCard:
    company_id: int
    company: str
    criteria: dict[str, CriterionScore]
    hard_fail: Optional[str]
    total: float  # 0-100
    decision: str  # pursue | review | drop
    scorer: str
    flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d
