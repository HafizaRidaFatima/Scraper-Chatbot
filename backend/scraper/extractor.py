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
PHONE_LABEL_PATTERN = re.compile(
    r"\b(?:phone|telephone|tel|mobile|cell|call|whatsapp|contact)\b",
    re.IGNORECASE,
)
URL_PATTERN = re.compile(r"https?://[^\s<>\"'`]+", re.IGNORECASE)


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
    text_emails, text_phones = extract_contacts_from_text(visible_text)
    emails.update(text_emails)
    phones.update(text_phones)

    return sorted(emails), sorted(phones), sorted(socials)


def extract_contacts_from_text(text):
    """Find email addresses and plausible phone numbers in plain text."""
    emails = set(EMAIL_PATTERN.findall(text))
    phones = set()
    for match in PHONE_PATTERN.finditer(text):
        phone = match.group().strip()
        digits = re.sub(r"\D", "", phone)
        if not 10 <= len(digits) <= 15:
            continue
        if phone.count("(") != phone.count(")") or phone.count("(") > 1:
            continue
        if phone.count("+") > 1 or ("+" in phone and not phone.startswith("+")):
            continue
        context = text[max(0, match.start() - 60) : match.start()]
        labels = list(PHONE_LABEL_PATTERN.finditer(context))
        has_contact_label = bool(labels) and not re.search(
            r"\d",
            context[labels[-1].end() :],
        )
        if not (
            phone.startswith("+")
            or digits.startswith("0")
            or phone.startswith("(")
            or has_contact_label
        ):
            continue
        phones.add(phone)

    emails = {email for email in emails if not email.lower().endswith(SKIP_EXTENSIONS)}
    return sorted(emails), sorted(phones)


def extract_social_links_from_text(text):
    """Find supported social-media URLs in plain text."""
    links = set()
    for match in URL_PATTERN.findall(text):
        url = match.rstrip(".,;:!?)]}")
        host = site_name(url)
        if any(host == domain or host.endswith("." + domain) for domain in SOCIAL_DOMAINS):
            links.add(url)
    return sorted(links)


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