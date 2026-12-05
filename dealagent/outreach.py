"""Outreach drafting. The agent can only WRITE drafts; there is no send function."""
from __future__ import annotations

from .models import Company, ScoreCard

SEGMENT_HOOKS = {
    "Aviation data & analytics": "how aviation data and analytics businesses win and keep subscribers",
    "Predictive maintenance & condition monitoring": "how condition-monitoring and predictive-maintenance providers sell into MROs and operators",
    "Valuation title & transactions": "how aircraft valuation, title and transaction-support firms stay resilient across cycles",
    "Avionics certification": "what it takes to run a Part 145 avionics shop and where owners see the business going",
    "Component repair station": "how component repair stations manage certifications and customer concentration",
    "Safety-equipment repair": "how recurring inspection and overhaul work shapes a safety-equipment repair business",
    "Airfield (Part 139) equipment": "how airfield-safety suppliers work with airports and contractors",
    "Drug & alcohol testing (DOT/FAA)": "how DOT/FAA testing administrators keep recurring, compliance-driven demand",
}
DEFAULT_HOOK = "how owners of small aviation-services businesses think about the next chapter of their company"


def draft(c: Company, card: ScoreCard) -> dict:
    hook = SEGMENT_HOOKS.get(c.segment, DEFAULT_HOOK)
    subject = f"Question about {c.company}"
    first_sentence = c.description.split(". ")[0].rstrip(".")  # researched profiles can be several sentences
    if first_sentence.split(" ")[0] in ("It", "The", "This", "Its"):  # reads after a colon: "stood out: it ..."
        first_sentence = first_sentence[0].lower() + first_sentence[1:]
    body = (
        "Hi {first_name},\n\n"
        f"I'm researching {hook}, and {c.company} stood out: {first_sentence}.\n\n"
        "I'm {sender_name}, {school_line}. This is a research conversation, not a pitch: "
        "I'd value 20 minutes to hear how you see your market and what has worked for you.\n\n"
        "Would a short call in the next two weeks be possible?\n\n"
        "Thanks,\n{sender_name}"
    )
    return {
        "company_id": c.id,
        "company": c.company,
        "subject": subject,
        "body": body,
        "status": "pending_human_review",
        "placeholders": ["first_name", "sender_name", "school_line"],
        "review_flags": card.flags,
        "note": "Draft only. Verify the contact, fill the placeholders, and send manually.",
    }
