"""Excel tracker for applied jobs. Appends a row per submission and emails the file."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

import emailer
from config import TRACKER_PATH

HEADERS = [
    "timestamp_utc",
    "company",
    "role",
    "link",
    "ats",
    "status",
    "resume_pdf",
    "notes",
]


def _ensure_workbook(path: Path = TRACKER_PATH):
    if path.exists():
        return load_workbook(path)
    wb = Workbook()
    ws = wb.active
    ws.title = "Applications"
    ws.append(HEADERS)
    header_fill = PatternFill("solid", fgColor="1A4F8B")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="left", vertical="center")
    widths = [22, 26, 38, 60, 14, 18, 50, 40]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    wb.save(path)
    return wb


def record_application(
    company: str,
    role: str,
    link: str,
    ats: str,
    status: str,
    resume_pdf: str = "",
    notes: str = "",
    email_after: bool = True,
) -> Path:
    """Append a row to the tracker. Optionally email the updated file."""
    wb = _ensure_workbook()
    ws = wb["Applications"]
    ws.append(
        [
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            company,
            role,
            link,
            ats,
            status,
            resume_pdf,
            notes,
        ]
    )
    wb.save(TRACKER_PATH)

    if email_after:
        try:
            emailer.send_tracker(TRACKER_PATH, latest_company=company, latest_role=role)
        except Exception as e:  # noqa: BLE001
            print(f"[tracker] failed to email tracker: {e}")

    return TRACKER_PATH


if __name__ == "__main__":
    record_application(
        company="ExampleCo",
        role="Software Engineer",
        link="https://example.com/jobs/123",
        ats="generic",
        status="submitted",
        resume_pdf="data/tailored_resumes/example.pdf",
        notes="test row",
        email_after=False,
    )
    print(f"row appended to {TRACKER_PATH}")
