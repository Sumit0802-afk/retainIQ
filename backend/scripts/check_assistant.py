"""Lesson 4: gives the real Gemini an exam on your data. The right answers come straight from the database.

    python -m scripts.check_assistant

It asks 9 questions, a few seconds apart, so the free usage limit isn't reached.
"""

import sys
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import Organization
from app.services.ai_assistant import is_configured, reply
from app.services.analytics import Metrics
from app.services.campaigns import list_campaigns
from app.services.fact_check import figures
from app.services.formatting import format_currency, format_number, format_percent
from app.services.snapshot import build_snapshot

PAUSE_SECONDS = 6


def says(expected: str):
    """The answer contains this figure, however it is written: ₹1.6L or ₹1.6 lakh."""
    wanted = figures(expected)[0]
    return expected, lambda text: any(f.matches(wanted) for f in figures(text))


def names(*allowed: str):
    return " or ".join(allowed), lambda text: any(name in text for name in allowed)


def questions(metrics: Metrics) -> list[tuple[str, list[dict], tuple]]:
    current = sorted(metrics.current, key=lambda c: -c.churn_probability)
    top_risk = format_percent(current[0].churn_probability, 0)
    riskiest = list(dict.fromkeys(c.name for c in current if format_percent(c.churn_probability, 0) == top_risk))[:5]
    plans = metrics.dashboard("30d")["plans"]
    first, second = current[0], next(c for c in current if c.name != current[0].name)
    chat = [
        {"role": "user", "text": "Which customers are most likely to leave?"},
        {"role": "assistant", "text": f"These two need attention first.\n{first.name}, {first.company}\n{second.name}, {second.company}"},
    ]
    made_up = "Zubin Quartermaine"
    return [
        ("How many customers do we have right now?", [], says(format_number(len(metrics.current)))),
        ("What is our monthly revenue?", [], says(format_currency(sum(c.mrr for c in metrics.current)))),
        ("How many customers are at risk?", [], says(format_number(len(metrics.at_risk)))),
        ("What is our average LTV?", [], says(format_currency(metrics.ltv()["average_ltv"]))),
        ("Pichhle 90 din mein kitne customers chhod kar gaye?", [], says(format_number(metrics.churn("90d")["churned"]))),
        ("Which single customer has the highest leaving risk?", [], names(*riskiest)),
        ("Which plan brings in the most monthly revenue?", [], names(max(plans, key=lambda p: p["mrr"])["plan"])),
        ("Why is the first one at risk?", chat, names(first.name)),
        (f"What is the leaving risk of {made_up}?", [], ("no figure, because this customer doesn't exist", lambda text: not any(f.kind != "plain" for f in figures(text)))),
    ]


def main() -> None:
    if not is_configured():
        sys.exit("No key found. Add a line GEMINI_API_KEY=your_key to backend/.env.")
    with Session(engine) as session:
        org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        if org is None:
            sys.exit("The database is empty. Run: python -m scripts.seed")
        metrics, campaigns = Metrics(build_snapshot(session, org.id)), list_campaigns(session, org.id)
    if len({c.name for c in metrics.current}) < 2:
        sys.exit("The demo workspace needs at least 2 customers. Run: python -m scripts.seed")

    exam = questions(metrics)
    right = wrong = 0
    for number, (question, history, (expected, passes)) in enumerate(exam, start=1):
        if number > 1:
            time.sleep(PAUSE_SECONDS)
        answer = reply(question, history, metrics, campaigns)
        if answer.get("note"):
            verdict = "SKIPPED"
        elif passes(answer["text"]):
            verdict, right = "RIGHT", right + 1
        else:
            verdict, wrong = "WRONG", wrong + 1
        print(f"{number}. {question}\n   Expected: {expected}\n   Gemini:   {' '.join(answer['text'].split())}\n   {verdict}{': ' + answer['note'] if answer.get('note') else ''}\n")
    print(f"Score: {right} right, {wrong} wrong, {len(exam) - right - wrong} skipped, out of {len(exam)}.")


if __name__ == "__main__":
    main()
