"""Asks the AI Assistant from the terminal, and shows which tools it used.

    python -m scripts.ask --plain "Which customers should I call this week?"    Gemini alone, without our data
    python -m scripts.ask "Which customers should I call this week?"            Gemini with our data
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import Organization
from app.services.ai_assistant import AssistantError, ask_gemini, is_configured
from app.services.analytics import Metrics
from app.services.assistant_tools import ToolBox
from app.services.campaigns import list_campaigns
from app.services.snapshot import build_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question")
    parser.add_argument("--plain", action="store_true", help="ask Gemini without giving it our data")
    args = parser.parse_args()
    if not is_configured():
        sys.exit("No key found. Add a line GEMINI_API_KEY=your_key to backend/.env, and run this from the backend folder.")

    tools = None
    if not args.plain:
        with Session(engine) as session:
            org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
            if org is None:
                sys.exit("The database is empty. Run: python -m scripts.seed")
            tools = ToolBox(Metrics(build_snapshot(session, org.id)), list_campaigns(session, org.id))

    print(f"Model:    {settings.gemini_model}\nQuestion: {args.question}\n")
    try:
        text = ask_gemini(args.question, [], tools)
    except AssistantError as error:
        sys.exit(f"No answer: {error}")
    if tools is None:
        print("Tools used: none, Gemini can't see our data\n")
    else:
        print("Tools used:" if tools.calls else "Tools used: none")
        for name, arguments in tools.calls:
            print(f"  {name}({', '.join(f'{k}={v}' for k, v in arguments.items())})")
        print()
    print(text)
    if tools and tools.table:
        print()
        for row in [tools.table["columns"], *tools.table["rows"]]:
            print("  " + "".join(f"{cell[:22]:<24}" for cell in row))


if __name__ == "__main__":
    main()
