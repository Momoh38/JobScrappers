"""JobPulseNG Opportunities — Nigerian remote + onsite job board (all modes).

https://jobpulseng-opportunities.pages.dev/
The single-page site embeds its full listing in `var JOBS = [...]`.
Used by JobScrappers: returns all active listings (remote, onsite and gigs)
without Remote-Jobs' role/location filter; the bot's normal filter applies.
"""
import json
import re
from datetime import datetime, timedelta, timezone

from .common import fetch

URL = "https://jobpulseng-opportunities.pages.dev/"
WAT = timezone(timedelta(hours=1))
JOBS_RE = re.compile(r"var\s+JOBS\s*=\s*(\[.*?\])\s*;", re.S)


def _parse_added(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=WAT)
        return dt
    except Exception:
        return None


def _parse_posted(value):
    if not value:
        return None
    try:
        return datetime.strptime(str(value).strip(), "%d %b %Y").replace(tzinfo=WAT)
    except Exception:
        return None


def _posted_at(item):
    return _parse_posted(item.get("posted")) or _parse_added(item.get("added"))


def _expired(deadline):
    if not deadline:
        return False
    try:
        d = datetime.strptime(str(deadline)[:10], "%Y-%m-%d").date()
    except Exception:
        return False
    return d < datetime.now(WAT).date()


def _job_url(item):
    url = (item.get("url") or "").strip()
    if url.startswith(("http://", "https://")):
        return url
    slug = (item.get("slug") or "").strip()
    if slug:
        return f"{URL}job/{slug}/"
    return ""


def scrape_jobpulseng():
    jobs = []
    r = fetch(URL, timeout=30)
    if r is None:
        return jobs

    m = JOBS_RE.search(r.text)
    if not m:
        print("[jobpulseng] JOBS data not found")
        return jobs
    try:
        items = json.loads(m.group(1))
    except Exception as e:
        print(f"[jobpulseng] bad JSON: {e}")
        return jobs

    for item in items:
        if _expired(item.get("deadline")):
            continue

        title = (item.get("title") or "").strip()
        url = _job_url(item)
        if not title or not url:
            continue

        parts = [item.get("desc") or "", item.get("req") or ""]
        if item.get("type"):
            parts.append(f"Job type: {item['type']}.")
        if item.get("pay"):
            parts.append(f"Pay: {item['pay']} {item.get('paynote') or ''}".strip())
        description = re.sub(r"\s+", " ", " ".join(parts)).strip()[:6000]

        jobs.append({
            "title": title,
            "company": (item.get("company") or "").strip(),
            "location": (item.get("place") or item.get("shareLoc") or "Remote").strip(),
            "description": description,
            "url": url,
            "source": "JobPulseNG",
            "posted": _posted_at(item),
        })

    return jobs
