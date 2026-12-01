# JobScrappers: Skill Guide

A working guide for anyone (human or AI assistant) who needs to understand, maintain, or extend this bot. For setup instructions aimed at new users, see `README.md`.

## What this project does

JobScrappers is an automated job alert bot. Every 30 minutes, GitHub Actions runs a Python script that:

1. Scrapes 15+ job sources (Nigerian job boards, global remote boards, NGO/UN/Africa boards, and public Telegram job channels).
2. Skips jobs that were already sent (deduplication).
3. Filters out jobs Nigerians cannot realistically apply to.
4. Sends each remaining job to a private Telegram channel as a short message with an **Apply Now** button.
5. Sends a monthly stats report on the 1st of each month, and a health alert if a scraper fails repeatedly.

It runs entirely on the GitHub free tier. No server is needed.

## Repository layout

```
.github/workflows/run.yml   Schedule and run config (cron every 30 min)
job-bot/
  main.py                   Orchestrates scrape -> dedupe -> filter -> send
  config.py                 Preferences, e.g. PRIORITY_KEYWORDS
  filter.py                 Location and language filtering rules
  sender.py                 Telegram message formatting and sending
  scrapers/                 One file per job source
requirements.txt            Python dependencies
README.md                   User-facing setup guide and source status
REMOVED_SOURCES.md          Sources dropped and why
CONTRIBUTING.md, DISCLAIMER.md, CONTACT.md, LICENSE
```

## Key facts

- Language: Python. Delivery: Telegram Bot API. Automation: GitHub Actions.
- Secrets (set under Settings > Secrets and variables > Actions):
  - `TELEGRAM_BOT_TOKEN`
  - `TELEGRAM_CHANNEL_ID` (looks like `-100...`)
- Never hardcode tokens or channel IDs in code or commits.
- Deduplication state persists through the GitHub Actions cache (Settings > Actions > Caches). If duplicates appear, check that the cache is saving and restoring.
- Message format is intentionally minimal: job title plus an Apply button. Keep it that way unless asked otherwise.
- Jobs get a priority tag when they match `PRIORITY_KEYWORDS` in `config.py`.

## Common tasks

### Add a new job source

1. Create `job-bot/scrapers/yoursource.py`.
2. Write a function that returns a list of job dicts:

   ```python
   def scrape_yoursource():
       jobs = []
       jobs.append({
           "title": "Job Title",
           "company": "Company Name",
           "location": "Remote",
           "description": "Short description",
           "url": "https://apply-link.com",
           "source": "YourSource",
       })
       return jobs
   ```

3. Register it in `main.py`:

   ```python
   from scrapers.yoursource import scrape_yoursource

   scrapers = [
       ...
       ("YourSource", scrape_yoursource),
   ]
   ```

4. Use the real application link, not a group or aggregator link.
5. Only add sources that are free to apply to and allow public access. Do not bypass paywalls or logins.
6. Run the workflow manually from the Actions tab and check the log.
7. Update the source table in `README.md`.

### Add a Telegram channel to monitor

Edit `TELEGRAM_JOB_CHANNELS` in `job-bot/scrapers/telegram_channels.py` and add the channel username.

### Change the run frequency

Edit the cron line in `.github/workflows/run.yml`:

```yaml
- cron: "*/30 * * * *"   # every 30 minutes
```

### Tune filtering

- Location and language rules live in `job-bot/filter.py`.
- Priority keywords live in `job-bot/config.py`.

## Troubleshooting

| Symptom | What to check |
|---------|---------------|
| No jobs in Telegram | Bot is channel admin with Post Messages permission; secrets are set; run manually and read the log |
| A scraper returns 0 jobs | Site layout, feed URL, or API changed. A health alert fires after 3 failures |
| 403 or 401 errors | The site blocks bots. Prefer an official API or RSS feed, or remove the source |
| 429 errors | Rate limiting. Built-in retry handles this, but reduce request frequency if it persists |
| Wrong jobs sent | Review the rules in `filter.py` |
| Duplicate jobs | Confirm the Actions cache is persisting |
| Import errors | Make sure files sit inside the `job-bot/` folder structure |

## Removing or suspending a source

When a source breaks permanently, requires payment, or its owner requests removal:

1. Remove it from the `scrapers` list in `main.py`.
2. Add an entry to `REMOVED_SOURCES.md` with the reason (for example 403 Forbidden, paid API, or owner request).
3. Update the source count and tables in `README.md`.

Site owners who ask for removal should be honoured within 48 hours.

Currently removed (see `REMOVED_SOURCES.md` for the latest): weworkremotely, jobicy, indeed_ng, grabjobs, jooble, dailyremote.

## Working rules

- Make small, targeted changes to one file at a time rather than rewriting the project.
- One failing scraper must never stop the whole run. Catch errors per scraper.
- Be polite to source sites: keep rate limiting and retries in place.
- Keep `README.md` in sync whenever sources are added, removed, or fixed.
- Keep this file focused on how the project works. Put live source status in `README.md` so this file does not go stale.

## Legal

The bot only reads publicly available listings. It does not bypass paywalls or authentication, and it does not redistribute data commercially. See `DISCLAIMER.md` and `LICENSE` (MIT).
