"""HotNigerianJobs — Remote / work-from-home listings only.

https://www.hotnigerianjobs.com/field/269/
Nigerian job board; free to read and apply. Weekly recap/compilation posts
are skipped so only individual job listings are returned.
"""
import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from .common import fetch

BASE = "https://www.hotnigerianjobs.com/field/269/"
PAGES = 3
WAT = timezone(timedelta(hours=1))

DATE_RE = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(\d{4})")
SKIP_RE = re.compile(
    r"recap|goody bag|season'?s greetings|job recruitment|\(positions?\)|"
    r"opportunities\b|tenders?\b|vacancy roundup",
    re.I,
)


def _parse_date(text):
    m = DATE_RE.search(text or "")
    if not m:
        return None
    date_str = f"{m.group(1)} {m.group(2)} {m.group(3)}"
    for fmt in ("%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(date_str, fmt).replace(tzinfo=WAT)
        except ValueError:
            continue
    return None


def scrape_hotnigerianjobs_remote():
    jobs, seen = [], set()

    for page in range(PAGES):
        url = BASE if page == 0 else f"{BASE}{page}/"
        r = fetch(url, timeout=25)
        if r is None:
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select("div.mycase"):
            link = card.select_one("span.jobheader h1 a") or card.select_one("span.jobheader a")
            if not link or not link.get("href"):
                continue
            job_url = link["href"].strip()
            if job_url in seen:
                continue

            title = " ".join(link.get_text(" ", strip=True).split())
            if not title or " at " not in title or SKIP_RE.search(title):
                continue
            seen.add(job_url)

            role, company = title.rsplit(" at ", 1)
            role = role.strip()
            company = company.strip()

            posted = _parse_date(card.get_text(" ", strip=True))
            desc_el = card.select_one("div.mycase4")
            description = " ".join(desc_el.get_text(" ", strip=True).split()) if desc_el else ""
            if not description:
                description = title

            jobs.append({
                "title": role,
                "company": company,
                "location": "Remote (Nigeria)",
                "description": description[:6000],
                "url": job_url,
                "source": "HotNigerianJobs Remote",
                "posted": posted,
            })

    return jobs
