from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

from .config import Settings
from .db import Database


def parse_cadence(reminder_days: str) -> list[int]:
    days: list[int] = []
    for part in (reminder_days or "2,5,8").split(","):
        part = part.strip()
        if part.isdigit() and int(part) > 0:
            days.append(int(part))
    return sorted(set(days)) or [2, 5, 8]


def build_missing_item_reminder(portal: dict[str, Any], portal_url: str) -> dict[str, Any]:
    pending_slots = [s for s in portal["slots"] if s["status"] != "passed"]
    cadence = parse_cadence(portal.get("reminder_days", "2,5,8"))
    sent_count = len(portal.get("reminders", []))
    next_day = cadence[min(sent_count, len(cadence) - 1)]

    if not pending_slots:
        return {
            "needed": False,
            "reason": "All asset slots have passed pre-flight. Automatic reminders are paused.",
            "day_step": next_day,
            "missing_slots": [],
            "subject": "",
            "body": "",
        }

    bullet_lines = []
    slot_titles = []
    for slot in pending_slots:
        tag = "Needs fix/review" if slot["status"] == "flagged" else "Not uploaded yet"
        slot_titles.append(slot["title"])
        bullet_lines.append(f"- {slot['title']} ({tag}) — {slot['spec_summary']}")

    subject = (
        f"[{portal['agency_name']}] Quick reminder: {len(pending_slots)} item(s) still needed for {portal['project_name']}"
    )
    body = (
        f"Hi {portal['client_name']},\n\n"
        f"To keep your {portal['project_name']} launch on schedule, we only need {len(pending_slots)} remaining item(s):\n\n"
        + "\n".join(bullet_lines)
        + f"\n\nUpload directly here (no login required):\n{portal_url}\n\n"
        "Tip: Don't have the original vector logo or CSV handy? Open any slot and click "
        "'Forward to Designer' to send a 1-click upload link to your designer or supplier.\n\n"
        f"— {portal['agency_name']} Onboarding Team"
    )
    return {
        "needed": True,
        "reason": f"{len(pending_slots)} slot(s) still pending (Day {next_day} cadence nudge).",
        "day_step": next_day,
        "missing_slots": slot_titles,
        "subject": subject,
        "body": body,
    }


def dispatch_reminder(
    db: Database,
    settings: Settings,
    portal: dict[str, Any],
    portal_url: str,
) -> dict[str, Any]:
    preview = build_missing_item_reminder(portal, portal_url)
    if not preview["needed"]:
        return {"sent": False, "preview": preview}

    delivery_mode = "outbox"
    if settings.smtp_host and portal.get("client_email"):
        msg = EmailMessage()
        msg["Subject"] = preview["subject"]
        msg["From"] = settings.from_email
        msg["To"] = portal["client_email"]
        msg.set_content(preview["body"])
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.starttls()
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        delivery_mode = "smtp"

    log = db.log_reminder(
        portal_id=portal["id"],
        recipient_email=portal["client_email"],
        day_step=preview["day_step"],
        missing_slots=preview["missing_slots"],
        subject=preview["subject"],
        body=preview["body"],
        delivery_mode=delivery_mode,
    )
    return {"sent": True, "delivery_mode": delivery_mode, "log": log, "preview": preview}
