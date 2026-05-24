"""ATS-specific form-fill handlers.

Each handler exports `async def fill(page, profile, resume_pdf_path) -> FillResult`.
"""
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class FillResult:
    status: Literal["ready_to_submit", "missing_fields", "error"]
    filled: dict[str, str] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)
    notes: str = ""
