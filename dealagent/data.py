"""Loading the thesis and the company list."""
from __future__ import annotations

import csv
from pathlib import Path

import yaml

from .models import Company

ROOT = Path(__file__).resolve().parent.parent


def load_thesis(path: Path | None = None) -> dict:
    with open(path or ROOT / "thesis.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_rows(path: Path | None = None) -> list[dict]:
    with open(path or ROOT / "data" / "targets.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_company(row: dict) -> Company:
    """Build a Company WITHOUT the screening label (the scorer must never see it)."""
    return Company(
        id=int(row["id"]),
        company=row["company"],
        description=row["description"],
        segment=row.get("segment", ""),
        hq=row.get("hq", ""),
        staff_note=row.get("staff_note", ""),
    )


def load_companies(path: Path | None = None) -> list[Company]:
    return [to_company(r) for r in load_rows(path)]


NAME_COLS = ("company", "company name", "name", "organization", "organization name", "account name")
HQ_COLS = ("hq", "headquarters", "location", "hq location", "city", "country", "address")


def load_export(path: Path | None = None) -> list[tuple[int, str, str]]:
    """Read a platform export (any CSV) and keep only what the research agent needs: id, name, location.

    Column names differ by platform ("Company Name", "Organization Name", "HQ Location", ...), so we
    match them case-insensitively. Every other column is ignored on purpose: the agent finds the facts itself.
    """
    rows = load_rows(path)
    if not rows:
        return []
    cols = {c.lower().strip(): c for c in rows[0]}
    name_col = next((cols[c] for c in NAME_COLS if c in cols), None)
    hq_col = next((cols[c] for c in HQ_COLS if c in cols), None)
    if name_col is None:
        raise ValueError(f"No company-name column found. Columns: {list(rows[0])}")
    out = []
    for i, r in enumerate(rows, 1):
        rid = int(r["id"]) if str(r.get("id", "")).isdigit() else i
        out.append((rid, r[name_col].strip(), (r.get(hq_col) or "").strip() if hq_col else ""))
    return out
