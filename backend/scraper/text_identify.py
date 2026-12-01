"""
text_identify.py
Finds the real readable text of a page, without menus, ads, footers or sidebars.
"""

import re

import trafilatura
from bs4 import BeautifulSoup

MIN_GOOD_TEXT = 200   # if less text than this is found, a fallback method is tried
_NOISE_TAGS = ["script", "style", "nav", "footer", "header", "aside", "svg", "template"]


def clean_text(html):
    """Returns clean text from HTML. Paragraphs are kept separate."""
    # Method 1: trafilatura (good at recognizing the main article content)
    text = trafilatura.extract(html, favor_recall=True) or ""

    # Method 2: if too little text was found, remove the noise and take everything else
    if len(text) < MIN_GOOD_TEXT:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(_NOISE_TAGS):
            tag.decompose()
        text = soup.get_text("\n", strip=True)

    # Remove extra spaces, but keep paragraph breaks (blank lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()