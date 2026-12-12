"""Look up a name in the prose already read, without model calls or generated summaries."""

from collections import deque
import re


def visible_passages(paragraphs, through):
    """Expose only IDs and visible prose. Offsets count Unicode code points in corpus text."""
    pid, separator, end = through.partition(":")
    if separator and not re.fullmatch("[0-9]+", end):
        raise ValueError("Expected a nonnegative character count after the colon.")
    for row in paragraphs:
        if not row.get("eligible", True):
            continue
        text = row["text"]
        if row["id"] == pid:
            stop = int(end) if separator else len(text)
            if stop > len(text):
                raise ValueError("The reading position exceeds this paragraph.")
            yield pid, text[:stop]
            return
        yield row["id"], text
    raise ValueError("The reading position must identify a narrative paragraph.")


def recall(paragraphs, name, through, limit=5):
    """Return the first mention and the most recent ones in source order."""
    name = name.strip()
    if not name or not 1 <= limit <= 20:
        raise ValueError("Provide a name and a limit between 1 and 20.")
    match = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)", re.IGNORECASE)
    first = None
    recent = deque(maxlen=limit)
    for pid, text in visible_passages(paragraphs, through):
        if match.search(text):
            if first is None:
                first = (pid, text)
            recent.append((pid, text))
    if limit > 1 and first and first != recent[0]:
        recent[0] = first
    return list(recent)
