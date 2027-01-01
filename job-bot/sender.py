"""
sender.py — Formats and sends job listings to Telegram.
UPDATED: Monthly reports only + cumulative total jobs
"""

import os
import requests
import time
import re
import json
from datetime import datetime, timedelta, timezone

# Rate limiting
_last_message_time = 0
MIN_MESSAGE_INTERVAL = 1.5
MAX_RETRIES = 3

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID")
BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

# File to track cumulative stats
CUMULATIVE_STATS_FILE = "cumulative_stats.json"
CUMULATIVE_SCHEMA_VERSION = 2
WAT = timezone(timedelta(hours=1))


def _new_month_bucket():
    return {
        "runs": 0,
        "found": 0,
        "sent": 0,
        "filtered": 0,
        "location_filtered": 0,
        "seen": 0,
        "failed": 0,
        "found_source_counts": {},
        "sent_source_counts": {},
    }


def _fresh_cumulative(now):
    return {
        "schema_version": CUMULATIVE_SCHEMA_VERSION,
        "total_jobs_found": 0,
        "total_jobs_sent": 0,
        "total_months": 0,
        "found_source_counts": {},
        "sent_source_counts": {},
        "first_run": now.isoformat(),
        "month_key": now.strftime("%Y-%m"),
        "month": _new_month_bucket(),
    }


def load_cumulative_stats(now=None):
    """Load cumulative stats (or start clean on legacy schema)."""
    now = now or datetime.now(WAT)
    if os.path.exists(CUMULATIVE_STATS_FILE):
        try:
            with open(CUMULATIVE_STATS_FILE, 'r') as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("schema_version") == CUMULATIVE_SCHEMA_VERSION:
                data.setdefault("total_jobs_found", 0)
                data.setdefault("total_jobs_sent", 0)
                data.setdefault("total_months", 0)
                data.setdefault("found_source_counts", {})
                data.setdefault("sent_source_counts", {})
                data.setdefault("first_run", now.isoformat())
                data.setdefault("month_key", now.strftime("%Y-%m"))
                bucket = _new_month_bucket()
                stored = data.get("month")
                if isinstance(stored, dict):
                    for key, value in stored.items():
                        if key in bucket and isinstance(bucket[key], dict) and isinstance(value, dict):
                            bucket[key] = dict(value)
                        elif key in bucket:
                            bucket[key] = value
                data["month"] = bucket
                return data
            print("     ⚠️ Resetting legacy cumulative stats to accurate schema v2")
        except Exception:
            pass
    return _fresh_cumulative(now)


def save_cumulative_stats(stats):
    """Save cumulative stats to file"""
    try:
        with open(CUMULATIVE_STATS_FILE, 'w') as f:
            json.dump(stats, f, indent=2)
    except Exception:
        pass


def send_with_retry(url, payload, retry_count=0):
    """Send with retry for rate limiting"""
    global _last_message_time
    
    current_time = time.time()
    time_since_last = current_time - _last_message_time
    
    if time_since_last < MIN_MESSAGE_INTERVAL:
        time.sleep(MIN_MESSAGE_INTERVAL - time_since_last)
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        
        if response.status_code == 429:
            error_data = response.json()
            retry_after = error_data.get('parameters', {}).get('retry_after', 5)
            print(f"     ⏳ Rate limited, waiting {retry_after}s...")
            time.sleep(retry_after + 1)
            if retry_count < MAX_RETRIES:
                return send_with_retry(url, payload, retry_count + 1)
            return False
        
        if response.status_code == 200:
            _last_message_time = time.time()
            return True
        
        if response.status_code == 400 and "can't parse entities" in response.text:
            payload['parse_mode'] = None
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code == 200:
                _last_message_time = time.time()
                return True
        
        return False
        
    except Exception as e:
        print(f"     ⚠️ Send error: {e}")
        if retry_count < MAX_RETRIES:
            time.sleep(5)
            return send_with_retry(url, payload, retry_count + 1)
        return False


