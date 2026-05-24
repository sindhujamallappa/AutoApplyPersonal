"""Lever-hosted forms (jobs.lever.co). Generic filler handles most fields."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult
from handlers.generic import fill as generic_fill


async def fill(page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    # Lever apply link is usually "/apply" appended to the JD URL
    if "/apply" not in page.url:
        try:
            apply = await page.query_selector("a.postings-btn:has-text('Apply'), a:has-text('Apply for this job')")
            if apply:
                await apply.click()
                await page.wait_for_load_state("domcontentloaded")
        except Exception:  # noqa: BLE001
            pass
    result = await generic_fill(page, profile, resume_pdf)
    result.notes = (result.notes + " | Lever form filled.").strip(" |")
    return result
