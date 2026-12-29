"""Shared helpers for scrapers."""
import html
import re
import time

import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RemoteJobsNG/1.0; +https://github.com/)",
    "Accept": "application/json, application/xml, text/xml, */*",
}


def fetch(url, params=None, retries=3, timeout=25, headers=None):
    """GET with simple retry/backoff (handles 429). Returns Response or None."""
    request_headers = dict(HEADERS)
    if headers:
        request_headers.update(headers)
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=request_headers, timeout=timeout)
            if r.status_code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except Exception as e:
            print(f"[fetch] {url} attempt {attempt + 1} failed: {e}")
            time.sleep(2 * (attempt + 1))
    return None


def strip_html(text, limit=6000):
    text = html.unescape(text or "")
    text = re.sub(r"<(script|style).*?>.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]
