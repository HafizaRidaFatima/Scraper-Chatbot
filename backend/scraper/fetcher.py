"""
fetcher.py
Downloads pages and follows links within a single website.
(Fast, but it does not run JavaScript. For JavaScript-heavy sites, see chromium.py.)
"""

import time
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

MAX_PAGES = 80          # maximum number of pages to scrape
DELAY_SECONDS = 0.5     # pause between pages (to be gentle on the website)
TIMEOUT_SECONDS = 15
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}
# These are files, not web pages, so we skip them
SKIP_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".zip", ".rar", ".mp3", ".mp4", ".avi", ".doc", ".docx", ".xls",
    ".xlsx", ".ppt", ".pptx", ".css", ".js", ".xml", ".json",
)


def site_name(url):
    """Treats example.com and www.example.com as the same website."""
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def find_links(html, base_url):
    """Returns all useful links found inside a page."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        link = urldefrag(urljoin(base_url, a["href"].strip()))[0]
        if link.startswith(("http://", "https://")) and not link.lower().endswith(SKIP_EXTENSIONS):
            links.append(link)
    return links


def download_page(client, url):
    """Downloads one page. Returns (None, None) on an error or a non-HTML response."""
    try:
        response = client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as error:
        print(f"  [skip] {url} -> {error}")
        return None, None

    if "text/html" not in response.headers.get("content-type", ""):
        return None, None
    return str(response.url), response.text


def crawl_site(start_url, load_page):
    """
    Yields the pages of a whole website one by one as (page_url, html).

    load_page(url) is a function that returns (final_url, html).
    This lets the same crawling logic work for both fetcher.py and chromium.py.
    """
    first_url, first_html = load_page(start_url)
    if first_html is None:
        return

    home = site_name(first_url)   # the real website name, after any redirect
    seen = {first_url}            # pages we have already found
    queue = deque()               # pages still waiting to be read

    def add_links(html, base):
        for link in find_links(html, base):
            if site_name(link) == home and link not in seen:
                seen.add(link)
                queue.append(link)

    count = 1
    print(f"  [{count}] {first_url}")
    yield first_url, first_html
    add_links(first_html, first_url)

    while queue and count < MAX_PAGES:
        time.sleep(DELAY_SECONDS)
        link = queue.popleft()
        page_url, html = load_page(link)
        if html is None or site_name(page_url) != home:
            continue
        if page_url != link:        # the page redirected somewhere else
            if page_url in seen:
                continue
            seen.add(page_url)

        count += 1
        print(f"  [{count}] {page_url}")
        yield page_url, html
        add_links(html, page_url)


def crawl(url):
    """The normal (fast) way: fetches pages with httpx."""
    with httpx.Client(headers=HEADERS, timeout=TIMEOUT_SECONDS, follow_redirects=True) as client:
        yield from crawl_site(url, lambda u: download_page(client, u))