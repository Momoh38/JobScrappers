"""VAHired — free remote talent placement agency (customer-support role pages).

https://www.vahired.com/roles/customer-support-representative
VAHired vets candidates once and pitches them to companies hiring remotely.
It is not a per-vacancy job board: each Customer Experience role page is an
open application/placement pool. The site states it is free for talent and
open to candidates in 40+ countries including Nigeria.

The page data is read from the schema.org Occupation JSON-LD block.
"""
import json

from bs4 import BeautifulSoup

from .common import fetch

BASE = "https://www.vahired.com"
ROLE_SLUGS = [
    "customer-support-representative",
    "live-chat-agent",
    "technical-support-specialist",
    "customer-success-manager",
    "ecommerce-customer-service",
]


def _occupation(soup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except Exception:
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        if not isinstance(items, list):
            items = [items]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "Occupation":
                return item
    return {}


def _pay_text(occupation):
    ranges = occupation.get("estimatedSalary") or []
    if isinstance(ranges, dict):
        ranges = [ranges]
    for item in ranges:
        if not isinstance(item, dict):
            continue
        low, high = item.get("minValue"), item.get("maxValue")
        currency = item.get("currency", "USD")
        symbol = "$" if currency == "USD" else f"{currency} "
        if low is not None and high is not None:
            return f"Typical full-time pay: {symbol}{low:g}–{symbol}{high:g} per month."
        if low is not None:
            return f"Typical full-time pay: from {symbol}{low:g} per month."
    return ""


def scrape_vahired():
    jobs = []

    for slug in ROLE_SLUGS:
        role_url = f"{BASE}/roles/{slug}"
        r = fetch(role_url, timeout=25)
        if r is None:
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        occupation = _occupation(soup)
        title = (occupation.get("name") or "").strip()
        if not title:
            heading = soup.find("h1")
            title = " ".join(heading.get_text(" ", strip=True).split()) if heading else ""
        if not title:
            continue

        meta = soup.find("meta", attrs={"name": "description"})
        meta_desc = " ".join((meta.get("content") or "").split()) if meta else ""
        occ_desc = " ".join((occupation.get("description") or "").split())

        parts = [occ_desc, meta_desc, _pay_text(occupation)]
        parts.append(
            "Remote role open to talent in 40+ countries, including Nigeria "
            "(Global by default; reliable internet and English required). "
            "Apply and get vetted free through VAHired, which matches candidates "
            "with companies hiring now."
        )
        description = " ".join(p for p in parts if p)[:6000]

        jobs.append({
            "title": title,
            "company": "VAHired",
            "location": "Remote — Worldwide (Nigeria eligible)",
            "description": description,
            "url": f"{BASE}/apply?role={slug}",
            "source": "VAHired",
            "posted": None,
        })

    return jobs
