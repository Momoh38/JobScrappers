"""web3.career — free Web3 remote job board (all remote roles).

https://web3.career/remote-jobs
Reads listing pages with schema.org JobPosting JSON-LD entries. Used by
JobScrappers without the customer-support restriction.
"""
import html
import json
import re
import time
from datetime import datetime, timezone

from .common import fetch, strip_html

BASE_URL = "https://web3.career"
LIST_PATH = "/remote-jobs"
MAX_PAGES = 10


def _parse_date(value):
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            continue
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _jsonld_jobs(html_text):
    jobs = []
    for m in re.finditer(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html_text,
        re.S | re.I,
    ):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                jobs.append(item)
    return jobs


def _location(item):
    req = item.get("applicantLocationRequirements")
    if isinstance(req, dict):
        name = str(req.get("name") or "").strip()
        if name:
            return name
    if isinstance(req, list) and req:
        names = [str(x.get("name") or "").strip() for x in req if isinstance(x, dict)]
        names = [n for n in names if n]
        if names:
            return " / ".join(names)
    loc = item.get("jobLocation")
    if isinstance(loc, dict):
        address = loc.get("address") if isinstance(loc.get("address"), dict) else loc
        parts = []
        for key in ("addressLocality", "addressRegion", "addressCountry"):
            val = str(address.get(key) or "").strip()
            if val and val not in parts:
                parts.append(val)
        if parts:
            return ", ".join(parts)
    return "Remote"


def _rows(html_text):
    rows = []
    blocks = re.split(r"(?=<tr data-jobid=)", html_text)[1:]
    for block in blocks:
        block = block.split("</tr>", 1)[0]
        href_m = re.search(r'href=["\']?(/[^"\'\s>]+/\d+)["\']?', block)
        if not href_m:
            continue
        href = html.unescape(href_m.group(1))
        salary_m = re.search(r"text-salary[^>]*>(.*?)</p>", block, re.S)
        rows.append({
            "url": BASE_URL + href,
            "salary": strip_html(salary_m.group(1)) if salary_m else "",
        })
    return rows


def scrape_web3career():
    jobs = []
    seen = set()
    failures = 0
    for page in range(1, MAX_PAGES + 1):
        url = f"{BASE_URL}{LIST_PATH}" + (f"?page={page}" if page > 1 else "")
        r = fetch(url, timeout=40)
        if r is None:
            failures += 1
            if failures >= 2:
                break
            continue
        ld_jobs = _jsonld_jobs(r.text)
        rows = _rows(r.text)
        if not ld_jobs:
            failures += 1
            if failures >= 2:
                break
            continue
        failures = 0
        for idx, item in enumerate(ld_jobs):
            row = rows[idx] if idx < len(rows) else {}
            job_url = row.get("url") or ""
            title = str(item.get("title") or "").strip()
            if not title or not job_url or job_url in seen:
                continue
            seen.add(job_url)
            org = item.get("hiringOrganization") or {}
            company = str(org.get("name") if isinstance(org, dict) else org or "").strip()
            description = strip_html(str(item.get("description") or ""))
            if row.get("salary"):
                description = (description + f" Salary: {row['salary']}.").strip()[:6000]
            jobs.append({
                "title": title,
                "company": company,
                "location": _location(item)[:200],
                "description": description or f"{title} at {company}. Remote role on web3.career.",
                "url": job_url,
                "source": "Web3.career",
                "posted": _parse_date(item.get("datePosted")),
            })
        if page < MAX_PAGES:
            time.sleep(0.5 if page % 3 else 2.0)
    return jobs
