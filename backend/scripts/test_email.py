"""Sends a test email with the settings in .env, and explains what went wrong. Never prints the password.

    python -m scripts.test_email you@example.com
"""

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import ENV_FILE, settings
from app.db.session import SessionLocal
from app.models import User
from app.services.mailer import DeliveryError, email_delivery, reason, send_email, spam_risk

NAMES = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM", "BREVO_API_KEY")


def hide(value: str) -> str:
    """Enough of a login or address to recognise it, and no more."""
    name, at, domain = value.partition("@")
    return f"{name[:2]}***{at}{domain}" if value else "(empty)"


def file_problems(path: Path) -> list[str]:
    """Mistakes in .env that are easy to miss in Notepad."""
    if not path.exists():
        extra = " There is a file named .env.txt. Rename it to .env." if path.with_name(".env.txt").exists() else ""
        return [f"There is no .env file in the backend folder.{extra}"]
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()]
    names = [line.partition("=")[0].strip().upper() for line in lines if "=" in line and not line.startswith("#")]
    problems = [f"{name} is in .env {names.count(name)} times. Only the last one counts, so delete the others." for name in NAMES if names.count(name) > 1]
    problems += [f"{name} has a # in front of it in .env, so it is ignored. Delete the #." for name in NAMES if name not in names and any(line.lstrip("# ").upper().startswith(f"{name}=") for line in lines)]
    return problems


def setting_problems() -> list[str]:
    password = settings.smtp_password.get_secret_value()
    # Windows, or a VS Code terminal, can hold an old value that wins over .env.
    problems = [f"{name} is also set in this window, and that value wins over .env. Open a new PowerShell window outside VS Code." for name in NAMES if name in os.environ]
    key = settings.brevo_api_key.get_secret_value().strip()
    if key:
        if not key.startswith("xkeysib-"):
            problems.append("BREVO_API_KEY is not an API key. A Brevo API key starts with xkeysib-.")
        if "@" not in settings.mail_from:
            problems.append("MAIL_FROM must be the sender address you verified in Brevo.")
        return problems
    if not settings.smtp_host:
        problems.append("SMTP_HOST is empty, so no email is sent. Codes appear in the RetainIQ API window instead.")
    if not settings.smtp_user or not password:
        problems.append("SMTP_USER or SMTP_PASSWORD is empty.")
    if "@" not in (settings.mail_from or settings.smtp_user):
        problems.append("MAIL_FROM must be an email address.")
    if "brevo" in settings.smtp_host:
        if password.startswith("xkeysib-"):
            problems.append("SMTP_PASSWORD holds a Brevo API key. Move it to BREVO_API_KEY, or use an SMTP key, which starts with xsmtpsib-.")
        if not settings.mail_from:
            problems.append("MAIL_FROM is empty. Set it to the sender address you verified in Brevo.")
    return problems


def account_note(email: str) -> str:
    try:
        with SessionLocal() as session:
            user = session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    except SQLAlchemyError:
        return "The database can't be reached, so the account was not checked."
    if user is None:
        return "No RetainIQ account uses this address, so \"Forgot password\" and \"Email me a code\" send nothing to it. Create an account first."
    return "This address has a RetainIQ account." + ("" if user.email_verified_at else " Its email isn't confirmed yet.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("to", help="where to send the test")
    to = parser.parse_args().to

    print("Settings in use")
    if settings.brevo_api_key.get_secret_value():
        print("  BREVO_API_KEY  set, so emails go through Brevo's web address and the SMTP values are not used")
    print(f"  SMTP_HOST      {settings.smtp_host or '(empty)'}\n  SMTP_PORT      {settings.smtp_port}\n  SMTP_USER      {hide(settings.smtp_user)}")
    print(f"  SMTP_PASSWORD  {'set, ' + str(len(settings.smtp_password.get_secret_value())) + ' characters' if settings.smtp_password.get_secret_value() else '(empty)'}\n  MAIL_FROM      {hide(settings.mail_from)}\n")

    problems = file_problems(ENV_FILE) + setting_problems()
    for problem in problems:
        print(f"PROBLEM: {problem}")
    risk = spam_risk()
    if risk:
        print(f"SPAM RISK: {risk}\n")
    if email_delivery() != "email":
        sys.exit(1)

    print("Sending a test email...")
    try:
        send_email(to, "RetainIQ test email", "This is a test. Your RetainIQ email settings work.")
    except DeliveryError as error:
        cause = error.__cause__
        print(f"\nNOT SENT: {reason(cause)}\nAnswer:   {type(cause).__name__}: {cause}")
        sys.exit(1)
    print("\nSENT: the mail server accepted the email. Look in the inbox and in Spam.")
    print("If it doesn't arrive in 5 minutes, open the provider's log. In Brevo: Transactional > Logs. \"Sender not valid\" there means MAIL_FROM is not a verified sender.")
    print(account_note(to))


if __name__ == "__main__":
    main()
