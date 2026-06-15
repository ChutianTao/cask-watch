"""Shared scraping utilities: Playwright browser lifecycle and human-like delays.

Philosophy: simulate a real user — no stealth patches, no Cloudflare bypass.
If a site blocks us, we skip it gracefully.
"""

import asyncio
import random
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import AsyncIterator

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

_playwright: Playwright | None = None
_browser: Browser | None = None

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]

BLOCKED_KEYWORDS = ["cloudflare", "captcha", "challenge", "are you a robot", "blocked", "access denied"]


async def _get_browser() -> Browser:
    global _playwright, _browser
    if _browser is None or not _browser.is_connected():
        _playwright = await async_playwright().__aenter__()
        _browser = await _playwright.chromium.launch(
            headless=True,
            args=["--disable-dev-shm-usage", "--no-sandbox"],
        )
    return _browser


async def close_browser() -> None:
    """Safely close the browser and stop Playwright.

    Must be called before the event loop closes to avoid subprocess
    transport cleanup errors on Python 3.12+.
    """
    global _playwright, _browser
    if _browser is not None:
        with suppress(Exception):
            await _browser.close()
        _browser = None
    if _playwright is not None:
        with suppress(Exception):
            await _playwright.stop()
        _playwright = None


@asynccontextmanager
async def human_page(
    proxy_url: str | None = None,
) -> AsyncIterator[Page]:
    """Create a Playwright page that looks like a normal human browser.

    No stealth patches — just a realistic browser profile with random UA.
    """
    browser = await _get_browser()
    context = await browser.new_context(
        user_agent=random.choice(USER_AGENTS),
        viewport={"width": 1920, "height": 1080},
        locale="en-US",
        timezone_id="America/Toronto",
        proxy={"server": proxy_url} if proxy_url else None,
        extra_http_headers={
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    page = await context.new_page()
    try:
        yield page
    finally:
        with suppress(Exception):
            await context.close()


async def human_delay() -> None:
    """Random delay between 3-8 seconds to mimic human browsing pace."""
    await asyncio.sleep(random.uniform(3.0, 8.0))


async def is_blocked(page: Page) -> bool:
    """Check whether the page is a block/captcha/challenge page."""
    try:
        title = (await page.title()).lower()
        content = (await page.content()).lower()[:2000]
    except Exception:
        return True  # can't read page → assume blocked

    for keyword in BLOCKED_KEYWORDS:
        if keyword in title or keyword in content:
            return True
    return False
