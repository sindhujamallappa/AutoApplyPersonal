"""Generic form filler. Walks visible inputs, matches labels/names to profile fields.

Used as a fallback when no ATS-specific handler matches.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from playwright.async_api import Page

from handlers import FillResult

# Map normalized field tokens -> profile path
SYNONYMS: dict[str, tuple[str, ...]] = {
    "first_name": ("first", "given", "firstname", "fname"),
    "last_name": ("last", "family", "surname", "lastname", "lname"),
    "full_name": ("full name", "your name", "name"),
    "email": ("email", "e-mail"),
    "phone": ("phone", "mobile", "telephone", "cell"),
    "address_line1": ("address line 1", "street address", "address1"),
    "city": ("city", "town"),
    "state": ("state", "province", "region"),
    "postal_code": ("zip", "postal", "postcode"),
    "country": ("country",),
    "linkedin": ("linkedin",),
    "github": ("github",),
    "portfolio": ("portfolio", "website", "personal site"),
    "salary_expected_min": ("expected salary", "desired salary", "salary expectation"),
    "authorized_to_work_us": ("authorized to work", "eligible to work", "work authorization"),
    "require_sponsorship": ("require sponsorship", "need sponsorship", "visa sponsorship"),
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _profile_value(profile: dict[str, Any], key: str) -> str | None:
    name = profile.get("name", {}) or {}
    contact = profile.get("contact", {}) or {}
    links = profile.get("links", {}) or {}
    auth = profile.get("work_authorization", {}) or {}
    salary = profile.get("salary", {}) or {}

    mapping = {
        "first_name": name.get("first"),
        "last_name": name.get("last"),
        "full_name": name.get("full") or " ".join(filter(None, [name.get("first"), name.get("last")])),
        "email": contact.get("email"),
        "phone": contact.get("phone"),
        "address_line1": contact.get("address_line1"),
        "city": contact.get("city"),
        "state": contact.get("state"),
        "postal_code": contact.get("postal_code"),
        "country": contact.get("country"),
        "linkedin": links.get("linkedin"),
        "github": links.get("github"),
        "portfolio": links.get("portfolio"),
        "salary_expected_min": salary.get("expected_min"),
        "authorized_to_work_us": _yesno(auth.get("authorized_to_work_us")),
        "require_sponsorship": _yesno(auth.get("require_sponsorship")),
    }
    val = mapping.get(key)
    return str(val) if val not in (None, "", []) else None


def _yesno(v: Any) -> str | None:
    if v is True:
        return "Yes"
    if v is False:
        return "No"
    return None


def _match_key(label_text: str) -> str | None:
    n = _norm(label_text)
    for key, synonyms in SYNONYMS.items():
        for syn in synonyms:
            if syn in n:
                return key
    return None


async def fill(page: Page, profile: dict[str, Any], resume_pdf: Path) -> FillResult:
    filled: dict[str, str] = {}
    missing: list[str] = []
    inputs = await page.query_selector_all(
        "input:not([type=hidden]):not([type=submit]):not([type=button]), textarea, select"
    )

    for el in inputs:
        try:
            if not await el.is_visible():
                continue
        except Exception:  # noqa: BLE001
            continue

        label = ""
        for attr in ("aria-label", "name", "placeholder", "id"):
            v = await el.get_attribute(attr)
            if v:
                label = v
                break
        if not label:
            label_el = await el.evaluate_handle(
                "(el) => el.labels && el.labels[0] ? el.labels[0].innerText : ''"
            )
            label = (await label_el.json_value()) or ""

        key = _match_key(label)
        if not key:
            continue

        val = _profile_value(profile, key)
        if not val:
            missing.append(key)
            continue

        try:
            tag = (await el.evaluate("(e) => e.tagName")).lower()
            if tag == "select":
                await el.select_option(label=val)
            else:
                await el.fill(val)
            filled[key] = val
        except Exception as e:  # noqa: BLE001
            missing.append(f"{key} (fill failed: {e})")

    file_inputs = await page.query_selector_all("input[type=file]")
    for fi in file_inputs:
        try:
            await fi.set_input_files(str(resume_pdf))
            filled["resume"] = resume_pdf.name
            break
        except Exception:  # noqa: BLE001
            continue

    status = "missing_fields" if missing else "ready_to_submit"
    return FillResult(status=status, filled=filled, missing=missing)
