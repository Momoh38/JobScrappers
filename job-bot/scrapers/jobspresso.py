"""Jobspresso — free global remote job board (all recent job categories).

Used by JobScrappers (broad all-jobs bot): reads the public jobs RSS feed
instead of only the customer-support categories, then lets the bot's normal
location/language filter apply.
"""
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime

from .common import fetch

FEED_URL = "https://jobspresso.co/jobs/feed/"
LOC_RE = re.compile(r"⚲\s*&nbsp;|\u269c\ufe0f?\s*|\u269c\s*")
CREATOR_RE = re.compile(r"^(.*?)(?:<br\s*/?>\s*(?:⚲|&#x269c;)?\s*(?:&nbsp;)?(.*))?$", re.S)


def _parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%a, %d %b %Y %H:%M:%S %z")
    except Exception:
        return None


def scrape_jobspresso():
    jobs = []
    r = fetch(FEED_URL, timeout=30)
    if r is None:
        return jobs

    try:
        root = ET.fromstring(r.content)
    except Exception as e:
        print(f"     ⚠️ Jobspresso RSS parse failed: {e}")
        return jobs

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        if not title or not url:
            continue

        creator_el = item.find("{http://purl.org/dc/elements/1.1/}creator")
        creator = html.unescape(creator_el.text or "") if creator_el is not None else ""
        company, location = creator, "Remote"
        m = CREATOR_RE.match(creator)
        if m:
            company = html.unescape(m.group(1) or "").strip()
            location = html.unescape(m.group(2) or "").strip() or "Remote"

        desc_el = item.find("{http://purl.org/rss/1.0/modules/content/}encoded")
        if desc_el is None:
            desc_el = item.find("description")
        description = re.sub(r"<[^>]+>", " ", html.unescape(desc_el.text or "" if desc_el is not None else ""))
        description = re.sub(r"\s+", " ", description).strip()

        jobs.append({
            "title": title,
            "company": company,
            "location": location,
            "description": description[:3000] or f"{title} at {company} ({location}).",
            "url": url,
            "source": "Jobspresso",
            "posted": _parse_date((item.findtext("pubDate") or "").strip()),
        })

    return jobs
