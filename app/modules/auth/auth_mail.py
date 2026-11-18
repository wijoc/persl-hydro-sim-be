"""Content of the emails the auth module sends. Texts come from app/core/message_i18n.py (mail.* keys)."""
from pathlib import Path

from app.core.mail import email_templates, render_email
from app.core.message_i18n import message

_templates = email_templates(Path(__file__).parent / "templates")


def password_reset_email(name: str, link: str, minutes: int) -> tuple[str, str, str]:
    """Returns (subject, plain text, html)."""
    subject = message("mail.password_reset_subject")

    greeting = message("mail.password_reset_greeting").format(name = name)
    intro = message("mail.password_reset_intro").format(minutes = minutes)
    action = message("mail.password_reset_action")
    ignore = message("mail.password_reset_ignore")

    text = f"{greeting}\n\n{intro}\n\n{action}: {link}\n\n{ignore}\n"
    html = render_email(
        _templates, "password_reset_email.html", subject,
        greeting = greeting, intro = intro, action = action, link = link,
        link_fallback = message("mail.link_fallback"), ignore = ignore,
    )
    return subject, text, html
