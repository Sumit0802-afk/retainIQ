"""Sends emails and text messages. Both need an account with a provider, set in .env."""

import logging
import os
import re
import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, parseaddr

import httpx

from app.core.config import refresh_settings, settings
from app.services.email_template import to_html

# Free addresses, and the servers that may send for them.
FREE_MAIL = {
    **dict.fromkeys(("gmail.com", "googlemail.com"), ("gmail.com", "googlemail.com")),
    **dict.fromkeys(("outlook.com", "hotmail.com", "live.com"), ("outlook.com", "office365.com")),
    **dict.fromkeys(("yahoo.com", "yahoo.in", "yahoo.co.in"), ("yahoo.com",)),
    "icloud.com": ("me.com",),
}

BREVO_URL = "https://api.brevo.com/v3/smtp/email"

logger = logging.getLogger("uvicorn.error")


class DeliveryError(Exception):
    """The message couldn't be sent. The text is safe to show."""


class BrevoError(Exception):
    """Brevo answered, but refused the email."""

    def __init__(self, status: int, answer: str) -> None:
        super().__init__(f"Brevo answered {status}: {answer}")
        self.status, self.answer = status, answer.lower()


def email_delivery() -> str:
    """"email", "console" on a developer's computer, or "off" in production without an email account."""
    refresh_settings()
    if settings.brevo_api_key.get_secret_value() or settings.smtp_host:
        return "email"
    return "off" if settings.app_env == "production" else "console"


def sms_ready() -> bool:
    return bool(settings.twilio_account_sid and settings.twilio_auth_token.get_secret_value() and settings.twilio_from)


def reason(error: BaseException | None) -> str:
    """What to do about it, in one or two sentences."""
    if isinstance(error, BrevoError):
        if "activated" in error.answer:
            return "Brevo has not activated sending for your account yet. Ask its support to activate it."
        if "ip address" in error.answer:
            return "Brevo blocked this server's internet address. In Brevo, open Settings > Security > Authorized IPs and deactivate blocking for API keys."
        if error.status == 401:
            return "BREVO_API_KEY is wrong. Create an API key in Brevo and copy it again. It starts with xkeysib-. An SMTP key does not work here."
        if "sender" in error.answer:
            return "Brevo refused MAIL_FROM. Verify that address as a sender first."
        if error.status == 402 or "credit" in error.answer:
            return "Brevo's email limit is used up. The free plan sends 300 emails a day."
        return "Brevo refused the email. Its answer says why."
    if isinstance(error, httpx.HTTPError):
        return "Brevo didn't answer. Check the internet connection and https://status.brevo.com, then try again."
    if isinstance(error, smtplib.SMTPResponseException):
        text = str(error.smtp_error).lower()
        if "not yet activated" in text or "not activated" in text:
            return "The email provider has not activated sending for your account yet. Ask its support to activate SMTP."
        if error.smtp_code == 525 or "unauthorized ip" in text:
            return "The email provider blocked this computer's internet address. In Brevo, open Settings > Security > Authorized IPs and allow it."
        if "address is not verified" in text or "address not verified" in text:
            return "Amazon SES only sends from verified addresses. In its sandbox, the address you send to must be verified too."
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
        return "One of the values has a character that isn't allowed. Type MAIL_FROM and the login again, and copy the key again."
    return "The RetainIQ API window shows the full reason."


def spam_risk() -> str | None:
    """Why inboxes may distrust the sender, when the settings alone show it."""
    address = parseaddr(settings.mail_from or settings.smtp_user)[1].lower()
    domain = address.partition("@")[2]
    own_servers = FREE_MAIL.get(domain)
    through = "Brevo" if settings.brevo_api_key.get_secret_value() else settings.smtp_host
    if own_servers and not through.lower().endswith(own_servers):
        return (
            f"MAIL_FROM is a {domain} address, but the email is sent through {through}. Only {domain}'s own server can prove that it sent such an email, "
            "so inboxes often put it in Spam. Send through that address's own server, or use an address on a domain you own and have verified with the provider."
        )
    return None


