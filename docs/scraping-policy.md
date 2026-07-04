# Scraping & auto-apply policy

This document explains the legal and operational risk of the two most powerful features in the app, and how the code enforces the policy.

## TL;DR

- The **Playwright scraper** and the **auto-apply** features are **off by default** (`SCRAPER_PLAYWRIGHT_ENABLED=false`, `AUTO_APPLY_ENABLED=false`).
- The **public ATS APIs** (Greenhouse, Lever, Ashby) and **RSS feeds** are always on — they read publicly accessible endpoints that the platforms explicitly provide.
- Manual URL/paste ingestion reads pages the user explicitly provides. It does not crawl on its own.

## Playwright scraper

`infrastructure/scrapers/playwright.py` runs a real headless Chromium against job board URLs you configure. Two categories of risk:

1. **Terms-of-Service.** LinkedIn, Indeed, Glassdoor, and most large boards explicitly prohibit automated scraping. The bot may be blocked, your IP may be throttled, and your account may be banned. In some jurisdictions, scraping that bypasses access controls can have legal consequences.
2. **robots.txt.** This scraper honors `robots.txt` by default (`SCRAPER_RESPECT_ROBOTS_TXT=true`). If you turn that off, you are explicitly asking the bot to ignore the site's stated policy.

The scraper is **isolated to one file** so it can be deleted cleanly if you change your mind. It is not used by any other module.

### Recommended use

- Only point it at small/medium company career pages where scraping is implicitly tolerated (e.g. a custom page with no published API).
- Keep `SCRAPER_MIN_INTERVAL_SECONDS` ≥ 5 to avoid hammering the host.
- Set a descriptive `SCRAPER_USER_AGENT` with a contact email — operators who can reach you will usually throttle rather than ban.

## Auto-apply

`infrastructure/applicators/` contains per-platform policy modules. The base contract:

```python
class Applicator(Protocol):
    name: str
    policy_allowed: bool   # False ⇒ refuse to submit, build a "Ready" package instead

    async def submit(self, application: Application, package: ApplicationPackage) -> SubmissionResult: ...
```

- `LinkedInApplicator.policy_allowed = False` permanently. LinkedIn explicitly forbids automated submissions.
- Greenhouse and Lever support submission **only** when the platform offers an API token (no browser automation). Cookies are not stored in the database; they live in `secrets/` on disk.
- You must set `AUTO_APPLY_CONFIRM_PHRASE=I_AUTHORIZE_AUTO_APPLY` in addition to `AUTO_APPLY_ENABLED=true` to actually flip the gate. The phrase is checked at startup.

## If you change your mind

To **fully remove** the high-risk surfaces:

1. Set `SCRAPER_PLAYWRIGHT_ENABLED=false` and `AUTO_APPLY_ENABLED=false`.
2. Delete `backend/app/infrastructure/scrapers/playwright.py`.
3. Delete `backend/app/infrastructure/applicators/{greenhouse,lever,ashby,manual}_submit.py` (keep the `base.py` policy module).
4. Remove the corresponding entries from the UI (`frontend/app/(routes)/settings/page.tsx`).
5. Remove the `auto_apply` and `discover_jobs` (for playwright sources) Celery tasks.

The rest of the system continues to work — manual URL/paste, RSS, ATS public APIs, and prepare-only applications.
