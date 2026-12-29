"""TalentApply — talentapply.io public guest job API (all Nigeria listings).

Used by JobScrappers: broad all-jobs source, not limited to support searches
and including onsite, hybrid and remote listings. Fetches the newest pages of
TalentApply's Nigeria feed, then lets the bot's normal filter apply.
"""
import time
from datetime import datetime, timedelta, timezone

from .common import fetch

API_URL = "https://app.talentapply.io/api/v1/guest/job-listings"
SITE_URL = "https://talentapply.io"
COUNTRY_ID = 160  # Nigeria
PER_PAGE = 24
PAGES = 3
MAX_JOBS = 72
REQUEST_DELAY = 1.5
WAT = timezone(timedelta(hours=1))


def _parse_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=WAT)
        return dt
    except Exception:
        return None


def _expired(item):
    valid_until = _parse_date(item.get("valid_through"))
    return bool(valid_until and valid_until < datetime.now(timezone.utc))


def _location(item):
    loc = str(item.get("location") or "").strip()
    if loc:
        return loc[:200]
    if item.get("is_remote"):
        return "Remote (Nigeria)"
    return "Nigeria"


def _description(item):
    parts = []
    excerpt = str(item.get("excerpt") or "").strip()
    if excerpt:
        parts.append(excerpt)
    salary = str(item.get("salary") or "").strip()
    if salary:
        parts.append(f"Salary: {salary}.")
    employment = item.get("type") or item.get("employment_type")
    if isinstance(employment, list):
        employment = ", ".join(str(x) for x in employment if x)
    if employment:
        parts.append(f"Employment type: {employment}.")
    work = str(item.get("work_arrangement") or "").strip()
    if work:
        parts.append(f"Work arrangement: {work}.")
    return " ".join(parts)[:6000]


def _job_url(item):
    slug = str(item.get("slug") or "").strip()
    if slug:
        return f"{SITE_URL}/jobs/{slug}"
    job_id = str(item.get("id") or item.get("identifier") or "").strip()
    if job_id:
        return f"{SITE_URL}/jobs/{job_id}"
    return ""


def scrape_talentapply():
    jobs = []
    seen = set()
    headers = None

    for page in range(1, PAGES + 1):
        params = {
            "per_page": PER_PAGE,
            "country_id": COUNTRY_ID,
            "sort": "recent",
            "page": page,
        }
        response = fetch(API_URL, params=params, timeout=25, headers=headers)
        if response is None:
            break
        try:
            payload = response.json()
        except Exception as e:
            print(f"[talentapply] bad JSON: {e}")
            break

        data = payload.get("data") if isinstance(payload, dict) else None
        page_items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(page_items, list) or not page_items:
            break

        for item in page_items:
            if len(jobs) >= MAX_JOBS:
                break
            if not isinstance(item, dict) or _expired(item):
                continue
            title = str(item.get("title") or "").strip()
            url = _job_url(item)
            if not title or not url.startswith(("http://", "https://")):
                continue
            key = str(item.get("id") or item.get("identifier") or item.get("slug") or url)
            if key in seen or url in seen:
                continue
            seen.add(key)
            seen.add(url)

            jobs.append({
                "id": f"talentapply_{key}",
                "title": title,
                "company": str(item.get("company") or "").strip(),
                "location": _location(item),
                "description": _description(item),
                "url": url,
                "salary": str(item.get("salary") or "").strip(),
                "source": "TalentApply",
                "posted": (
                    _parse_date(item.get("posted_at"))
                    or _parse_date(item.get("posted_date"))
                    or _parse_date(item.get("listed_at"))
                ),
            })

        meta = data.get("pagination_meta") or {}
        if page >= int(meta.get("last_page") or page) or len(jobs) >= MAX_JOBS:
            break
        time.sleep(REQUEST_DELAY)

    return jobs
