"""SkipTheDrive — free remote job board (all categories, listing cards only).

Uses only allowed `/job-category/...` pages from the public sitemap.
robots.txt disallows `/job/`, `/page/`, `/*/page/` and search query URLs, so
this scraper never fetches job detail pages or paginated listings.
"""
import html
import re
import time
from datetime import datetime, timedelta, timezone

from .common import fetch

SITEMAP_URL = "https://www.skipthedrive.com/sitemap.xml"
WAT = timezone(timedelta(hours=1))
BLOCK_RE = re.compile(
    r'<div class="post-content">(.*?)(?=<!-- wp:themify-builder/canvas /-->|<div class="post-content">|<div class="pagination)',
    re.S,
)
TITLE_RE = re.compile(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a></h2>', re.S)
COMPANY_RE = re.compile(r"custom_fields_company_name[^>]*>(.*?)</span>", re.S)
DATE_RE = re.compile(r"custom_fields_job_date[^>]*>(.*?)</span>", re.S)
TYPE_RE = re.compile(r"custom_fields_job_type_inner[^>]*>(.*?)</span>", re.S)
EXCERPT_RE = re.compile(r'<span class="excerpt_part">(.*?)</span>', re.S)


def _clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def _parse_relative_date(value):
    text = _clean(value).lower()
    m = re.search(r"(\d+)\s*(minute|hour|day|week|month)s?\s+ago", text)
    if not m:
        return None
    amount = int(m.group(1))
    unit = m.group(2)
    if unit == "minute":
        delta = timedelta(minutes=amount)
    elif unit == "hour":
        delta = timedelta(hours=amount)
    elif unit == "day":
        delta = timedelta(days=amount)
    elif unit == "week":
        delta = timedelta(weeks=amount)
    else:
        delta = timedelta(days=amount * 30)
    return datetime.now(WAT) - delta


def _parse_page(html_text):
    jobs = []
    seen = set()
    for block in BLOCK_RE.findall(html_text):
        m = TITLE_RE.search(block)
        if not m:
            continue
        url = html.unescape(m.group(1)).strip()
        title = _clean(m.group(2))
        if not title or not url or url in seen:
            continue
        seen.add(url)
        comp = COMPANY_RE.search(block)
        date = DATE_RE.search(block)
        typ = TYPE_RE.search(block)
        ex = EXCERPT_RE.search(block)
        company = _clean(comp.group(1)) if comp else ""
        excerpt = _clean(ex.group(1)) if ex else ""
        description = excerpt or f"{title} at {company}."
        if typ and _clean(typ.group(1)):
            description += f" Job type: {_clean(typ.group(1))}."
        jobs.append({
            "title": title,
            "company": company,
            "location": "Remote",
            "description": description[:3000],
            "url": url,
            "source": "SkipTheDrive",
            "posted": _parse_relative_date(date.group(1)) if date else None,
        })
    return jobs


def scrape_skipthedrive():
    jobs = []
    seen = set()
    r = fetch(SITEMAP_URL, timeout=30)
    if r is None:
        return jobs
    categories = []
    for loc in re.findall(r"<loc>([^<]+)</loc>", r.text):
        if "/job-category/" in loc and loc not in categories:
            categories.append(loc.strip())
    for url in categories:
        page = fetch(url, timeout=30)
        if page is None:
            continue
        for job in _parse_page(page.text):
            if job["url"] in seen:
                continue
            seen.add(job["url"])
            jobs.append(job)
        time.sleep(0.25)
    return jobs
