"""Workable Jobs — jobs.workable.com public search API (all Nigeria listings).

Used by JobScrappers: broad all-jobs source, not limited to customer-support
searches. Fetches the public guest listings for Nigeria and all work
arrangements, then lets the bot's normal filter apply.
"""
import time
from datetime import datetime, timezone

from .common import fetch, strip_html

API_URL = "https://jobs.workable.com/api/v1/jobs"
PAGES = 2
MAX_JOBS = 60
REQUEST_DELAY = 1.5


def _parse_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _company_name(item):
    company = item.get("company")
    if isinstance(company, dict):
        return (company.get("title") or "").strip()
    return str(company or "").strip()


def _location_text(item):
    raw_locations = item.get("locations") or []
    if isinstance(raw_locations, str):
        raw_locations = [raw_locations]
    places = []
    for value in raw_locations:
        place = str(value or "").strip()
        if not place or place.upper() == "TELECOMMUTE":
            continue
        places.append(place)
    if not places:
        location = item.get("location")
        if isinstance(location, dict):
            for key in ("city", "subregion", "countryName"):
                value = location.get(key)
                if value and str(value).strip():
                    places.append(str(value).strip())
    places = list(dict.fromkeys(places))
    return (", ".join(places) or "Remote")[:200]


def _description(item):
    parts = []
    for key, limit in (
        ("description", 3500),
        ("requirementsSection", 1500),
        ("benefitsSection", 1000),
    ):
        text = strip_html(item.get(key) or "", limit=limit)
        if text:
            parts.append(text)
    employment = str(item.get("employmentType") or "").strip()
    if employment:
        parts.append(f"Employment type: {employment}.")
    return " ".join(parts)[:6000]


def scrape_workable():
    jobs = []
    seen = set()
    page_token = ""
    search_id = ""

    for _ in range(PAGES):
        params = {"location": "Nigeria"}
        if page_token:
            params["pageToken"] = page_token
        headers = {"X-Search-Id": search_id} if search_id else None
        response = fetch(API_URL, params=params, timeout=25, headers=headers)
        if response is None:
            break
        try:
            data = response.json()
        except Exception as e:
            print(f"[workable] bad JSON: {e}")
            break

        page_items = data.get("jobs") or []
        if not isinstance(page_items, list):
            break
        for item in page_items:
            if len(jobs) >= MAX_JOBS:
                break
            if not isinstance(item, dict):
                continue
            if item.get("state") and item.get("state") != "published":
                continue
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or "").strip()
            if not title or not url.startswith(("http://", "https://")):
                continue
            key = str(item.get("id") or url)
            if key in seen or url in seen:
                continue
            seen.add(key)
            seen.add(url)

            jobs.append({
                "id": f"workable_{item.get('id') or key}",
                "title": title,
                "company": _company_name(item),
                "location": _location_text(item),
                "description": _description(item),
                "url": url,
                "source": "Workable",
                "posted": _parse_date(item.get("created")),
            })

        search_id = response.headers.get("X-Search-Id") or data.get("searchId") or search_id
        page_token = data.get("nextPageToken") or ""
        if not page_items or not page_token or len(jobs) >= MAX_JOBS:
            break
        time.sleep(REQUEST_DELAY)

    return jobs
