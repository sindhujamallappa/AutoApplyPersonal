"""Open a job link in a persistent Chromium context, detect the ATS, and scrape the JD.

Uses Playwright's persistent context against data/chrome_profile/ so LinkedIn
(and any other site you log into manually) stays signed in across runs.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from playwright.async_api import BrowserContext, Page, async_playwright

from config import CHROME_PROFILE_DIR


@dataclass
class JobContext:
    url: str
    apply_url: str
    company: str
    title: str
    jd_text: str
    ats: str  # linkedin | workday | greenhouse | lever | generic


def detect_ats(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "linkedin.com" in host:
        return "linkedin"
    if "myworkdayjobs.com" in host or "workday" in host:
        return "workday"
    if "greenhouse.io" in host or "boards.greenhouse.io" in host:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    if "ashbyhq.com" in host:
        return "ashby"
    return "generic"


async def _text_or_empty(page: Page, selector: str) -> str:
    try:
        el = await page.query_selector(selector)
        if el:
            return (await el.inner_text()).strip()
    except Exception:  # noqa: BLE001
        pass
    return ""


async def extract_job_context(page: Page, url: str, ats: str) -> JobContext:
    """Best-effort scrape of company / title / JD text for the detected ATS."""
    company = title = jd_text = ""
    apply_url = url

    if ats == "linkedin":
        title = await _text_or_empty(page, ".top-card-layout__title, h1.t-24")
        company = await _text_or_empty(page, ".topcard__org-name-link, .top-card-layout__second-subline a")
        jd_text = await _text_or_empty(page, ".show-more-less-html__markup, .jobs-description__content")
    elif ats == "greenhouse":
        title = await _text_or_empty(page, ".app-title, h1")
        company = await _text_or_empty(page, ".company-name, .app-company-name")
        jd_text = await _text_or_empty(page, "#content, .content")
    elif ats == "lever":
        title = await _text_or_empty(page, ".posting-headline h2, h2")
        company = await _text_or_empty(page, ".main-header-text, .posting-headline .company")
        jd_text = await _text_or_empty(page, ".section-wrapper, .posting-page")
    elif ats == "workday":
        title = await _text_or_empty(page, "h2[data-automation-id='jobPostingHeader'], h1")
        jd_text = await _text_or_empty(page, "div[data-automation-id='jobPostingDescription']")
    else:
        title = await _text_or_empty(page, "h1")
        jd_text = await _text_or_empty(page, "main") or await _text_or_empty(page, "article") or await _text_or_empty(page, "body")

    if not jd_text:
        jd_text = (await page.inner_text("body"))[:20000]

    if not company:
        company = urlparse(url).netloc.replace("www.", "").split(".")[0].title()

    return JobContext(
        url=url,
        apply_url=apply_url,
        company=company or "Unknown",
        title=title or "Unknown Role",
        jd_text=jd_text.strip(),
        ats=ats,
    )


async def open_context(headless: bool = False) -> tuple[async_playwright().__class__, BrowserContext]:  # type: ignore
    """Open the persistent Playwright context. Returns (playwright_instance, context).

    Caller is responsible for closing both:
        p, ctx = await open_context()
        try:
            ...
        finally:
            await ctx.close()
            await p.stop()
    """
    p = await async_playwright().start()
    ctx = await p.chromium.launch_persistent_context(
        user_data_dir=str(CHROME_PROFILE_DIR),
        headless=headless,
        viewport={"width": 1366, "height": 900},
        accept_downloads=True,
    )
    return p, ctx


async def navigate(url: str, *, headless: bool = False) -> tuple[BrowserContext, Page, JobContext]:
    """Open URL in a persistent context and return (context, page, job_context).

    Caller closes the context when done.
    """
    p, ctx = await open_context(headless=headless)
    # Reuse first existing page if any
    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    await page.goto(url, wait_until="domcontentloaded")
    await page.wait_for_timeout(2000)
    ats = detect_ats(url)
    job = await extract_job_context(page, url, ats)
    return ctx, page, job


async def setup_profile() -> None:
    """Open a window so you can manually log into LinkedIn / any ATS once.

    Run: python -m navigator
    """
    p, ctx = await open_context(headless=False)
    page = await ctx.new_page()
    await page.goto("https://www.linkedin.com/login")
    print("Log into LinkedIn (and any other ATSes you use). Close the window when done.")
    try:
        await page.wait_for_event("close", timeout=0)
    except Exception:  # noqa: BLE001
        pass
    await ctx.close()
    await p.stop()


if __name__ == "__main__":
    import asyncio
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--setup":
        asyncio.run(setup_profile())
    else:
        url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"

        async def _go() -> None:
            ctx, page, job = await navigate(url)
            print(f"ATS: {job.ats}\nCompany: {job.company}\nTitle: {job.title}\nJD chars: {len(job.jd_text)}")
            await ctx.close()

        asyncio.run(_go())
