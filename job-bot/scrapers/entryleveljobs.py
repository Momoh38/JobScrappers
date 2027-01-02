"""EntryLevelJobs.co — free entry-level job board (all remote roles).

https://entryleveljobs.co/jobs/
robots.txt disallows /search and /.netlify/, so this scraper reads the allowed
server-rendered /jobs/ page to discover all remote role category pages, then
returns every remote listing card from those pages without customer-support
filtering. The bot's normal location filter applies.
"""
import time
from datetime import datetime, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import fetch

LIST_URL = "https://entryleveljobs.co/jobs/"
BASE_URL = "https://entryleveljobs.co"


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


def _split_company_location(value):
    raw = " ".join(str(value or "").split())
    if " · " in raw:
        company, location = raw.rsplit(" · ", 1)
        return company.strip(), location.strip() or "Remote"
    if "·" in raw:
        company, location = raw.rsplit("·", 1)
        return company.strip(), location.strip() or "Remote"
    return raw, "Remote"


def _remote_role_urls(html_text):
    soup = BeautifulSoup(html_text, "html.parser")
    urls = []
    seen = set()
    for link in soup.select('a[href*="/jobs/"]'):
        href = (link.get("href") or "").strip()
        if not href.startswith("/jobs/") or not href.endswith("/remote/"):
            continue
        url = urljoin(BASE_URL, href)
        if url in seen:
            continue
        seen.add(url)
        urls.append(url)
    return urls


def _parse_cards(html_text, source="EntryLevelJobs"):
    soup = BeautifulSoup(html_text, "html.parser")
    jobs = []
    seen = set()

    for card in soup.select("li.job-card"):
        link = card.select_one(".job-card__title a[href]")
        if not link:
            continue
        href = (link.get("href") or "").strip()
        title = " ".join(link.get_text(" ", strip=True).split())
        if not title or not href:
            continue
        url = urljoin(BASE_URL, href)
        if url in seen:
            continue

        tags = [
            " ".join(tag.get_text(" ", strip=True).split())
            for tag in card.select(".job-card__meta .tag")
        ]
        tags = [tag for tag in tags if tag]
        lower_tags = {tag.lower() for tag in tags}
        if lower_tags and "remote" not in lower_tags and not any("remote" in t for t in lower_tags):
            continue
        seen.add(url)

        company_el = card.select_one(".job-card__company")
        company, location = _split_company_location(
            company_el.get_text(" ", strip=True) if company_el else ""
        )
        time_el = card.select_one(".job-card__meta time")
        posted = _parse_date(time_el.get("datetime") if time_el else "")
        pay_el = card.select_one(".job-card__meta .tag--pay")
        salary = " ".join(pay_el.get_text(" ", strip=True).split()) if pay_el else ""

        description = f"{title} at {company} ({location})."
        if tags:
            description += f" Work type: {', '.join(tags)}."
        description += " Remote entry-level role listed on EntryLevelJobs.co."

        job = {
            "title": title,
            "company": company,
            "location": location[:200],
            "description": description[:3000],
            "url": url,
            "source": source,
            "posted": posted,
        }
        if salary:
            job["salary"] = salary
        jobs.append(job)

    return jobs


def scrape_entryleveljobs():
    jobs = []
    seen = set()
    r = fetch(LIST_URL, timeout=30)
    if r is None:
        return jobs
    for url in _remote_role_urls(r.text):
        page = fetch(url, timeout=30)
        if page is None:
            continue
        for job in _parse_cards(page.text):
            if job["url"] in seen:
                continue
            seen.add(job["url"])
            jobs.append(job)
        time.sleep(0.25)
    return jobs
