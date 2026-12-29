"""MyJobMag — Remote jobs in Nigeria only.

https://www.myjobmag.com/jobs-by-type/remote
Nigerian job board; free to read and apply.
"""
import re
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from .common import fetch

BASE = "https://www.myjobmag.com"
URLS = [
    f"{BASE}/jobs-by-type/remote",
    f"{BASE}/jobs-by-type/remote/2",
    f"{BASE}/jobs-by-type/remote/3",
]
WAT = timezone(timedelta(hours=1))


def _parse_date(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        day, month = text.split()[:2]
        now = datetime.now(WAT)
        dt = datetime.strptime(f"{int(day)} {month} {now.year}", "%d %B %Y").replace(tzinfo=WAT)
        # "22 December" seen in early January belongs to the previous year.
        if dt > now + timedelta(days=2):
            dt = dt.replace(year=now.year - 1)
        return dt
    except Exception:
        return None


def scrape_myjobmag_remote():
    jobs, seen = [], set()

    for url in URLS:
        r = fetch(url, timeout=25)
        if r is None:
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for card in soup.select("li.job-list-li"):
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

            desc_el = card.select_one(".job-desc")
            description = " ".join(desc_el.get_text(" ", strip=True).split()) if desc_el else raw_title
            date_el = card.select_one("#job-date") or card.select_one(".job-item")
            posted = _parse_date(date_el.get_text(" ", strip=True).split("Featured")[0] if date_el else "")

            jobs.append({
                "title": title.strip(),
                "company": company.strip(),
                "location": "Remote (Nigeria)",
                "description": description[:6000],
                "url": job_url,
                "source": "MyJobMag Remote",
                "posted": posted,
            })

    return jobs
