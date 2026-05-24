"""Telegram bot entry point.

Listens for messages from your Telegram account, extracts URLs, and triggers
the apply pipeline. Single-user (locked to OWNER_CHAT_ID).

Commands:
  /ping           — health check
  /report         — re-send the latest tracker xlsx
  /done <job_id>  — mark a paused (missing-info) job as manually submitted
  any URL         — start applying for that job
"""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import emailer
import tracker
from config import (
    NOTIFICATION_EMAIL,
    OWNER_CHAT_ID,
    PROFILE_PATH,
    SCREENSHOT_DIR,
    STATE_DIR,
    TELEGRAM_BOT_TOKEN,
    TRACKER_PATH,
    load_profile,
)
from filler import fill_form
from navigator import navigate
from tailor import tailor_resume

URL_RE = re.compile(r"https?://[^\s]+")
PAUSED_STATE = STATE_DIR / "paused.json"


def _owner_only(update: Update) -> bool:
    if not OWNER_CHAT_ID:
        return True  # not configured — allow (single-user local dev)
    return str(update.effective_chat.id) == str(OWNER_CHAT_ID)


def _load_paused() -> dict:
    if PAUSED_STATE.exists():
        return json.loads(PAUSED_STATE.read_text())
    return {}


def _save_paused(data: dict) -> None:
    PAUSED_STATE.write_text(json.dumps(data, indent=2))


async def cmd_ping(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner_only(update):
        return
    await update.message.reply_text("pong")


async def cmd_report(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner_only(update):
        return
    if not TRACKER_PATH.exists():
        await update.message.reply_text("no applications logged yet.")
        return
    try:
        emailer.send_tracker(TRACKER_PATH)
        await update.message.reply_text(f"tracker emailed to {NOTIFICATION_EMAIL}.")
    except Exception as e:  # noqa: BLE001
        await update.message.reply_text(f"failed to email tracker: {e}")


async def cmd_done(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner_only(update):
        return
    args = ctx.args or []
    if not args:
        await update.message.reply_text("usage: /done <job_id>")
        return
    job_id = args[0]
    paused = _load_paused()
    job = paused.pop(job_id, None)
    if not job:
        await update.message.reply_text(f"no paused job with id {job_id}.")
        return
    _save_paused(paused)
    tracker.record_application(
        company=job["company"],
        role=job["role"],
        link=job["url"],
        ats=job["ats"],
        status="manual_submit",
        resume_pdf=job.get("resume_pdf", ""),
        notes="completed manually after pause",
    )
    await update.message.reply_text(
        f"✅ marked {job['role']} @ {job['company']} as manually submitted; tracker emailed."
    )


async def _process_job(update: Update, url: str) -> None:
    msg = await update.message.reply_text(f"🔎 opening {url}")
    try:
        profile = load_profile()
    except FileNotFoundError:
        await msg.edit_text(f"profile.yaml missing at {PROFILE_PATH}.")
        return

    try:
        ctx, page, job = await navigate(url, headless=False)
    except Exception as e:  # noqa: BLE001
        await msg.edit_text(f"❌ navigator failed: {e}")
        return

    await msg.edit_text(f"📝 tailoring resume for {job.title} @ {job.company} ({job.ats})")

    try:
        md_path, pdf_path = tailor_resume(
            job_description=job.jd_text,
            company=job.company,
            role=job.title,
        )
    except Exception as e:  # noqa: BLE001
        await msg.edit_text(f"❌ resume tailoring failed: {e}")
        await ctx.close()
        return

    await msg.edit_text(f"📨 filling form on {job.ats}...")
    try:
        result = await fill_form(job.ats, page, profile, pdf_path)
    except Exception as e:  # noqa: BLE001
        result = None
        await msg.edit_text(f"❌ filler crashed: {e}")
        tracker.record_application(
            company=job.company, role=job.title, link=url, ats=job.ats,
            status="failed", resume_pdf=str(pdf_path), notes=f"filler error: {e}",
        )
        await ctx.close()
        return

    job_id = uuid.uuid4().hex[:8]
    screenshot = SCREENSHOT_DIR / f"{job_id}.png"
    try:
        await page.screenshot(path=str(screenshot), full_page=True)
    except Exception:  # noqa: BLE001
        screenshot = None  # type: ignore

    if result.status == "missing_fields" or result.status == "error":
        paused = _load_paused()
        paused[job_id] = {
            "url": url,
            "company": job.company,
            "role": job.title,
            "ats": job.ats,
            "resume_pdf": str(pdf_path),
            "missing": result.missing,
            "filled": result.filled,
        }
        _save_paused(paused)
        try:
            emailer.send_missing_info(
                job_title=job.title,
                company=job.company,
                job_url=url,
                missing_fields=result.missing or [result.notes or "form could not be filled"],
                filled=result.filled,
                screenshot=screenshot,
                job_id=job_id,
            )
        except Exception as e:  # noqa: BLE001
            await update.message.reply_text(f"warning: missing-info email failed: {e}")

        await msg.edit_text(
            f"⏸ Paused — job_id `{job_id}`\n"
            f"Missing: {', '.join(result.missing) or 'see email'}\n"
            f"Browser is open. After you submit manually, reply `/done {job_id}`.",
            parse_mode="Markdown",
        )
        return

    auto_submit = (profile.get("ats", {}).get(job.ats, {}) or {}).get("auto_submit", False)
    if not auto_submit:
        paused = _load_paused()
        paused[job_id] = {
            "url": url, "company": job.company, "role": job.title, "ats": job.ats,
            "resume_pdf": str(pdf_path), "missing": [], "filled": result.filled,
        }
        _save_paused(paused)
        await msg.edit_text(
            f"✅ Form filled — job_id `{job_id}`\n"
            f"Auto-submit is OFF for {job.ats}. Review the open tab, submit manually, "
            f"then reply `/done {job_id}`.",
            parse_mode="Markdown",
        )
        return

    # Auto-submit path (only enabled if user flipped the flag in profile.yaml)
    submitted = False
    for sel in [
        "button[type=submit]",
        "button:has-text('Submit application')",
        "button:has-text('Submit')",
    ]:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(3000)
                submitted = True
                break
        except Exception:  # noqa: BLE001
            continue

    status = "submitted" if submitted else "failed"
    tracker.record_application(
        company=job.company, role=job.title, link=url, ats=job.ats,
        status=status, resume_pdf=str(pdf_path),
        notes=f"auto-submitted; filled: {len(result.filled)} fields" if submitted else "auto-submit button not found",
    )
    await msg.edit_text(
        f"{'✅ Submitted' if submitted else '⚠️ Filled but submit button not found'}: "
        f"{job.title} @ {job.company}. Tracker emailed."
    )
    await ctx.close()


async def on_message(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _owner_only(update):
        return
    text = update.message.text or ""
    urls = URL_RE.findall(text)
    if not urls:
        await update.message.reply_text("send a job link (or /ping, /report, /done).")
        return
    await _process_job(update, urls[0])


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN not set in .env")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("done", cmd_done))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    print("AutoApplyPersonal bot listening...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