def clean_title(title: str) -> str:
    """Simple title cleaning - just remove URLs"""
    if not title:
        return "Job Opportunity"
    
    # Remove URLs
    title = re.sub(r'https?://[^\s]+', '', title)
    
    # Remove "Job Scrapper" prefix
    title = re.sub(r'^Job\s+Scrapper[,:]?\s*', '', title, flags=re.IGNORECASE)
    
    # Clean up extra spaces
    title = re.sub(r'\s+', ' ', title)
    title = title.strip()
    
    # If title is too short or generic, use a simple default
    if len(title) < 3 or title.lower() in ['opportunity', 'job', 'vacancy']:
        return "New Job Opening"
    
    # Limit length
    if len(title) > 100:
        title = title[:97] + "..."
    
    return title if title else "Job Opportunity"


def send_job(job: dict) -> bool:
    """Send job to Telegram"""
    url_link = job.get("url", "")
    
    if not url_link or not url_link.startswith("http"):
        print(f"     ⚠️ No valid URL for job")
        return False
    
    if 't.me' in url_link or 'telegram.me' in url_link:
        print(f"     ⚠️ Skipping Telegram link")
        return False
    
    # Clean the title
    title = clean_title(job.get("title", "Job Opportunity"))
    
    # Build the message
    message = f"💼 {title}"
    
    payload = {
        "chat_id": CHANNEL_ID,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
        "reply_markup": {
            "inline_keyboard": [[
                {"text": "🔗 Apply Now", "url": url_link}
            ]]
        }
    }
    
    success = send_with_retry(f"{BASE_URL}/sendMessage", payload)
    
    if success:
        print(f"     ✅ Sent: {title[:50]}...")
        return True
    else:
        print(f"     ❌ Failed: {title[:50]}")
        return False


def _add_map(target: dict, values: dict):
    for key, value in (values or {}).items():
        try:
            n = int(value or 0)
        except Exception:
            continue
        if n:
            target[key] = target.get(key, 0) + n


def _add_run(bucket: dict, stats: dict):
    defaults = _new_month_bucket()
    for key, value in defaults.items():
        bucket.setdefault(key, value)
        if isinstance(value, dict) and not isinstance(bucket[key], dict):
            bucket[key] = {}
    bucket["runs"] += 1
    found = stats.get("found")
    if found is None:
        found = (
            int(stats.get("sent", 0) or 0)
            + int(stats.get("filtered", 0) or 0)
            + int(stats.get("location_filtered", 0) or 0)
        )
    bucket["found"] += int(found or 0)
    bucket["sent"] += int(stats.get("sent", 0) or 0)
    bucket["filtered"] += int(stats.get("filtered", 0) or 0)
    bucket["location_filtered"] += int(stats.get("location_filtered", 0) or 0)
    bucket["seen"] += int(stats.get("seen", 0) or 0)
    bucket["failed"] += int(stats.get("failed", 0) or 0)
    found_sources = stats.get("found_by_source")
    if found_sources is None:
        found_sources = stats.get("source_counts") or {}
    _add_map(bucket["found_source_counts"], found_sources)
    _add_map(bucket["sent_source_counts"], stats.get("sent_by_source") or {})


def send_stats(stats: dict, now=None):
    """
    Called once per run. Adds this run to the current month's totals.
    When the first run of a NEW month happens, sends ONE report covering the
    previous month, folds it into lifetime totals, and starts a fresh month.
    """
    now = now or datetime.now(WAT)
    this_key = now.strftime("%Y-%m")
    cum = load_cumulative_stats(now)

    if cum["month_key"] != this_key:
        if cum["month"]["runs"] > 0:
            if not send_monthly_report(cum, now):
                save_cumulative_stats(cum)
                return
        cum["month_key"] = this_key
        cum["month"] = _new_month_bucket()

    _add_run(cum["month"], stats)
    save_cumulative_stats(cum)
    print("     📊 Stats recorded (report is sent on the first run of next month)")


