MAX_CHUNK_CHARS = 500
CHUNK_OVERLAP_CHARS = 70
SEPARATORS = ("\n\n", "\n", ". ", "? ", "! ", " ", "")


def _recursive_split(text: str, separators: tuple[str, ...]) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]

    if not separators:
        return [
            text[index : index + MAX_CHUNK_CHARS]
            for index in range(0, len(text), MAX_CHUNK_CHARS)
        ]

    separator = separators[0]
    if separator:
        parts = text.split(separator)
        if len(parts) == 1:
            return _recursive_split(text, separators[1:])
        fragments = [part + separator for part in parts[:-1]]
        fragments.append(parts[-1])
    else:
        fragments = list(text)

    result = []
    for fragment in fragments:
        if fragment:
            result.extend(_recursive_split(fragment, separators[1:]))
    return result


def split_text(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []

    chunks = []
    current = ""
    for piece in _recursive_split(text, SEPARATORS):
        if len(current) + len(piece) <= MAX_CHUNK_CHARS:
            current += piece
            continue

        if current:
            chunks.append(current)

        overlap_size = min(
            CHUNK_OVERLAP_CHARS,
            MAX_CHUNK_CHARS - len(piece),
        )
        current = current[-overlap_size:] + piece if overlap_size else piece

    if current:
        chunks.append(current)

    return chunks
