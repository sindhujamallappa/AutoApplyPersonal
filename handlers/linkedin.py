"""LinkedIn Easy Apply handler. Walks the multi-step modal and stops at Review.

Limitations:
- Only works on jobs with the green "Easy Apply" badge.
- Requires you to be logged into LinkedIn (persistent profile).
- Stops before submission for v1 — user submits manually after reviewing.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult
from handlers.generic import fill as generic_fill

MAX_STEPS = 8


async def _click_if_visible(page: Page, selectors: list[str]) -> bool:
    for sel in selectors:
        try:
            el = await page.query_selector(sel)
            if el and await el.is_visible():
                await el.click()
                await page.wait_for_timeout(1500)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


async def fill(page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    opened = await _click_if_visible(
        page,
        [
            "button.jobs-apply-button:has-text('Easy Apply')",
            "button:has-text('Easy Apply')",
        ],
    )
    if not opened:
        return FillResult(
            status="error",
            notes="Could not find 'Easy Apply' button — job may require external apply.",
        )

    aggregate_filled: dict[str, str] = {}
    aggregate_missing: list[str] = []

    for step in range(MAX_STEPS):
        await page.wait_for_timeout(1200)
        step_result = await generic_fill(page, profile, resume_pdf)
        aggregate_filled.update(step_result.filled)
        aggregate_missing.extend(step_result.missing)

        if await _click_if_visible(page, ["button[aria-label='Review your application']"]):
            break
        moved = await _click_if_visible(
            page,
            [
                "button[aria-label='Continue to next step']",
                "button[aria-label='Next']",
                "footer button.artdeco-button--primary",
            ],
        )
        if not moved:
            break

    status = "missing_fields" if aggregate_missing else "ready_to_submit"
    return FillResult(
        status=status,
        filled=aggregate_filled,
        missing=sorted(set(aggregate_missing)),
        notes="Stopped at Review step. Submit manually after sanity check.",
    )
