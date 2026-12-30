"""JustRemote — free global remote job board (public job API, all roles).

Used by JobScrappers (broad all-jobs bot): returns every listing from
JustRemote's public jobs API. The bot's normal location/filter rules apply.
"""
from datetime import datetime, timedelta, timezone

from .common import fetch

API_URL = "https://justremote-api.herokuapp.com/api/v1/jobs"
SITE_URL = "https://justremote.co/"
WAT = timezone(timedelta(hours=1))


def _parse_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    now = datetime.now(WAT)
    for fmt in ("%d %b", "%d %B"):
        try:
            dt = datetime.strptime(f"{text} {now.year}", f"{fmt} %Y").replace(
                hour=12, tzinfo=WAT
            )
            if dt > now + timedelta(days=2):
                dt = dt.replace(year=now.year - 1)
            return dt
        except Exception:
            continue
    return None


def scrape_justremote():
    jobs = []
    r = fetch(API_URL, timeout=30)
    if r is None:
        return jobs
    try:
        items = r.json()
    except Exception as e:
        print(f"[justremote] bad JSON: {e}")
        return jobs
    if not isinstance(items, list):
        items = items.get("jobs") or items.get("data") or []

    for item in items:
        title = str(item.get("title") or "").strip()
        href = str(item.get("href") or "").strip().lstrip("/")
        if not title or not href:
            continue
        restrictions = item.get("location_restrictions") or []
        if isinstance(restrictions, str):
            restrictions = [restrictions]
        location = ", ".join(str(x).strip() for x in restrictions if x)
        location = location or str(item.get("job_country") or "").strip() or "Remote"
        category = str(item.get("category") or "").strip()
        remote_type = str(item.get("remote_type") or "").strip() or "Remote"
        description = f"{remote_type} role at {item.get('company_name') or 'company'}"
        if category:
            description += f" ({category} category)"
        description += ". Listed on JustRemote."
        jobs.append({
            "title": title,
            "company": str(item.get("company_name") or "").strip(),
            "location": location[:200],
            "description": description,
            "url": SITE_URL + href,
            "source": "JustRemote",
            "posted": _parse_date(item.get("date")),
        })

    return jobs
