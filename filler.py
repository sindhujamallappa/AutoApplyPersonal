"""Dispatch to the right ATS handler based on detected ATS."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult
from handlers import generic, greenhouse, lever, linkedin, workday

HANDLERS = {
    "linkedin": linkedin.fill,
    "greenhouse": greenhouse.fill,
    "lever": lever.fill,
    "workday": workday.fill,
    "generic": generic.fill,
}


async def fill_form(ats: str, page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    handler = HANDLERS.get(ats, generic.fill)
    return await handler(page, profile, resume_pdf)
