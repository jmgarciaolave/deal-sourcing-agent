import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dealagent.data import load_companies, load_rows, load_thesis, to_company
from dealagent.models import Company
from dealagent.orchestrator import draft_outreach, rank, run, screen
from dealagent.scoring import LLMScorer, RulesScorer, build_scorecard, parse_llm_json

THESIS = load_thesis()


def card(desc, **kw):
    c = Company(id=1, company="X", description=desc, **kw)
    return build_scorecard(c, RulesScorer(THESIS), THESIS)


def test_weights_sum_to_one():
    assert sum(v["weight"] for v in THESIS["criteria"].values()) == pytest.approx(1.0)


def test_label_never_reaches_scorer():
    row = load_rows()[0]
    c = to_company(row)
    assert "screen_label" not in c.__dict__ and row["screen_label"] not in c.text.split()


def test_clear_fit_is_pursued():
    k = card("Subscription database of aircraft fleets for lessors and airlines.", staff_note="about 20 staff")
    assert k.decision == "pursue" and k.hard_fail is None


def test_non_aviation_hard_fail():
    k = card("Oil analysis lab for industrial equipment.")
    assert k.decision == "drop" and "not_aviation" in k.hard_fail


def test_operator_and_one_person_excluded():
    assert card("Charter operator and aircraft management company.").decision == "drop"
    assert card("One-person aviation intelligence start-up.").decision == "drop"


def test_group_owned_flagged():
    k = card("Aircraft listings magazine; subscription data.", staff_note="owned by larger media group")
    assert any("ownership" in f for f in k.flags)


def test_parse_llm_json_is_defensive():
    keys = list(THESIS["criteria"])
    crit, hf = parse_llm_json("not json at all", keys)
    assert all(v.score == 3.0 for v in crit.values()) and hf is None
    crit, hf = parse_llm_json('noise {"criteria": {"size_fit": {"score": 99, "rationale": "x"}}, "hard_fail": "bad"} tail', keys)
    assert crit["size_fit"].score == 5.0 and hf == "bad"


class FakeClient:
    def __init__(self, text):
        self.messages = SimpleNamespace(create=lambda **kw: SimpleNamespace(content=[SimpleNamespace(type="text", text=text)]))


def test_llm_scorer_with_fake_client():
    reply = json.dumps({"criteria": {k: {"score": 5, "rationale": "ok"} for k in THESIS["criteria"]}, "hard_fail": None})
    s = LLMScorer(THESIS, client=FakeClient(reply))
    k = build_scorecard(Company(1, "X", "anything"), s, THESIS)
    assert k.total == 100.0 and k.decision == "pursue" and k.scorer == "claude"


def test_batch_survives_a_scorer_error():
    class Boom:
        name = "boom"
        calls = 0

        def score(self, c):
            Boom.calls += 1
            if Boom.calls == 1:
                raise RuntimeError("api down")
            return RulesScorer(THESIS).score(c)

    cs = load_companies()[:3]
    assert len(screen(cs, Boom(), THESIS)) == 2


def test_drafts_require_human_approval(tmp_path):
    cs = {c.id: c for c in load_companies()}
    cards = rank(screen(list(cs.values()), RulesScorer(THESIS), THESIS))
    with pytest.raises(FileNotFoundError):
        draft_outreach(cs, cards, tmp_path)


def test_end_to_end_run_is_unsent_and_traced(tmp_path):
    res = run(RulesScorer(THESIS), tmp_path, top=5, auto_approve_demo=True)
    assert res["scored"] == len(load_rows())
    drafts = json.loads((tmp_path / "outbox_drafts.json").read_text())
    assert 0 < len(drafts) <= 5 and all(d["status"] == "pending_human_review" for d in drafts)
    assert "checkpoint_1_auto_approved_DEMO_ONLY" in (tmp_path / "trace.jsonl").read_text()


def test_research_scrubs_person_names():
    from dealagent.research import scrub_people
    d = scrub_people({"ownership": "Owned by founder John Smith since 2001", "employees": "about 40",
                      "what_it_does": "Call 713-944-8381 or write to sales@example.com",
                      "sources": ["https://www.allbiz.com/business/acme-301-527-9200", "https://acme.com/about",
                                  "https://www.linkedin.com/in/someone123", "https://www.linkedin.com/company/acme"]})
    assert d["sources"] == ["https://www.allbiz.com", "https://acme.com/about", "https://www.linkedin.com/company/acme"]
    assert "John Smith" not in d["ownership"] and d["employees"] == "about 40"
    assert "713" not in d["what_it_does"] and "@" not in d["what_it_does"]


def test_company_not_found_goes_to_review_not_pursue():
    from dealagent.research import Profile, score_profile
    reply = json.dumps({"criteria": {k: {"score": 5, "rationale": "ok"} for k in THESIS["criteria"]}, "hard_fail": None})
    p = Profile(1, "Ghost Co", found=False)
    card = score_profile(p, "Nowhere", LLMScorer(THESIS, client=FakeClient(reply)), THESIS)
    assert card.decision == "review" and any("not found" in f for f in card.flags)


def test_research_tool_budget_and_no_send_tool():
    from dealagent.research import MAX_TOOL_CALLS, TOOLS
    names = {t["function"]["name"] for t in TOOLS}
    assert names == {"web_search", "read_page"} and MAX_TOOL_CALLS <= 10


def test_no_personal_contact_data_in_repo():
    root = Path(__file__).resolve().parent.parent
    blob = "".join(p.read_text(errors="ignore") for p in root.rglob("*") if p.is_file()
                   and p.suffix in {".csv", ".md", ".json", ".py", ".yaml"} and "tests" not in p.parts
                   and not {".cache", ".venv"} & set(p.parts))  # .cache/.venv are not in git
    import re
    assert not re.search(r"[\w.]+@[\w-]+\.(com|net|aero|edu|io|ca)\b", blob)
    assert not re.search(r"\b\d{3}-\d{3}-\d{4}\b", blob)
