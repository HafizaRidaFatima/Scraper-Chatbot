"""
extractor.py
Pulls all the data out of a single page: title, heading, text, emails, phones, social links.
"""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from backend.scraper.fetcher import SKIP_EXTENSIONS, site_name
from backend.scraper.text_identify import clean_text

SOCIAL_DOMAINS = (
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "tiktok.com", "wa.me", "whatsapp.com", "github.com",
)
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"\+?\d[\d\s().-]{8,18}\d")


def extract_contacts(soup, page_url):
    """Finds emails, phone numbers and social media links on a page."""
    emails, phones, socials = set(), set(), set()

    # 1) mailto: and tel: links (the most reliable source)
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().startswith("mailto:"):
            emails.update(EMAIL_PATTERN.findall(href))
        elif href.lower().startswith("tel:"):
            phones.add(re.sub(r"\s+", " ", href[4:]).strip())
        else:
            full = urljoin(page_url, href)
            host = site_name(full)
            if any(host == d or host.endswith("." + d) for d in SOCIAL_DOMAINS):
                socials.add(full)

    # 2) emails and phone numbers written in the page text
    visible_text = soup.get_text(" ", strip=True)
    emails.update(EMAIL_PATTERN.findall(visible_text))
    for match in PHONE_PATTERN.findall(visible_text):
        digits = re.sub(r"\D", "", match)
        looks_like_phone = match.startswith(("+", "0", "(")) or re.search(r"[\s().-]", match)
        if 10 <= len(digits) <= 15 and looks_like_phone:
            phones.add(match.strip())

    # Image names such as logo@2x.png are not emails
    emails = {e for e in emails if not e.lower().endswith(SKIP_EXTENSIONS)}
    return sorted(emails), sorted(phones), sorted(socials)


def extract_page(page_url, html):
    """Returns all the data of one page as a dictionary."""
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    emails, phones, socials = extract_contacts(soup, page_url)
    footer = soup.find("footer")
    return {
        "footer": footer.get_text(" ", strip=True)[:600] if footer else "",
        "url": page_url,
        "title": soup.title.get_text(" ", strip=True) if soup.title else "",
        "heading": h1.get_text(" ", strip=True) if h1 else "",
        "text": clean_text(html),
        "emails": emails,
        "phones": phones,
        "socials": socials,
    }