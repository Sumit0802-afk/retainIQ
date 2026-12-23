"""The RetainIQ look for emails. Built with tables and inline styles, because mail apps ignore most other CSS."""

import re
from html import escape

from app.core.config import settings

FONT = "font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
CODE = re.compile(r"Your code is (\d{6})")


def new_password_advice() -> str:
    """The end of a security alert. Links to localhost are left out, because they make an email look like spam."""
    if settings.is_online:
        return f"choose a new password now: {settings.website_url}/forgot-password"
    return 'choose a new password now with "Forgot password" on the sign-in page.'


def _paragraph(text: str) -> str:
    code = CODE.fullmatch(text)
    if code:
        return (
            f'<p style="margin:0 0 10px;{FONT};font-size:14px;color:#b0b7c8">Your code is</p>'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 22px"><tr>'
            '<td align="center" bgcolor="#1c202a" style="padding:20px 8px 20px 18px;border:1px solid #4a5369;border-radius:14px;'
            f'font-family:Consolas,Menlo,monospace;font-size:34px;font-weight:700;letter-spacing:10px;color:#ffffff">{code[1]}</td></tr></table>'
        )
    # Only our own links become buttons, never one that someone typed into their name.
    words, _, link = text.rpartition(" ") if "\n" not in text else text.rpartition("\n")
    if link.startswith(f"{settings.website_url}/"):
        return (
            f'<p style="margin:0 0 14px;{FONT};font-size:15px;line-height:24px;color:#d5d9e4">{escape(words)}</p>'
            '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 22px"><tr><td bgcolor="#675dd9" style="border-radius:12px">'
            f'<a href="{escape(link)}" style="display:inline-block;padding:13px 26px;{FONT};font-size:15px;font-weight:600;color:#ffffff;text-decoration:none">Choose a new password</a>'
            "</td></tr></table>"
        )
    return f'<p style="margin:0 0 18px;{FONT};font-size:15px;line-height:24px;color:#d5d9e4">{escape(text).replace(chr(10), "<br>")}</p>'


def to_html(subject: str, body: str) -> str:
    """The designed version of a plain-text email. Paragraphs are separated by empty lines."""
    content = "".join(_paragraph(text) for text in body.strip().split("\n\n"))
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="color-scheme" content="dark"><title>{escape(subject)}</title></head>
<body style="margin:0;padding:0;background:#1c202a">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#1c202a"><tr><td align="center" style="padding:32px 14px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#272c39" style="max-width:520px;border:1px solid #363d4d;border-radius:22px">
<tr><td style="padding:28px 32px 0">
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="{FONT};font-size:21px;font-weight:700;color:#ffffff">RetainIQ</td></tr></table>
<h1 style="margin:26px 0 12px;{FONT};font-size:24px;line-height:31px;font-weight:700;color:#ffffff">{escape(subject)}</h1>
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 22px"><tr><td width="56" height="4" bgcolor="#7269e3" style="font-size:0;line-height:0;border-radius:4px;background:linear-gradient(90deg,#7269e3,#98dee3)">&nbsp;</td></tr></table>
</td></tr>
<tr><td style="padding:0 32px 14px">{content}</td></tr>
</table>
<p style="margin:18px 0 0;{FONT};font-size:12px;color:#9aa2b6">Sent by RetainIQ, for the safety of your account.</p>
</td></tr></table>
</body>
</html>
"""
