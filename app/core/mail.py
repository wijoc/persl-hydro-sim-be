"""
Outgoing email over SMTP (Gmail by default, see the SMTP_* settings in app/core/config.py).

HTML bodies come from Jinja templates extending templates/email/base.html: see email_templates and render_email.

send_email is blocking: call it from a FastAPI BackgroundTasks task (runs in a thread after the response is sent)
or with `await asyncio.to_thread(send_email, ...)`. It never raises: a failed email is logged, not returned to the user.
"""
import logging
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings
from app.core.message_i18n import current_locale, message

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 15

# Shared layout (header, body, footer): templates/email/base.html
_LAYOUT_DIR = Path(__file__).parent / "templates"


def email_templates(module_dir: Path) -> Environment:
    """Templates of a module's emails; they extend "email/base.html"."""
    return Environment(
        loader = FileSystemLoader([module_dir, _LAYOUT_DIR]),
        autoescape = select_autoescape(["html"]),
    )


def render_email(templates: Environment, name: str, subject: str, **context) -> str:
    """HTML body of an email, with what the layout needs filled in."""
    return templates.get_template(name).render(
        subject = subject,
        app_name = settings.SMTP_FROM_NAME,
        locale = current_locale(),
        footer = message("mail.footer").format(app = settings.SMTP_FROM_NAME),
        year = datetime.now(timezone.utc).year,
        **context,
    )


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    if not settings.SMTP_USERNAME:
        if settings.APP_ENV == "dev":
            logger.warning("SMTP not configured, email not sent.\nTo: %s\nSubject: %s\n\n%s", to, subject, text)
        else:
            logger.error("SMTP not configured, email to %s not sent (subject: %s).", to, subject)
        return

    sender = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    email = EmailMessage()
    email["Subject"] = subject
    email["From"] = formataddr((settings.SMTP_FROM_NAME, sender))
    email["To"] = to
    email.set_content(text)
    if html:
        email.add_alternative(html, subtype = "html")

    context = ssl.create_default_context()
    try:
        if settings.SMTP_PORT == 465:
            # Set SSL
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, context = context, timeout = _TIMEOUT_SECONDS) as smtp:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
                smtp.send_message(email)
        else:
            # Port 587 : plain connection upgraded with STARTTLS (Gmail's recommended setup)
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout = _TIMEOUT_SECONDS) as smtp:
                smtp.starttls(context = context)
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
                smtp.send_message(email)
    except (smtplib.SMTPException, OSError):
        logger.exception("Sending email to %s failed (subject: %s).", to, subject)
        return

    logger.info("Email sent to %s (subject: %s).", to, subject)
