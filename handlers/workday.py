"""Workday-hosted forms (myworkdayjobs.com).

Workday usually requires account creation on first apply. v1 best-effort:
detect a sign-up wall, return error w/ note so the missing-info flow takes over.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult
from handlers.generic import fill as generic_fill


async def fill(page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    try:
        apply = await page.query_selector("a[data-automation-id='applyManually'], a[data-automation-id='adventureButton']")
        if apply:
            await apply.click()
            await page.wait_for_load_state("domcontentloaded")
    except Exception:  # noqa: BLE001
        pass

    if "signIn" in page.url or "register" in page.url.lower():
        return FillResult(
            status="error",
            notes="Workday requires account sign-up. Create the account manually, then re-trigger.",
        )

    result = await generic_fill(page, profile, resume_pdf)
    result.notes = (result.notes + " | Workday form filled.").strip(" |")
    return result
