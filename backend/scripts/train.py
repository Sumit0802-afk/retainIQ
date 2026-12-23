"""Lesson 5: trains both models, and puts each one live only if it beats its baseline.

    python -m scripts.train
    python -m scripts.train --dry-run     grade the models, save nothing

Restart the API afterwards, so the website reads the new scores.
"""

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.ml.training import train_all
from app.models import Organization


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="grade the models but save nothing")
    args = parser.parse_args()
    with Session(engine) as session, session.begin():
        org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        outcome = train_all(session, org.id, dry_run=args.dry_run)
        if args.dry_run:
            session.rollback()

    names = {"churn": "Leaving Risk", "ltv": "LTV"}
    for model_type, o in outcome.items():
        if "skipped" in o:
            print(f"{names[model_type]}: not trained. {o['skipped']}")
            continue
        verdict = "beats" if o["score"] > o["baseline"] else "does NOT beat"
        print(f"{names[model_type]}: {o['metric']} {o['score']:.3f} {verdict} the baseline's {o['baseline']:.3f}")
        if o["deployed"]:
            print(f"  Deployed {o['version']}, {o['predictions']:,} customers scored.")
        elif not args.dry_run:
            print(f"  Saved {o['version']} but kept it off the website.")
    if not args.dry_run:
        print("\nRestart the API (Ctrl+C, then uvicorn again) to see the new scores on the website.")


if __name__ == "__main__":
    main()
