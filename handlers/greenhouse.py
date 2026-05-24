"""Greenhouse-hosted forms (boards.greenhouse.io). Generic filler handles most fields."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult
from handlers.generic import fill as generic_fill


async def fill(page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    result = await generic_fill(page, profile, resume_pdf)
    result.notes = (result.notes + " | Greenhouse form filled.").strip(" |")
    return result
