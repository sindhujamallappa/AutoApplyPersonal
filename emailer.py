"""Gmail SMTP email sender. Uses an App Password (not your real Gmail password)."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from config import (
    GMAIL_ADDRESS,
    GMAIL_APP_PASSWORD,
    NOTIFICATION_EMAIL,
)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def _send(msg: EmailMessage) -> None:
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        raise RuntimeError("GMAIL_ADDRESS and GMAIL_APP_PASSWORD must be set in .env")
    ctx = ssl.create_default_context()
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
        s.starttls(context=ctx)
        s.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD.replace(" ", ""))
        s.send_message(msg)


def _attach(msg: EmailMessage, path: Path, mime: tuple[str, str]) -> None:
    data = Path(path).read_bytes()
    msg.add_attachment(data, maintype=mime[0], subtype=mime[1], filename=Path(path).name)


def send_missing_info(
    job_title: str,
    company: str,
    job_url: str,
    missing_fields: list[str],
    filled: dict[str, str] | None = None,
    screenshot: Path | None = None,
    job_id: str = "",
) -> None:
    """Email the user when an application is paused waiting for info."""
    msg = EmailMessage()
    msg["Subject"] = f"[AutoApply] Missing info: {job_title} @ {company}"
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = NOTIFICATION_EMAIL

    filled_lines = "\n".join(f"  - {k}: {v}" for k, v in (filled or {}).items()) or "  (none)"
    missing_lines = "\n".join(f"  - {f}" for f in missing_fields) or "  (none)"

    body = f"""\
Your AutoApply run is paused.

Role: {job_title}
Company: {company}
Link: {job_url}
Job ID: {job_id}

The browser tab is still open. Please finish the missing fields manually,
submit, then reply in Telegram with:

    /done {job_id}

Missing fields:
{missing_lines}

Fields auto-filled:
{filled_lines}
"""
    msg.set_content(body)

    if screenshot and Path(screenshot).exists():
        _attach(msg, Path(screenshot), ("image", "png"))

    _send(msg)


def send_tracker(xlsx_path: Path, latest_company: str = "", latest_role: str = "") -> None:
    """Email the applications tracker xlsx."""
    msg = EmailMessage()
    subject = "[AutoApply] Applications tracker"
    if latest_company or latest_role:
        subject = f"[AutoApply] Applied: {latest_role} @ {latest_company}"
    msg["Subject"] = subject
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = NOTIFICATION_EMAIL
    msg.set_content(
        "Latest applications tracker attached.\n\n"
        f"Latest entry: {latest_role} @ {latest_company}\n" if latest_company else
        "Latest applications tracker attached."
    )
    if Path(xlsx_path).exists():
        _attach(
            msg,
            Path(xlsx_path),
            ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        )
    _send(msg)


def send_test() -> None:
    msg = EmailMessage()
    msg["Subject"] = "[AutoApply] SMTP test"
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = NOTIFICATION_EMAIL
    msg.set_content("If you see this, Gmail SMTP is working.")
    _send(msg)


if __name__ == "__main__":
    send_test()
    print("test email sent")
