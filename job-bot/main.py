"""
JobScrappers - Job Aggregation Bot

IMPORTANT LEGAL NOTICE:
1. This tool scrapes publicly available job listings.
2. It does not bypass any paywalls or authentication.
3. All data remains the property of respective websites.
4. For educational/non-commercial use only.
5. Respect robots.txt and Terms of Service of all sources.
6. If you are a website owner and want your source removed, contact me.

USE AT YOUR OWN RISK.
"""
""" main.py — Entry point for Job Scraper Bot """

import json
import os
import re
import time
from datetime import datetime

# --- FREE SOURCES (Keep all, just filter better) ---

# --- NEW SOURCES ---
from scrapers.jobsregion import scrape_jobsregion
from scrapers.jobfound import scrape_jobfound

# Nigeria-specific - BEST
from scrapers.jobberman       import scrape_jobberman
from scrapers.myjobmag        import scrape_myjobmag
from scrapers.ngcareers       import scrape_ngcareers
from scrapers.jobgurus        import scrape_jobgurus
# --- NEW SOURCE ---
from scrapers.yeshub import scrape_yeshub

# International / NGO / Africa - GOOD
from scrapers.ngo_jobs        import scrape_ngo_jobs
from scrapers.africa_jobs     import scrape_africa_jobs

# Global Remote - FREE (need better filtering)
from scrapers.remoteok        import scrape_remoteok
from scrapers.remotive        import scrape_remotive
from scrapers.themuse         import scrape_themuse
from scrapers.workingnomads   import scrape_workingnomads
from scrapers.braintrust      import scrape_braintrust
from scrapers.himalayas       import scrape_himalayas
from scrapers.wfh_io          import scrape_wfh_io
from scrapers.virtustant      import scrape_virtustant
from scrapers.hireeast import scrape_hireeast
from scrapers.revicemycv import scrape_revicemycv

# Newly added all-jobs sources (no customer-support-only restriction)
from scrapers.jobspresso      import scrape_jobspresso
from scrapers.workable        import scrape_workable
from scrapers.talentapply     import scrape_talentapply
from scrapers.jobpulseng      import scrape_jobpulseng
from scrapers.jobberman_remote import scrape_jobberman_remote
from scrapers.myjobmag_remote import scrape_myjobmag_remote
from scrapers.jobzilla_remote import scrape_jobzilla_remote
from scrapers.hotnigerianjobs_remote import scrape_hotnigerianjobs_remote
from scrapers.vahired         import scrape_vahired
from scrapers.justremote      import scrape_justremote
from scrapers.cryptojobslist  import scrape_cryptojobslist
from scrapers.web3career      import scrape_web3career
from scrapers.skipthedrive    import scrape_skipthedrive
from scrapers.nodesk          import scrape_nodesk
from scrapers.entryleveljobs  import scrape_entryleveljobs

# Social Media - GOOD (Nigeria-friendly, NEVER filter)
from scrapers.telegram_channels import scrape_telegram_channels


from filter import is_halal
from sender import send_job, send_stats, send_health_alert

SEEN_JOBS_FILE = "seen_jobs.json"
HEALTH_FILE    = "scraper_health.json"
STATS_FILE     = "run_stats.json"


domain_request_count = {}
MAX_REQUESTS_PER_DOMAIN_PER_RUN = 30

def check_rate_limit(domain):
    if domain in domain_request_count:
        if domain_request_count[domain] >= MAX_REQUESTS_PER_DOMAIN_PER_RUN:
            print(f"⚠️ Rate limit reached for {domain}, skipping...")
            return False
    domain_request_count[domain] = domain_request_count.get(domain, 0) + 1
    return True

