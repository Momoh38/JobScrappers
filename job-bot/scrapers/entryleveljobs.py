"""EntryLevelJobs.co — free entry-level job board (general listing, all roles).

https://entryleveljobs.co/jobs/
robots.txt disallows /search and /.netlify/, so this scraper starts from the
allowed general /jobs/ page, follows its server-rendered remote role pages and
returns remote listings that are clearly open to Nigeria-based applicants. The
bot's normal filters still run; there is no customer-support role restriction.
Individual /job/ pages return 403 and are not fetched.
"""
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .common import fetch

LIST_URL = "https://entryleveljobs.co/jobs/"
BASE_URL = "https://entryleveljobs.co"

NIGERIA_LOC = re.compile(
    r"\b(?:nigeria|nigerian|lagos|abuja|port harcourt|ibadan|kano)\b", re.I
)
GLOBAL_LOC = re.compile(
    r"\b(?:worldwide|world wide|globally|global|anywhere|work from anywhere|"
    r"all countries|africa)\b",
    re.I,
)
RESTRICTED_LOC = re.compile(
    r"\b(?:us|u\.s\.|usa|united states|america|americas|north america|canada|"
    r"uk|united kingdom|england|scotland|ireland|europe|european union|eu|emea|"
    r"latam|latin america|south america|asia|apac|australia|new zealand|india|"
    r"pakistan|philippines|singapore|japan|china|south korea|israel|uae|dubai|"
    r"qatar|kuwait|saudi arabia|south africa|kenya|ghana|egypt|morocco)\b",
    re.I,
)
GENERIC_LOC = re.compile(
    r"\b(?:remote|remotely|fully|work|from|home|wfh|flexible|distributed|"
    r"full|part|time|contract|freelance|only|job|position|role|virtual)\b",
    re.I,
)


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


def _is_nigeria_eligible(job):
    location = (job.get("location") or "").strip()
    if not location:
        return True
    if NIGERIA_LOC.search(location):
        return True
    if RESTRICTED_LOC.search(location):
        return False
    if GLOBAL_LOC.search(location):
        return True
    leftover = GENERIC_LOC.sub(" ", location)
    return not re.search(r"[a-z]", leftover, re.I)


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

    def collect(html_text):
        for job in _parse_cards(html_text):
            if job["url"] in seen or not _is_nigeria_eligible(job):
                continue
            seen.add(job["url"])
            jobs.append(job)

    collect(r.text)
    for url in _remote_role_urls(r.text):
        page = fetch(url, timeout=30)
        if page is None:
            continue
        collect(page.text)
        time.sleep(0.25)
    return jobs
