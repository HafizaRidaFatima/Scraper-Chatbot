"""
chromium.py
For websites that build their content with JavaScript (React, Next.js, etc.).
Opens a real Chromium browser, so it is slower than fetcher.py.

"""

import httpx

from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from backend.scraper.fetcher import (
    HEADERS,
    TIMEOUT_SECONDS,
    crawl_site,
    discover_sitemap_urls,
)

PAGE_TIMEOUT_MS = 15_000
NETWORK_IDLE_TIMEOUT_MS = 6_000


def _block_heavy_files(route):
    """Images, video and fonts are not needed for scraping; blocking them speeds things up."""
    if route.request.resource_type in {"image", "media", "font"}:
        route.abort()
    else:
        route.continue_()


def crawl(url):
    """Fetches pages with a browser. Yields (page_url, html), just like fetcher.crawl."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.route("**/*", _block_heavy_files)

            def load_page(target):
                try:
                    page.goto(target, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                except PlaywrightError as error:  # timeouts are included here too
                    print(f"  [skip] {target} -> {error}")
                    return None, None

                try:
                    # Give JavaScript a moment to build the page content
                    page.wait_for_load_state("networkidle", timeout=NETWORK_IDLE_TIMEOUT_MS)
                except PlaywrightTimeoutError:
                    pass
                return page.url, page.content()

            with httpx.Client(
                headers=HEADERS,
                timeout=TIMEOUT_SECONDS,
                follow_redirects=True,
            ) as sitemap_client:
                yield from crawl_site(
                    url,
                    load_page,
                    lambda start_url: discover_sitemap_urls(
                        sitemap_client,
                        start_url,
                    ),
                )
        finally:
            browser.close()