# Countries/locations to filter out (Nigerians can't apply)
FILTER_LOCATIONS = [
    # Specific countries
    'us', 'usa', 'united states', 'canada', 'uk', 'united kingdom',
    'germany', 'france', 'italy', 'spain', 'portugal', 'netherlands',
    'belgium', 'switzerland', 'austria', 'sweden', 'norway', 'denmark',
    'finland', 'ireland', 'australia', 'new zealand',
    'brazil', 'mexico', 'argentina', 'chile', 'colombia', 'peru',
    'philippines', 'malaysia', 'singapore', 'japan', 'south korea',
    'israel', 'uae', 'dubai', 'qatar', 'kuwait', 'saudi arabia',
    'latin america', 'south america', 'north america', 'europe', 'asia', 'oceania',
    
    # Location patterns
    'must be based in', 'must reside in', 'right to work',
    'us citizen', 'green card', 'security clearance',
]

# GOOD locations (Nigeria-friendly)
GOOD_LOCATIONS = [
    'remote', 'worldwide', 'global', 'anywhere', 'work from home',
    'nigeria', 'lagos', 'abuja', 'africa', 'kenya', 'ghana', 'south africa'
]

# Sources that are ALWAYS Nigeria-friendly (never filter by location)
ALWAYS_KEEP_SOURCES = [
    "Telegram",  # Telegram channels are Nigerian job groups
    "Jobberman",  # Nigerian job board
    "MyJobMag",   # Nigerian job board
    "NGCareers",  # Nigerian job board
    "JobGurus",   # Nigerian job board
    "Africa Jobs", # African jobs
    "NGO / UN Jobs", # UN jobs often in Africa
    "JobPulseNG",          # Nigerian job board
    "Jobberman Remote",    # Nigerian job board
    "MyJobMag Remote",     # Nigerian job board
    "Jobzilla Remote",     # Nigerian job board
    "HotNigerianJobs Remote",  # Nigerian job board
    "VAHired",             # Nigeria-eligible remote placements
]


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r") as f:
            try:
                return json.load(f)
            except Exception:
                return default
    return default


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def update_health(health: dict, name: str, success: bool) -> dict:
    if name not in health:
        health[name] = {"failures": 0, "last_success": None}
    if success:
        health[name]["failures"] = 0
        health[name]["last_success"] = datetime.now().isoformat()
    else:
        health[name]["failures"] += 1
        if health[name]["failures"] == 3:
            send_health_alert(name, 3)
    return health


def is_location_nigeria_friendly(location: str, title: str = "", description: str = "", source: str = "") -> bool:
    """
    Check if job location is accessible from Nigeria.
    ALWAYS returns True for sources in ALWAYS_KEEP_SOURCES (like Telegram).
    """
    # SOURCES THAT ARE ALWAYS NIGERIA-FRIENDLY (never filter)
    if source in ALWAYS_KEEP_SOURCES:
        return True
    
    if not location:
        return True  # No location specified, assume remote
    
    location_lower = location.lower()
    combined = f"{location_lower} {title.lower()} {description.lower()}"
    
    # First check if it's explicitly good (remote/nigeria/africa)
    for good in GOOD_LOCATIONS:
        if good in combined:
            # But also check for contradictions (e.g., "remote - US only")
            for bad in FILTER_LOCATIONS:
                if bad in combined:
                    return False
            return True
    
    # Then check if it contains any bad locations
    for bad in FILTER_LOCATIONS:
        if bad in combined:
            print(f"     📍 Location filtered: '{bad}' in '{location}' (source: {source})")
            return False
    
    # If location is a single country name not in good list, likely restricted
    single_country = re.match(r'^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?$', location_lower)
    if single_country and location_lower not in GOOD_LOCATIONS:
        print(f"     📍 Location filtered: single country '{location}' (not remote, source: {source})")
        return False
    
    return True


