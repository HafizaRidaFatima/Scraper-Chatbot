import re

MAX_CHUNK_CHARS = 800
CHUNK_OVERLAP_CHARS = 120


def split_text(text: str) -> list[str]:
    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", text)
        if paragraph.strip()
    ]
    chunks: list[str] = []
    current = ""
    current_has_new_text = False

    for paragraph in paragraphs:
        separator = "\n\n" if current else ""
        addition = separator + paragraph
        if len(current) + len(addition) <= MAX_CHUNK_CHARS:
            current += addition
            current_has_new_text = True
            continue

        if current_has_new_text:
            chunks.append(current)
            current = chunks[-1][-CHUNK_OVERLAP_CHARS:]
            current_has_new_text = False

        separator = "\n\n" if current else ""
        pending = separator + paragraph
        while pending:
            available = MAX_CHUNK_CHARS - len(current)
            if len(pending) <= available:
                current += pending
                current_has_new_text = True
                break

            current += pending[:available]
            pending = pending[available:]
            chunks.append(current)
            current = chunks[-1][-CHUNK_OVERLAP_CHARS:]
            current_has_new_text = False

    if current_has_new_text:
        chunks.append(current)

    return chunks