def send_with_brevo(to: str, subject: str, body: str, *, test: bool = False) -> None:
    """Brevo checks the key and the format of a test, but never delivers it."""
    key = settings.brevo_api_key.get_secret_value().strip()
    name, address = parseaddr(settings.mail_from)
    # Checked here, because the library's own error would show the key in the log.
    if not (key.isascii() and key.isprintable()):
        raise ValueError("BREVO_API_KEY has a character that isn't allowed")
    if "@" not in address:
        raise ValueError("MAIL_FROM must be the sender address you verified in Brevo")
    response = httpx.post(BREVO_URL, headers={"api-key": key, "accept": "application/json"}, timeout=15, json={
        "sender": {"name": name or settings.app_name, "email": address}, "to": [{"email": to}], "subject": subject,
        "textContent": body, "htmlContent": to_html(subject, body), "headers": {"Auto-Submitted": "auto-generated", **({"X-Sib-Sandbox": "drop"} if test else {})},
    })
    if not response.is_success:
        raise BrevoError(response.status_code, response.text[:300])


def check_email() -> dict[str, str]:
    """Whether codes can be sent, and what to fix if not. Anyone can read the answer, so it never holds a key or an address."""
    delivery = email_delivery()
    if settings.brevo_api_key.get_secret_value():
        try:
            send_with_brevo(parseaddr(settings.mail_from)[1], "RetainIQ email check", "This is a test.", test=True)
        except BrevoError as error:
            return {"status": "failed", "through": "Brevo API", "problem": f"{reason(error)} (Brevo answered {error.status}.)"}
        except ValueError as error:
            return {"status": "failed", "through": "Brevo API", "problem": f"{error}."}
        except httpx.HTTPError as error:
            return {"status": "failed", "through": "Brevo API", "problem": reason(error)}
        return {"status": "accepted", "through": "Brevo API", "problem": ""}
    problem = "" if settings.smtp_host else "No email account is set up."
    if settings.app_env == "production":
        similar = sorted(name for name in os.environ if "brevo" in name.lower() and re.fullmatch(r"[A-Za-z_ ]{1,30}", name))
        if settings.smtp_password.get_secret_value().strip().startswith("xkeysib-"):
            problem = "The Brevo API key is in SMTP_PASSWORD. Move it to BREVO_API_KEY."
        elif similar:
            # The names go to the log, because anyone can open this check.
            logger.warning("BREVO_API_KEY is empty or missing. These similar names are set: %s.", ", ".join(similar))
            problem = "BREVO_API_KEY is empty or missing, but a similar name is set. The server's log shows which one."
        else:
            problem = "BREVO_API_KEY is not set, so emails go through SMTP. Many free hosts block that."
    return {"status": "not checked" if delivery == "email" else delivery, "through": f"SMTP port {settings.smtp_port}" if settings.smtp_host else "nothing", "problem": problem}


def send_with_smtp(to: str, subject: str, body: str) -> None:
    name, address = parseaddr(settings.mail_from or settings.smtp_user)
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = formataddr((name or settings.app_name, address)), to, subject
    # The provider adds the Message-ID. One made here would claim to come from gmail.com, which looks forged.
    message["Date"], message["Auto-Submitted"] = formatdate(localtime=True), "auto-generated"
    message.set_content(body)
    # Mail apps that can't show the designed version use the plain text above.
    message.add_alternative(to_html(subject, body), subtype="html")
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


def send_email(to: str, subject: str, body: str) -> None:
    delivery = email_delivery()
    if delivery == "off":
        raise DeliveryError("Emails can't be sent yet, because no email account is set up.")
    if delivery == "console":
        logger.warning("Email is not set up, so this message is shown here instead.\n\n    To: %s\n    %s\n\n    %s\n", to, subject, body.replace("\n", "\n    "))
        return
    try:
        if settings.brevo_api_key.get_secret_value():
            send_with_brevo(to, subject, body)
        else:
            send_with_smtp(to, subject, body)
    # ValueError covers a password or address with characters that email doesn't allow.
    except (OSError, smtplib.SMTPException, httpx.HTTPError, BrevoError, ValueError) as error:
        logger.error("Couldn't send an email: %s. %s To check the settings, run: python -m scripts.test_email", error, reason(error))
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