def clean_remotive_job(job: dict) -> dict:
    """Special handling for Remotive - remove messy descriptions"""
    description = job.get('description', '')
    if description:
        # Try to extract first meaningful paragraph
        lines = description.split('\n')
        clean_desc = []
        for line in lines[:5]:  # First few lines only
            line = line.strip()
            # Skip HTML/CSS garbage
            if line and not line.startswith('<') and len(line) > 10:
                # Remove excessive spaces
                line = re.sub(r'\s+', ' ', line)
                if line not in clean_desc:
                    clean_desc.append(line[:300])
        
        if clean_desc:
            job['description'] = '\n'.join(clean_desc[:2])  # Keep only first 2 lines
        else:
            job['description'] = "🔗 Click 'Apply Now' for full job details."
    
    return job


def run():
    print(f"🚀 Job Scraper Bot — {datetime.now().strftime('%d %b %Y %H:%M')} WAT")
    print(f"✅ Using FREE job sources with smart location filtering\n")
    print(f"📌 Telegram & Nigerian sources are ALWAYS kept (no location filtering)\n")
    
    # ALL FREE SCRAPERS
    scrapers = [

        # NEW SOURCES - Nigerian/African job boards
        ("Jobsregion",          scrape_jobsregion),
        ("Jobfound",            scrape_jobfound),
        
        # Nigeria-specific (MOST RELIABLE - NEVER FILTER)
        ("Jobberman",           scrape_jobberman),
        ("MyJobMag",            scrape_myjobmag),
        ("NGCareers",           scrape_ngcareers),
        ("JobGurus",            scrape_jobgurus),
        ("YesHub",              scrape_yeshub),
        
        # International / NGO / Africa (NEVER FILTER)
        ("NGO / UN Jobs",       scrape_ngo_jobs),
        ("Africa Jobs",         scrape_africa_jobs),
        
        # Global Remote (FILTER these by location)
        ("RemoteOK",            scrape_remoteok),
        ("Remotive",            scrape_remotive),
        ("TheMuse",             scrape_themuse),
        ("WorkingNomads",       scrape_workingnomads),
        ("Braintrust",          scrape_braintrust),
        ("Himalayas",           scrape_himalayas),
        ("WFH.io",              scrape_wfh_io),
        ("Virtustant",          scrape_virtustant),

        # NEW SOURCES (Africa-based, Nigeria-accessible)
        ("HireEast",            scrape_hireeast),
        ("ReviceMyCV",          scrape_revicemycv),

        # Newly added all-jobs sources (no customer-support-only restriction)
        ("Jobspresso",          scrape_jobspresso),
        ("Workable",            scrape_workable),
        ("TalentApply",         scrape_talentapply),
        ("JobPulseNG",          scrape_jobpulseng),
        ("Jobberman Remote",    scrape_jobberman_remote),
        ("MyJobMag Remote",     scrape_myjobmag_remote),
        ("Jobzilla Remote",     scrape_jobzilla_remote),
        ("HotNigerianJobs Remote", scrape_hotnigerianjobs_remote),
        ("VAHired",             scrape_vahired),
        ("JustRemote",          scrape_justremote),
        ("CryptoJobsList",      scrape_cryptojobslist),
        ("Web3.career",         scrape_web3career),
        ("SkipTheDrive",        scrape_skipthedrive),
        ("NoDesk",              scrape_nodesk),
        ("EntryLevelJobs",      scrape_entryleveljobs),

        # Social Media (NEVER FILTER - Nigerian job groups)
        ("Telegram",            scrape_telegram_channels),
    ]
    
    print(f"📍 Scanning {len(scrapers)} job sources (all free)\n")

    seen_jobs = set(load_json(SEEN_JOBS_FILE, []))
    health    = load_json(HEALTH_FILE, {})
    history   = load_json(STATS_FILE, [])

    print(f"📦 Already seen: {len(seen_jobs)} jobs\n")

    all_jobs      = []
    source_counts = {}
    location_filtered = 0

    for name, scraper in scrapers:
        try:
            print(f"  📡 Scraping {name}...")
            jobs = scraper()
            original_count = len(jobs)
            
            # Apply location filtering (but NEVER filter Telegram/Nigerian sources)
            filtered_jobs = []
            for job in jobs:
                location = job.get('location', '')
                title = job.get('title', '')
                description = job.get('description', '')
                
                if is_location_nigeria_friendly(location, title, description, name):
                    filtered_jobs.append(job)
                else:
                    location_filtered += 1
                    if location:
                        print(f"     📍 Filtered: {job.get('title', '?')[:40]}... ({location})")
            
            # Special handling for Remotive (clean descriptions)
            if name == "Remotive":
                filtered_jobs = [clean_remotive_job(job) for job in filtered_jobs]
            
            count = len(filtered_jobs)
            keep_note = " (ALL KEPT)" if name in ALWAYS_KEEP_SOURCES else ""
            print(f"     ✅ Found {original_count} raw, {count} Nigeria-friendly jobs{keep_note}")
            all_jobs.extend(filtered_jobs)
            source_counts[name] = count
            health = update_health(health, name, success=True)
            time.sleep(1)
        except Exception as e:
            print(f"     ❌ {name} FAILED: {e}")
            health = update_health(health, name, success=False)
            source_counts[name] = 0

    print(f"\n📋 Total Nigeria-friendly jobs: {len(all_jobs)}")
    print(f"   📍 Location-filtered: {location_filtered} jobs removed")

    new_count      = 0
    skipped_seen   = 0
    skipped_filter = 0
    failed_send    = 0
    found_count    = 0
    found_by_source = {}
    sent_by_source  = {}

    for job in all_jobs:
        job_url = job.get('url', '')
        if job_url:
            job_id = re.sub(r'[^a-zA-Z0-9_]', '_', job_url)[:200]
        else:
            job_id = f"{job.get('title','')}_{job.get('company','')}"
            job_id = re.sub(r'[^a-zA-Z0-9_]', '_', job_id)[:200]

        if job_id in seen_jobs:
            skipped_seen += 1
            continue

        found_count += 1
        source_name = job.get("source") or "Unknown"
        found_by_source[source_name] = found_by_source.get(source_name, 0) + 1

        if not is_halal(job):
            skipped_filter += 1
            continue

        try:
            success = send_job(job)
            if success:
                seen_jobs.add(job_id)
                new_count += 1
                sent_by_source[source_name] = sent_by_source.get(source_name, 0) + 1
            else:
                failed_send += 1
            time.sleep(0.5)
        except Exception as e:
            failed_send += 1
            print(f"     ⚠️ Failed to send: {e}")

    save_json(SEEN_JOBS_FILE, list(seen_jobs))
    save_json(HEALTH_FILE, health)

    stats = {
        "timestamp":       datetime.now().isoformat(),
        "found":           found_count,
        "sent":            new_count,
        "filtered":        skipped_filter,
        "seen":            skipped_seen,
        "failed":          failed_send,
        "location_filtered": location_filtered,
        "sources":         len(scrapers),
        "source_counts":   source_counts,
        "found_by_source": found_by_source,
        "sent_by_source":  sent_by_source,
    }
    history.append(stats)
    save_json(STATS_FILE, history[-500:])

    send_stats(stats)

    print(f"\n✅ Done!")
    print(f"   📨 Sent:         {new_count}")
    print(f"   🚫 Filtered:     {skipped_filter}")
    print(f"   👁️  Already seen: {skipped_seen}")
    print(f"   📍 Location removed: {location_filtered}")
    print(f"   ❌ Failed:       {failed_send}")
    print(f"\n💡 All {len(scrapers)} sources are FREE - no payment required!")
    print(f"   📌 Telegram & Nigerian sources: ALL jobs kept (Nigeria-friendly)")
    
    print(f"\n📊 Scraper Health:")
    working = []
    failed = []
    for name, h in health.items():
        if h.get('failures', 0) >= 2:
            failed.append(name)
        else:
            working.append(name)
    
    print(f"   ✅ Working: {len(working)} sources")
    if failed:
        print(f"   ❌ Failed: {', '.join(failed)}")


if __name__ == "__main__":
    run()
