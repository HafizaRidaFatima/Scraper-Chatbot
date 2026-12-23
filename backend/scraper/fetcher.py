"""
fetcher.py
Downloads pages and follows links within a single website.
(Fast, but it does not run JavaScript. For JavaScript-heavy sites, see chromium.py.)
"""

import time
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup

MAX_PAGES = 500         # maximum number of pages to scrape
DELAY_SECONDS = 0.2     # pause between pages (to be gentle on the website)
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
    return str(response.url), response.content


def discover_sitemap_urls(client, start_url):
    """Find same-site HTML URLs listed in robots.txt or standard XML sitemaps."""
    home = site_name(start_url)
    sitemap_queue = deque([urljoin(start_url, "/sitemap.xml")])
    sitemap_seen = set()
    page_urls = []
    page_seen = set()

    robots_url = urljoin(start_url, "/robots.txt")
    try:
        response = client.get(robots_url)
        response.raise_for_status()
    except httpx.HTTPError as error:
        print(f"  [sitemap skip] {robots_url} -> {error}", flush=True)
    else:
        for line in response.text.splitlines():
            directive, separator, value = line.partition(":")
            if separator and directive.strip().lower() == "sitemap":
                sitemap_url = urljoin(robots_url, value.strip())
                if (
                    urlparse(sitemap_url).scheme in {"http", "https"}
                    and site_name(sitemap_url) == home
                ):
                    sitemap_queue.append(sitemap_url)

    while sitemap_queue:
        sitemap_url = sitemap_queue.popleft()
        if sitemap_url in sitemap_seen:
            continue
        sitemap_seen.add(sitemap_url)

        try:
            response = client.get(sitemap_url)
            response.raise_for_status()
            root = ElementTree.fromstring(response.content)
        except (httpx.HTTPError, ElementTree.ParseError) as error:
            print(f"  [sitemap skip] {sitemap_url} -> {error}", flush=True)
            continue

        root_name = root.tag.rsplit("}", 1)[-1].lower()
        for node in root:
            location = next(
                (
                    child.text.strip()
                    for child in node
                    if child.tag.rsplit("}", 1)[-1].lower() == "loc"
                    and child.text
                    and child.text.strip()
                ),
                None,
            )
            if not location:
                continue

            location = urljoin(sitemap_url, location)
            if (
                urlparse(location).scheme not in {"http", "https"}
                or site_name(location) != home
            ):
                continue

            if root_name == "sitemapindex":
                sitemap_queue.append(location)
            elif (
                root_name == "urlset"
                and not urlparse(location).path.lower().endswith(SKIP_EXTENSIONS)
                and location not in page_seen
            ):
                page_seen.add(location)
                page_urls.append(location)

    return page_urls


def crawl_site(start_url, load_page, discover_urls=None):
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
    print(f"Page {count} crawled: {first_url}", flush=True)
    yield first_url, first_html
    add_links(first_html, first_url)
    if discover_urls is not None:
        for sitemap_url in discover_urls(first_url):
            if sitemap_url not in seen:
                seen.add(sitemap_url)
                queue.append(sitemap_url)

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
        print(f"Page {count} crawled: {page_url}", flush=True)
        yield page_url, html
        add_links(html, page_url)

    if queue:
        print(
            f"[warning] Crawl stopped at MAX_PAGES={MAX_PAGES}; "
            f"{len(queue)} discovered page(s) were not crawled.",
            flush=True,
        )


def crawl(url):
    """The normal (fast) way: fetches pages with httpx."""
    with httpx.Client(headers=HEADERS, timeout=TIMEOUT_SECONDS, follow_redirects=True) as client:
        yield from crawl_site(
            url,
            lambda target: download_page(client, target),
            lambda start_url: discover_sitemap_urls(client, start_url),
        )