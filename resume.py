"""Resume conversion utilities: docx <-> markdown, markdown -> PDF."""
from __future__ import annotations

from pathlib import Path

import markdown as md_lib

from config import RESUME_DOCX, RESUME_MD


def docx_to_markdown(docx_path: Path = RESUME_DOCX, cache_path: Path = RESUME_MD) -> str:
    """Convert master .docx resume to markdown. Caches result on disk."""
    if cache_path.exists() and cache_path.stat().st_mtime >= docx_path.stat().st_mtime:
        return cache_path.read_text()

    if not docx_path.exists():
        raise FileNotFoundError(
            f"Master resume not found at {docx_path}. Drop your resume_master.docx in the project root."
        )

    import pypandoc

    md = pypandoc.convert_file(str(docx_path), "gfm", extra_args=["--wrap=none"])
    cache_path.write_text(md)
    return md


CSS = """
@page { size: Letter; margin: 0.6in 0.7in; }
body { font-family: 'Helvetica', 'Arial', sans-serif; color: #222; font-size: 10.5pt; line-height: 1.35; }
h1 { font-size: 18pt; margin: 0 0 4pt 0; border-bottom: 1.5pt solid #222; padding-bottom: 3pt; }
h2 { font-size: 12pt; text-transform: uppercase; letter-spacing: 0.5pt; margin: 12pt 0 4pt 0; border-bottom: 0.5pt solid #888; padding-bottom: 1pt; }
h3 { font-size: 11pt; margin: 8pt 0 2pt 0; }
p, li { margin: 2pt 0; }
ul { margin: 2pt 0 4pt 0; padding-left: 16pt; }
a { color: #1a4f8b; text-decoration: none; }
"""


def markdown_to_pdf(md_text: str, out_path: Path) -> Path:
    """Render markdown to a styled PDF using weasyprint."""
    from weasyprint import HTML, CSS as WeasyCSS

    html_body = md_lib.markdown(md_text, extensions=["extra", "sane_lists"])
    html_doc = f"<!doctype html><html><head><meta charset='utf-8'></head><body>{html_body}</body></html>"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_doc).write_pdf(str(out_path), stylesheets=[WeasyCSS(string=CSS)])
    return out_path


if __name__ == "__main__":
    text = docx_to_markdown()
    print(text[:500])
