"""Sends a test email with the settings in .env, and explains what went wrong. Never prints the password.

    python -m scripts.test_email you@example.com
"""

import argparse
import smtplib
import socket
import ssl
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import User
from app.services.mailer import DeliveryError, email_delivery, send_email

NAMES = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM")


def hide(value: str) -> str:
    """Enough of a login or address to recognise it, and no more."""
    name, at, domain = value.partition("@")
    return f"{name[:2]}***{at}{domain}" if value else "(empty)"


def file_problems(path: Path) -> list[str]:
    """Mistakes in .env that are easy to miss in Notepad."""
    if not path.exists():
        extra = " There is a file named .env.txt. Rename it to .env." if path.with_name(".env.txt").exists() else ""
        return [f"There is no .env file in this folder. Run this from the backend folder.{extra}"]
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()]
    names = [line.partition("=")[0].strip().upper() for line in lines if "=" in line and not line.startswith("#")]
    problems = [f"{name} is in .env {names.count(name)} times. Only the last one counts, so delete the others." for name in NAMES if names.count(name) > 1]
    problems += [f"{name} has a # in front of it in .env, so it is ignored. Delete the #." for name in NAMES if name not in names and any(line.lstrip("# ").upper().startswith(f"{name}=") for line in lines)]
    return problems


def setting_problems() -> list[str]:
    password = settings.smtp_password.get_secret_value()
    problems = []
    if not settings.smtp_host:
        problems.append("SMTP_HOST is empty, so no email is sent. Codes appear in the RetainIQ API window instead.")
    if not settings.smtp_user or not password:
        problems.append("SMTP_USER or SMTP_PASSWORD is empty.")
    if "@" not in (settings.mail_from or settings.smtp_user):
        problems.append("MAIL_FROM must be an email address.")
    if "brevo" in settings.smtp_host:
        if password.startswith("xkeysib-"):
            problems.append("SMTP_PASSWORD holds a Brevo API key. Use an SMTP key instead. It starts with xsmtpsib-.")
        if not settings.mail_from:
            problems.append("MAIL_FROM is empty. Set it to the sender address you verified in Brevo.")
    return problems


def reason(error: BaseException | None) -> str:
    """What to do about it, in one or two sentences."""
    if isinstance(error, smtplib.SMTPResponseException):
        text = str(error.smtp_error).lower()
        if "not yet activated" in text or "not activated" in text:
            return "The email provider has not activated sending for your account yet. Ask its support to activate SMTP."
        if error.smtp_code == 525 or "unauthorized ip" in text:
            return "The email provider blocked this computer's internet address. In Brevo, open Settings > Security > Authorized IPs and allow it."
        if isinstance(error, smtplib.SMTPAuthenticationError):
            return "The login or key is wrong. Copy SMTP_USER and SMTP_PASSWORD again. In Brevo, SMTP_USER is the login on the SMTP page, and the password is the SMTP key."
        if isinstance(error, smtplib.SMTPSenderRefused):
            return "The provider refused MAIL_FROM. Verify that address as a sender first."
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "The provider refused the address you are sending to. Check its spelling."
    if isinstance(error, ssl.SSLCertVerificationError):
        return "The secure connection could not be checked. An antivirus or office network may be scanning email. Turn off its email scanning, then try again."
    if isinstance(error, socket.gaierror):
        return "SMTP_HOST could not be found. Check its spelling and your internet connection."
    if isinstance(error, (TimeoutError, ConnectionError, smtplib.SMTPServerDisconnected)):
        return "The mail server didn't answer. Your network or firewall may block this port. Try SMTP_PORT=2525 with Brevo, or a mobile hotspot."
    if isinstance(error, ValueError):
        return "One of the values has a character that isn't allowed. Type SMTP_USER and MAIL_FROM again, and copy the key again."
    return "Send this message to whoever helps you. It holds no password."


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
    print(f"  SMTP_HOST      {settings.smtp_host or '(empty)'}\n  SMTP_PORT      {settings.smtp_port}\n  SMTP_USER      {hide(settings.smtp_user)}")
    print(f"  SMTP_PASSWORD  {'set, ' + str(len(settings.smtp_password.get_secret_value())) + ' characters' if settings.smtp_password.get_secret_value() else '(empty)'}\n  MAIL_FROM      {hide(settings.mail_from)}\n")

    path = Path(".env")
    problems = file_problems(path) + setting_problems()
    for problem in problems:
        print(f"PROBLEM: {problem}")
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
