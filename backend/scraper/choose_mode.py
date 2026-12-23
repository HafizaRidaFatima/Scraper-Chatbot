"""
choose_mode.py
This is the main file of the scraper.
  Part 1: the whole website is scraped once and the data is saved.
  Part 2: the user picks from a menu what they want (no re-scraping needed).

"""

import json
import os

from backend.scraper.extractor import extract_page
from backend.scraper.fetcher import site_name

# Set this to True for JavaScript-heavy websites (React, Next.js).
# You must first complete the install steps listed in chromium.py.
USE_BROWSER = False

DATA_FOLDER = "scraped_data"   # saved data of the whole website
RESULTS_FOLDER = "results"     # results the user pulled from the menu


# =====================================================================
#  PART 1: SCRAPE THE WHOLE WEBSITE ONCE
# =====================================================================
def get_crawler():
    if USE_BROWSER:
        from backend.scraper.chromium import crawl
    else:
        from backend.scraper.fetcher import crawl
    return crawl


def scrape_whole_site(url):
    crawl = get_crawler()
    return [extract_page(page_url, html) for page_url, html in crawl(url)]


MIN_CHARS = 100   # pages with less text than this are marked "text_too_short"


def scrape(url, mode):
    """
    Entry point for the backend API.
    mode "specific" = only this page, mode "whole" = the whole website.
    Returns a list of {"url", "title", "text", "extraction_status"} dictionaries.
    """
    if mode not in ("specific", "whole"):
        raise ValueError("mode must be either 'specific' or 'whole'")

    crawler = get_crawler()(url)
    results = []
    try:
        raw_pages = (next(crawler, None),) if mode == "specific" else crawler
        for raw in raw_pages:
            if raw is None:
                continue
            page = extract_page(*raw)
            if not page["main_text"]:
                status = "main_content_not_found"
            elif len(page["main_text"]) < MIN_CHARS:
                status = "text_too_short"
            else:
                status = "extracted"
            # Emails, phones and addresses usually sit in the header/footer, which the
            # text cleaner removes. Add them back so the chatbot can find them.
            extras = []
            if page["emails"]:
                extras.append("Emails: " + ", ".join(page["emails"]))
            if page["phones"]:
                extras.append("Phone numbers: " + ", ".join(page["phones"]))
            if page["socials"]:
                extras.append("Social media links: " + ", ".join(page["socials"]))
            if page["footer"]:
                extras.append("Footer (address, policies): " + page["footer"])
            text = page["text"]
            if extras:
                text += "\n\nContact and footer details:\n" + "\n".join(extras)

            results.append(
                {
                    "url": page["url"],
                    "title": page["title"],
                    "text": text,
                    "extraction_status": status,
                }
            )
    finally:
        crawler.close()

    return results


def data_path(url):
    os.makedirs(DATA_FOLDER, exist_ok=True)
    name = site_name(url).replace(":", "_")
    return os.path.join(DATA_FOLDER, f"site_data_{name}.json")


# =====================================================================
#  PART 2: THE USER PULLS WHAT THEY WANT
# =====================================================================
def write_result(name, content):
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    path = os.path.join(RESULTS_FOLDER, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def show_contacts(pages):
    found = {"emails": {}, "phones": {}, "socials": {}}   # value -> pages it was found on
    for page in pages:
        for key in found:
            for value in page[key]:
                found[key].setdefault(value, []).append(page["url"])

    lines = []
    for label, key in (("EMAILS", "emails"), ("PHONE NUMBERS", "phones"), ("SOCIAL LINKS", "socials")):
        lines.append(f"{label} ({len(found[key])})")
        lines.append("-" * 50)
        for value, urls in found[key].items():
            lines.append(f"{value}   (found on: {urls[0]})")
        lines.append("")
    report = "\n".join(lines)

    print("\n" + report)
    print("Saved to:", write_result("contacts.txt", report))


def show_page_names(pages):
    lines = []
    for page in pages:
        lines.append(page["title"] or "(no title)")
        lines.append(f"    heading: {page['heading']}")
        lines.append(f"    {page['url']}")
        lines.append("")
    report = "\n".join(lines)

    print("\n" + report)
    print("Saved to:", write_result("page_names.txt", report))


def save_full_text(pages):
    parts = []
    for page in pages:
        parts.append("=" * 70)
        parts.append(f"URL:   {page['url']}\nTITLE: {page['title']}")
        parts.append("=" * 70)
        parts.append(page["text"] + "\n")
    path = write_result("full_text.txt", "\n".join(parts))

    total_words = sum(len(p["text"].split()) for p in pages)
    print(f"\n{len(pages)} pages, about {total_words} words.")
    print("Saved to:", path)


def search_keyword(pages):
    keyword = input("What do you want to find? (e.g. price, address, refund): ").strip()
    if not keyword:
        return

    lines = []
    for page in pages:
        text = page["text"]
        index = text.lower().find(keyword.lower())
        if index == -1:
            continue
        count = text.lower().count(keyword.lower())
        start, end = max(0, index - 80), min(len(text), index + len(keyword) + 80)
        snippet = text[start:end].replace("\n", " ")
        lines.append(f"{page['url']}  ({count} times)\n    ...{snippet}...\n")

    if not lines:
        print(f"\n'{keyword}' was not found on any page.")
        return
    report = "\n".join(lines)
    print(f"\n'{keyword}' was found on {len(lines)} page(s):\n")
    print(report)
    print("Saved to:", write_result("search_results.txt", report))


def menu(pages):
    while True:
        print("\n" + "-" * 50)
        print("What would you like to extract?")
        print("  1 = Contact info (emails, phone numbers, social links)")
        print("  2 = Page names (title and heading)")
        print("  3 = Full text of the whole website")
        print("  4 = Search for a specific word (keyword)")
        print("  0 = Quit")
        choice = input("Your choice: ").strip()

        if choice == "1":
            show_contacts(pages)
        elif choice == "2":
            show_page_names(pages)
        elif choice == "3":
            save_full_text(pages)
        elif choice == "4":
            search_keyword(pages)
        elif choice == "0":
            print("Goodbye!")
            return
        else:
            print("Invalid choice, please try again.")


# =====================================================================
#  MAIN
# =====================================================================
def main():
    url = input("Enter the website URL (e.g. https://example.com): ").strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    path = data_path(url)
    pages = None

    # If this website's data was saved before, there is no need to scrape it again
    if os.path.exists(path):
        answer = input("Saved data for this website exists. Use it? (y/n): ").strip().lower()
        if answer == "y":
            with open(path, encoding="utf-8") as f:
                pages = json.load(f)
            print(f"Loaded {len(pages)} pages.")

    if pages is None:
        print("\nScraping the whole website (this may take a while)...")
        pages = scrape_whole_site(url)
        if not pages:
            print("\nNothing was found. Check the URL, or the website may be built with JavaScript.")
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(pages, f, ensure_ascii=False, indent=2)
        print(f"\nScraped {len(pages)} pages and saved them to '{path}'.")

    menu(pages)


if __name__ == "__main__":
    main()