"""Extract visible page text, structured HTML content, and contact details."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment

from backend.scraper.fetcher import SKIP_EXTENSIONS, site_name
from backend.scraper.text_identify import clean_text

SOCIAL_DOMAINS = (
    "facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com",
    "youtube.com", "tiktok.com", "wa.me", "whatsapp.com", "github.com",
)
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"\+?\d[\d ().-]{8,18}\d")
PHONE_LABEL_PATTERN = re.compile(
    r"\b(?:phone|telephone|tel|mobile|cell|call|whatsapp|contact)\b",
    re.IGNORECASE,
)
URL_PATTERN = re.compile(r"https?://[^\s<>\"'`]+", re.IGNORECASE)
NON_VISIBLE_TAGS = {"head", "script", "style", "template"}
# Text inside these tags is menus/footers/etc., so it is not added back
SKIP_CONTAINERS = ["nav", "header", "footer", "aside", "noscript", "svg"]
MAX_GROUP_STRINGS = 6   # a "card" is a small block with at most this many text pieces
MAX_GROUP_CHARS = 300   # a block longer than this is not a card


def _is_visible(element) -> bool:
    while element is not None:
        name = getattr(element, "name", None)
        attributes = getattr(element, "attrs", None) or {}
        style = re.sub(r"\s+", "", str(attributes.get("style", "")).lower())
        if (
            name in NON_VISIBLE_TAGS
            or "hidden" in attributes
            or str(attributes.get("aria-hidden", "")).lower() == "true"
            or "display:none" in style
            or "visibility:hidden" in style
        ):
            return False
        element = getattr(element, "parent", None)
    return True


def _visible_text(soup):
    """Page text without script/style/template/head content."""
    clone = BeautifulSoup(str(soup), "html.parser")
    for tag in clone(["script", "style", "template", "noscript", "head"]):
        tag.decompose()
    return clone.get_text("\n", strip=True)


def _group_container(node):
    """Biggest small block around a text node (e.g. one team card), or None."""
    best = None
    current = node.parent
    while current is not None and current.name not in ("body", "html", "[document]"):
        strings = list(current.stripped_strings)
        if len(strings) > MAX_GROUP_STRINGS or len(" ".join(strings)) > MAX_GROUP_CHARS:
            break
        best = current
        current = current.parent
    return best


def _extract_additional_visible_content(soup, main_text):
    normalized_main = " ".join(main_text.split()).casefold()
    seen = set()
    additions = []

    def add(content, label=None, force=False):
        content = " ".join(str(content).split())
        key = content.casefold()
        if (
            not content
            or (not force and key in normalized_main)
            or (not force and key in seen)
        ):
            return
        seen.add(key)
        additions.append(f"{label}: {content}" if label else content)

    # Short text pieces (team names and titles, labels, etc.) that the main
    # text extractor drops. Text of one small block (a card) is kept on ONE line,
    # so a name always stays together with its own title.
    done_groups = set()
    for node in soup.find_all(string=True):
        if isinstance(node, Comment):
            continue
        parent = node.parent
        if parent is None or not _is_visible(parent):
            continue
        if parent.name in SKIP_CONTAINERS or parent.find_parent(SKIP_CONTAINERS):
            continue

        group = _group_container(node)
        if group is None:
            pieces = [" ".join(str(node).split())]      # no small card: just this text
        else:
            if id(group) in done_groups:
                continue
            done_groups.add(id(group))
            pieces = [" ".join(s.split()) for s in group.stripped_strings]
        pieces = [p for p in pieces if p]
        if not pieces:
            continue
        # skip blocks whose text is already fully inside the main text
        if all(p.casefold() in normalized_main for p in pieces):
            continue
        add(" | ".join(pieces))

    for caption_number, caption in enumerate(
        soup.find_all(["figcaption", "caption"]),
        start=1,
    ):
        if _is_visible(caption):
            add(
                caption.get_text(" ", strip=True),
                f"Caption {caption_number}",
                force=True,
            )

    for image_number, image in enumerate(soup.find_all("img"), start=1):
        if not _is_visible(image):
            continue
        for attribute in ("alt", "title"):
            value = image.get(attribute)
            if value:
                add(value, f"Image {image_number} {attribute}", force=True)

    for table_number, table in enumerate(soup.find_all("table"), start=1):
        if not _is_visible(table):
            continue
        for row_number, row in enumerate(table.find_all("tr"), start=1):
            cells = [
                cell.get_text(" ", strip=True)
                for cell in row.find_all(["th", "td"], recursive=False)
                if _is_visible(cell)
            ]
            row_text = " | ".join(cell for cell in cells if cell)
            if row_text:
                add(row_text, f"Table {table_number} row {row_number}")

    for form_number, form in enumerate(soup.find_all("form"), start=1):
        if not _is_visible(form):
            continue
        for field in form.find_all(["input", "textarea", "select", "button"]):
            if not _is_visible(field):
                continue

            field_type = str(
                field.get("type", field.name if field.name != "input" else "text")
            ).lower()
            if field.name == "input" and field_type in {
                "hidden",
                "password",
                "file",
            }:
                continue

            if field.name == "button" or field_type in {
                "submit",
                "reset",
                "button",
                "image",
            }:
                button_text = (
                    field.get_text(" ", strip=True)
                    or field.get("value")
                    or field.get("aria-label")
                )
                if button_text:
                    add(button_text, f"Form {form_number} button")
                continue

            label = ""
            wrapped_label = field.find_parent("label")
            if wrapped_label:
                label = wrapped_label.get_text(" ", strip=True)
            if not label and field.get("id"):
                explicit_label = soup.find(
                    "label",
                    attrs={"for": field.get("id")},
                )
                if explicit_label and _is_visible(explicit_label):
                    label = explicit_label.get_text(" ", strip=True)
            label = label or field.get("aria-label") or field.get("name") or "Field"

            details = [f"{label} (type={field_type})"]
            placeholder = field.get("placeholder")
            if placeholder:
                details.append(f"placeholder={placeholder}")

            if field.name == "select":
                options = []
                for option in field.find_all("option"):
                    option_text = option.get_text(" ", strip=True)
                    option_value = option.get("value")
                    if option_text:
                        options.append(
                            f"{option_text} [{option_value}]"
                            if option_value and option_value != option_text
                            else option_text
                        )
                if options:
                    details.append("options=" + " | ".join(options))
            else:
                value = (
                    field.get_text(" ", strip=True)
                    if field.name == "textarea"
                    else field.get("value")
                )
                if value:
                    details.append(f"value={value}")

            add(" | ".join(details), f"Form {form_number} field")

    return "\n".join(additions)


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

    # 2) emails and phone numbers written in the visible page text
    visible_text = _visible_text(soup)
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
    text = clean_text(html)
    main_text = text   # the real article text, before anything is added
    additional_content = _extract_additional_visible_content(soup, text)
    if additional_content:
        text = f"{text}\n\nAdditional visible content:\n{additional_content}".strip()
    return {
        "footer": footer.get_text(" ", strip=True)[:600] if footer else "",
        "url": page_url,
        "title": soup.title.get_text(" ", strip=True) if soup.title else "",
        "heading": h1.get_text(" ", strip=True) if h1 else "",
        "main_text": main_text,
        "text": text,
        "emails": emails,
        "phones": phones,
        "socials": socials,
    }