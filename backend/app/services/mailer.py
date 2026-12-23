"""Sends emails and text messages. Both need an account with a provider, set in .env."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

import httpx

from app.core.config import settings

logger = logging.getLogger("uvicorn.error")


class DeliveryError(Exception):
    """The message couldn't be sent. The text is safe to show."""


def email_delivery() -> str:
    """"email", "console" on a developer's computer, or "off" in production without an email account."""
    if settings.smtp_host:
        return "email"
    return "off" if settings.app_env == "production" else "console"


def sms_ready() -> bool:
    return bool(settings.twilio_account_sid and settings.twilio_auth_token.get_secret_value() and settings.twilio_from)


def send_email(to: str, subject: str, body: str) -> None:
    delivery = email_delivery()
    if delivery == "off":
        raise DeliveryError("Emails can't be sent yet, because no email account is set up.")
    if delivery == "console":
        logger.warning("Email is not set up, so this message is shown here instead.\n\n    To: %s\n    %s\n\n    %s\n", to, subject, body.replace("\n", "\n    "))
        return
    try:
        sender = settings.mail_from or settings.smtp_user
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = sender, to, subject
        # Mail without these two is more likely to be treated as spam.
        message["Date"], message["Message-ID"] = formatdate(localtime=True), make_msgid(domain=parseaddr(sender)[1].partition("@")[2] or None)
        message.set_content(body)
        secure = ssl.create_default_context()
        if settings.smtp_port == 465:
            server = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=secure)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        with server:
            if settings.smtp_port != 465:
                server.starttls(context=secure)
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password.get_secret_value())
            server.send_message(message)
    # ValueError covers a password or address with characters that email doesn't allow.
    except (OSError, smtplib.SMTPException, ValueError) as error:
        logger.error("Couldn't send an email: %s. To check the settings, run: python -m scripts.test_email", error)
        raise DeliveryError("The email couldn't be sent. Try again in a minute.") from error


def send_email_later(to: str, subject: str, body: str) -> None:
    """For background tasks, where nobody is waiting for the result."""
    try:
        send_email(to, subject, body)
    except DeliveryError as error:
        logger.error("Email not sent: %s", error)


def send_sms(to: str, body: str) -> None:
    if not sms_ready():
        raise DeliveryError("Text messages can't be sent yet, because no SMS account is set up.")
    sid = settings.twilio_account_sid
    try:
        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, settings.twilio_auth_token.get_secret_value()), data={"To": to, "From": settings.twilio_from, "Body": body}, timeout=15,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        logger.error("Couldn't send a text message: %s", error)
        raise DeliveryError("The text message couldn't be sent. Check the number, then try again.") from error
