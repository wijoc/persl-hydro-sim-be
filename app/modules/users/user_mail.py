"""Content of the emails the users module sends. Texts come from app/core/message_i18n.py (mail.* keys)."""
from pathlib import Path

from app.core.config import settings
from app.core.mail import email_templates, render_email
from app.core.message_i18n import message

_templates = email_templates(Path(__file__).parent / "templates")


def account_created_email(
    full_name: str | None, username: str, email: str, organization: str, role: str, password: str,
) -> tuple[str, str, str]:
    """Login details of a new account, with the password the admin set. Returns (subject, plain text, html)."""
    app = settings.SMTP_FROM_NAME
    link = settings.FRONTEND_LOGIN_URL
    subject = message("mail.account_created_subject").format(app = app)

    greeting = message("mail.account_created_greeting").format(name = full_name or username)
    intro = message("mail.account_created_intro").format(app = app)
    details = [
        (message("mail.account_created_full_name"), full_name or "-"),
        (message("mail.account_created_username"), username),
        (message("mail.account_created_email"), email),
        (message("mail.account_created_organization"), organization),
        (message("mail.account_created_role"), role),
    ]
    password_label = message("mail.account_created_password")
    login_hint = message("mail.account_created_login_hint")
    action = message("mail.account_created_action")
    warning = message("mail.account_created_warning")
    ignore = message("mail.account_created_ignore")

    lines = "\n".join(f"{label}: {value}" for label, value in details + [(password_label, password)])
    text = f"{greeting}\n\n{intro}\n\n{lines}\n\n{login_hint}\n{action}: {link}\n\n{warning}\n\n{ignore}\n"
    html = render_email(
        _templates, "account_created_email.html", subject,
        greeting = greeting, intro = intro, details = details, password_label = password_label, password = password,
        login_hint = login_hint, action = action, link = link, link_fallback = message("mail.link_fallback"),
        warning = warning, ignore = ignore,
    )
    return subject, text, html
