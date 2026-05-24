"""Tailor master resume markdown to a job description using Claude.

Only the Skills and Summary sections are rewritten; everything else is preserved.
The master resume is cached via prompt caching, so subsequent applications
pay ~0.1x for that portion.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, TAILORED_DIR
from resume import docx_to_markdown, markdown_to_pdf

SYSTEM_PROMPT = (
    "You are a resume editor. You are given a candidate's master resume in "
    "markdown and a target job description. Modify ONLY the Skills section "
    "and the Summary/Objective section (if present) so that they align with "
    "the job description. Preserve every other section (experience, education, "
    "projects, etc.) verbatim. Do NOT invent experience, employers, degrees, "
    "dates, or accomplishments. Re-order and re-word existing skills to "
    "emphasize what the JD asks for; you may drop skills that are clearly "
    "irrelevant. Return the FULL updated resume in markdown, with no preamble "
    "or commentary."
)


def _slug(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return s[:max_len] or "untitled"


def tailor_resume(
    job_description: str,
    company: str,
    role: str,
    master_md: str | None = None,
) -> tuple[Path, Path]:
    """Tailor master resume to a JD. Returns (md_path, pdf_path)."""
    if not ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY not set in .env")

    master_md = master_md or docx_to_markdown()

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=16000,
        system=[
            {"type": "text", "text": SYSTEM_PROMPT},
            {
                "type": "text",
                "text": f"<master_resume>\n{master_md}\n</master_resume>",
                "cache_control": {"type": "ephemeral"},
            },
        ],
        messages=[
            {
                "role": "user",
                "content": (
                    f"Tailor my resume for this role.\n\n"
                    f"Company: {company}\n"
                    f"Role: {role}\n\n"
                    f"<job_description>\n{job_description}\n</job_description>"
                ),
            }
        ],
    )

    tailored_md = "".join(b.text for b in response.content if b.type == "text").strip()

    print(
        f"[tailor] tokens — input: {response.usage.input_tokens}, "
        f"cache_read: {response.usage.cache_read_input_tokens}, "
        f"cache_write: {response.usage.cache_creation_input_tokens}, "
        f"output: {response.usage.output_tokens}"
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = f"{timestamp}_{_slug(company)}_{_slug(role)}"
    md_path = TAILORED_DIR / f"{base}.md"
    pdf_path = TAILORED_DIR / f"{base}.pdf"

    md_path.write_text(tailored_md)
    markdown_to_pdf(tailored_md, pdf_path)
    return md_path, pdf_path


if __name__ == "__main__":
    import sys
    jd_path = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if not jd_path or not jd_path.exists():
        print("usage: python tailor.py <jd.txt>")
        sys.exit(1)
    md, pdf = tailor_resume(
        job_description=jd_path.read_text(),
        company="DryRun",
        role="Software Engineer",
    )
    print(f"wrote {md}\nwrote {pdf}")
