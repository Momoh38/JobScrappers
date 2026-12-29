"""Jobzilla Nigeria — Remote jobs in Nigeria & Worldwide only.

https://www.jobzilla.ng/jobs-in-remote
Nigerian job board; free to read and apply.
"""
import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from .common import fetch

BASE = "https://www.jobzilla.ng"
PAGE_URLS = [f"{BASE}/jobs-in-remote"] + [
    f"{BASE}/jobs-in-remote?page={n}" for n in range(2, 4)
]
WAT = timezone(timedelta(hours=1))
DATE_RE = re.compile(r"on\s+([A-Z][a-z]{2}\s+\d{1,2},\s+\d{4})")


def _parse_date(text):
    m = DATE_RE.search(text or "")
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%b %d, %Y").replace(tzinfo=WAT)
    except Exception:
        return None


def scrape_jobzilla_remote():
    jobs, seen = [], set()

    for url in PAGE_URLS:
        r = fetch(url, timeout=25)
        if r is None:
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select("div.card-body.content"):
            link = card.select_one("h2 a[href]")
            if not link:
                continue
            href = link["href"].strip()
            job_url = href if href.startswith("http") else f"{BASE}{href}"
            if job_url in seen:
                continue

            raw_title = " ".join(link.get_text(" ", strip=True).split())
            if not raw_title:
                continue
            seen.add(job_url)

            if " at " in raw_title:
                title, company = raw_title.rsplit(" at ", 1)
            else:
                title, company = raw_title, ""

            desc_el = card.select_one("p.mb-0")
            description = " ".join(desc_el.get_text(" ", strip=True).split()) if desc_el else raw_title
            meta_el = card.select_one(".post-meta")
            meta_text = meta_el.get_text(" ", strip=True) if meta_el else ""
            if "remote" not in meta_text.lower() and "remote" not in raw_title.lower():
                continue

            jobs.append({
                "title": title.strip(),
                "company": company.strip(),
                "location": "Remote (Nigeria/Worldwide)",
                "description": description[:6000],
                "url": job_url,
                "source": "Jobzilla Remote",
                "posted": _parse_date(meta_text),
            })

    return jobs
