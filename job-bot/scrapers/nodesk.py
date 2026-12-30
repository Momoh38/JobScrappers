"""NoDesk — free remote job board (all roles, latest remote jobs listing).

https://nodesk.co/remote-jobs/
Reads the public listing cards (title, company, location) without fetching
individual job pages. Used by JobScrappers without the customer-support filter.
"""
import re

from bs4 import BeautifulSoup

from .common import fetch

LIST_URL = "https://nodesk.co/remote-jobs/"
BASE_URL = "https://nodesk.co"


def _parse_cards(html_text):
    soup = BeautifulSoup(html_text, "html.parser")
    jobs = []
    seen = set()
    for li in soup.select("li.dt-s"):
        link = li.select_one("h2 a[href]")
        if not link:
            continue
        href = (link.get("href") or "").strip()
        if not href or href in seen:
            continue
        seen.add(href)
        title = " ".join(link.get_text(" ", strip=True).split())
        company_el = li.select_one("h3")
        company = " ".join(company_el.get_text(" ", strip=True).split()) if company_el else ""

        locations = []
        for h4 in li.find_all("h4"):
            if "remote:" in h4.get_text(" ", strip=True).lower():
                parent = h4.parent
                if parent:
                    for h5 in parent.find_all("h5"):
                        text = h5.get_text(" ", strip=True)
                        if text:
                            locations.append(text)
                break
        location = " / ".join(locations) or "Remote"
        text = " ".join(li.get_text(" ", strip=True).split())
        jobs.append({
            "title": title,
            "company": company,
            "location": location[:200],
            "description": (text or f"{title} at {company}.")[:3000],
            "url": BASE_URL + href if href.startswith("/") else href,
            "source": "NoDesk",
            "posted": None,
        })
    return jobs


def scrape_nodesk():
    r = fetch(LIST_URL, timeout=30)
    if r is None:
        return []
    return _parse_cards(r.text)
