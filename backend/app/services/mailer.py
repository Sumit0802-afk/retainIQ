"""Sends emails and text messages. Both need an account with a provider, set in .env."""

import logging
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr

import httpx

from app.core.config import refresh_settings, settings
from app.services.email_template import LOGO, LOGO_ID, to_html

logger = logging.getLogger("uvicorn.error")


class DeliveryError(Exception):
    """The message couldn't be sent. The text is safe to show."""


def email_delivery() -> str:
    """"email", "console" on a developer's computer, or "off" in production without an email account."""
    refresh_settings()
    if settings.smtp_host:
        return "email"
    return "off" if settings.app_env == "production" else "console"


def sms_ready() -> bool:
    return bool(settings.twilio_account_sid and settings.twilio_auth_token.get_secret_value() and settings.twilio_from)


def reason(error: BaseException | None) -> str:
    """What to do about it, in one or two sentences."""
    if isinstance(error, smtplib.SMTPResponseException):
        text = str(error.smtp_error).lower()
        if "not yet activated" in text or "not activated" in text:
            return "The email provider has not activated sending for your account yet. Ask its support to activate SMTP."
        if error.smtp_code == 525 or "unauthorized ip" in text:
            return "The email provider blocked this computer's internet address. In Brevo, open Settings > Security > Authorized IPs and allow it."
        if isinstance(error, smtplib.SMTPAuthenticationError):
            return "The login or key is wrong. Copy SMTP_USER and SMTP_PASSWORD again. For Gmail, use a 16-letter app password. For Brevo, use the login and key from its SMTP page."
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
    return "The RetainIQ API window shows the full reason."


def send_email(to: str, subject: str, body: str) -> None:
    delivery = email_delivery()
    if delivery == "off":
        raise DeliveryError("Emails can't be sent yet, because no email account is set up.")
    if delivery == "console":
        logger.warning("Email is not set up, so this message is shown here instead.\n\n    To: %s\n    %s\n\n    %s\n", to, subject, body.replace("\n", "\n    "))
        return
    try:
        name, address = parseaddr(settings.mail_from or settings.smtp_user)
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = formataddr((name or settings.app_name, address)), to, subject
        # Mail without these two is more likely to be treated as spam.
        message["Date"], message["Message-ID"] = formatdate(localtime=True), make_msgid(domain=address.partition("@")[2] or None)
        message.set_content(body)
        # Mail apps that can't show the designed version use the plain text above.
        message.add_alternative(to_html(subject, body), subtype="html")
        message.get_payload()[1].add_related(LOGO, "image", "png", cid=f"<{LOGO_ID}>", filename="retainiq.png", disposition="inline")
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
        why = "Try again in a minute." if settings.app_env == "production" else reason(error)
        raise DeliveryError(f"The email couldn't be sent. {why}") from error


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
