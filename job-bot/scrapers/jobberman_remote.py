"""Jobberman Nigeria — Remote (Work From Home) listings only.

https://www.jobberman.com/jobs/remote
Nigerian job board; free to read and apply. The remote category and the
Customer Service & Support remote sub-category are scraped.
"""
import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from .common import fetch

BASE = "https://www.jobberman.com"
PAGE_URLS = [f"{BASE}/jobs/remote"] + [
    f"{BASE}/jobs/remote?page={n}" for n in range(2, 5)
]
PAGE_URLS.append(f"{BASE}/jobs/customer-service-support/remote")
WAT = timezone(timedelta(hours=1))

AGO_RE = re.compile(r"Posted\s+(today|yesterday|(\d+)\s+(hour|day|week|month)s?\s+ago)", re.I)


def _parse_posted(text):
    m = AGO_RE.search(text or "")
    if not m:
        return None
    now = datetime.now(WAT)
    if m.group(1).lower() == "today":
        return now
    if m.group(1).lower() == "yesterday":
        return now - timedelta(days=1)
    n = int(m.group(2))
    unit = m.group(3).lower()
    delta = {
        "hour": timedelta(hours=n),
        "day": timedelta(days=n),
        "week": timedelta(weeks=n),
        "month": timedelta(days=30 * n),
    }[unit]
    return now - delta


def scrape_jobberman_remote():
    jobs, seen = [], set()

    for url in PAGE_URLS:
        r = fetch(url, timeout=25)
        if r is None:
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select('article[data-cy="listing-cards-components"]'):
            link = card.select_one('a[data-cy="listing-title-link"]') or card.select_one("h3 a[href]")
            if not link or not link.get("href"):
                continue
            href = link["href"].strip()
            job_url = href if href.startswith("http") else f"{BASE}{href}"
            if job_url in seen:
                continue

            title = " ".join(link.get_text(" ", strip=True).split())
            if not title:
                continue
            seen.add(job_url)

            company_el = card.select_one("p span.truncate") or card.select_one("span.truncate")
            company = " ".join(company_el.get_text(" ", strip=True).split()) if company_el else ""

            text = " ".join(card.get_text(" ", strip=True).split())
            lower = text.lower()
            if "hybrid" in lower:
                location = "Hybrid (Nigeria)"
            elif "on-site" in lower or "onsite" in lower:
                location = "On-site (Nigeria)"
            else:
                location = "Remote (Nigeria)"

            jobs.append({
                "title": title,
                "company": company,
                "location": location,
                "description": text[:6000],
                "url": job_url,
                "source": "Jobberman Remote",
                "posted": _parse_posted(text),
            })

    return jobs