def _first_of_next_month(now: datetime) -> str:
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(year, month, 1).strftime("%B 1st, %Y")


def send_monthly_report(cum: dict, now: datetime) -> bool:
    """Send the report for the month that just ended and update lifetime totals."""
    month = cum["month"]
    report_month = datetime.strptime(cum["month_key"], "%Y-%m").strftime("%B %Y")
    life_sent = cum["total_jobs_sent"] + month["sent"]
    life_found = cum["total_jobs_found"] + month["found"]
    life_months = cum["total_months"] + 1
    life_found_sources = dict(cum.get("found_source_counts") or {})
    _add_map(life_found_sources, month.get("found_source_counts") or {})
    life_sent_sources = dict(cum.get("sent_source_counts") or {})
    _add_map(life_sent_sources, month.get("sent_source_counts") or {})
    try:
        first_run = datetime.fromisoformat(cum["first_run"]).strftime("%B %Y")
    except Exception:
        first_run = report_month

    lines = [
        f"📊 *Monthly Job Report - {report_month}*",
        f"🕐 Generated: {now.strftime('%d %b %Y, %I:%M %p')} WAT\n",
        f"🔄 Bot runs: *{month['runs']:,}*",
        f"🔍 New jobs found: *{month['found']:,}*",
        f"📨 Jobs sent: *{month['sent']:,}*",
        f"🚫 Filtered out: *{month['filtered']:,}*",
        f"📍 Location-filtered: *{month['location_filtered']:,}*",
    ]
    if month["seen"]:
        lines.append(f"👁️ Duplicates skipped: *{month['seen']:,}*")
    if month["failed"]:
        lines.append(f"⚠️ Failed sends: *{month['failed']:,}*")

    top_sent = sorted(
        month.get("sent_source_counts", {}).items(), key=lambda x: x[1], reverse=True
    )[:5]
    top_sent = [(src, count) for src, count in top_sent if count > 0]
    if top_sent:
        lines.append("\n*Top sources by jobs sent:*")
        lines += [f"  • {src}: {count}" for src, count in top_sent]

    lines += [
        "\n" + "─" * 30,
        f"\n📈 *Lifetime Stats (Since {first_run})*",
        f"🔍 Total jobs found: *{life_found:,}*",
        f"📨 Total jobs sent: *{life_sent:,}*",
        f"📅 Months active: *{life_months}*",
    ]
    top_all = sorted(
        cum.get("sent_source_counts", {}).items(), key=lambda x: x[1], reverse=True
    )[:3]
    top_all = [(src, count) for src, count in top_all if count > 0]
    if life_months > 1 and top_all:
        lines.append("\n*Top sources overall (by jobs sent):*")
        lines += [f"  • {src}: {count}" for src, count in top_all]
    lines.append(f"\n_Next report: {_first_of_next_month(now)}_")

    if not _send_text("\n".join(lines)):
        return False

    cum["total_jobs_sent"] = life_sent
    cum["total_jobs_found"] = life_found
    cum["total_months"] = life_months
    cum["found_source_counts"] = life_found_sources
    cum["sent_source_counts"] = life_sent_sources
    cum["last_report_month"] = cum["month_key"]
    print(f"     📊 Monthly report sent for {report_month}")
    print(f"     📈 Total jobs found since launch: {life_found:,}")
    return True


def send_health_alert(scraper_name: str, consecutive_failures: int):
    """Send health alert to main channel"""
    msg = f"⚠️ *Health Alert*\n`{scraper_name}` failed {consecutive_failures} times."
    _send_text(msg)


def send_alert(scraper_name: str, consecutive_failures: int):
    """Alias for compatibility"""
    send_health_alert(scraper_name, consecutive_failures)


def _send_text(text: str):
    """Send plain text. Returns True if Telegram accepted the message."""
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(f"{BASE_URL}/sendMessage", json=payload, timeout=10)
        time.sleep(0.5)
        return r.status_code == 200
    except Exception as e:
        print(f"     ⚠️ Failed to send text: {e}")
        return False
