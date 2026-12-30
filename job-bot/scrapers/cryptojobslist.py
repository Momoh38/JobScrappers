"""CryptoJobsList — free crypto/web3 remote job board (all remote roles).

https://cryptojobslist.com/remote
Uses the public HTML listing pages (Next.js `__NEXT_DATA__` JSON). Does not
call `/api/` endpoints, which robots.txt disallows.
"""
import json
import re
import time
from datetime import datetime, timezone

from .common import fetch

LIST_URL = "https://cryptojobslist.com/remote"
JOB_URL = "https://cryptojobslist.com/jobs/"


def _parse_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _next_data(html_text):
    m = re.search(
        r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
        html_text,
        re.S,
    )
    if not m:
        return {}
    try:
        return json.loads(m.group(1)).get("props", {}).get("pageProps", {})
    except Exception:
        return {}


def scrape_cryptojobslist():
    jobs = []
    seen = set()
    total_pages = 1
    page = 1
    while page <= min(total_pages, 20):
        url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
        r = fetch(url, timeout=30)
        if r is None:
            break
        props = _next_data(r.text)
        meta = props.get("meta") or {}
        try:
            total_pages = int(meta.get("totalPages") or total_pages)
        except Exception:
            pass
        items = props.get("jobs") or []
        if not items:
            break
        for item in items:
            slug = str(item.get("seoSlug") or "").strip()
            title = str(item.get("jobTitle") or "").strip()
            key = str(item.get("_id") or item.get("id") or slug)
            if not slug or not title or not key or key in seen:
                continue
            seen.add(key)
            tags = item.get("tags") or []
            if isinstance(tags, list):
                tags = ", ".join(str(t) for t in tags)
            description = f"{title} at {item.get('companyName') or 'company'}. Remote role on CryptoJobsList."
            if tags:
                description += f" Tags: {tags}."
            if item.get("salaryString"):
                description += f" Salary: {item['salaryString']}."
            jobs.append({
                "title": title,
                "company": str(item.get("companyName") or "").strip(),
                "location": str(item.get("jobLocation") or "Remote").strip() or "Remote",
                "description": description[:3000],
                "url": JOB_URL + slug,
                "source": "CryptoJobsList",
                "posted": _parse_date(item.get("publishedAt")),
            })
        page += 1
        if page <= total_pages:
            time.sleep(0.3)
    return jobs
