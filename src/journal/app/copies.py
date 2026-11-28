"""Paragraphs one outlet republished from another, within one story.

Outlets republish agency or competitor text (O Sul from g1, several outlets from
one agency). On the 28/11/2026 pool, 4% of the text of fact groups was such
paragraphs, and 9 items were mostly copies, inflating their story's sources.
Character 5-grams with a strict Jaccard threshold catch copies with small edits.
"""

import html
import re
from dataclasses import replace

from journal.app.clustering import TAG
from journal.domain import Article

SHINGLE = 5  # characters
COPY_THRESHOLD = 0.8  # Jaccard of two paragraphs' shingles
MIN_PARAGRAPH = 40  # characters; shorter ones (datelines, credits) always stay
COPIED_SHARE = 0.6  # of an item's paragraph text: it is a copy, not a source
PARAGRAPH_END = re.compile(r"(?i)(?<=</p>)")


def without_copies(items: tuple[Article, ...]) -> tuple[list[Article], set[str]]:
    """The items, in their order, with every paragraph that repeats one of an
    earlier item from another source taken out of their text; and the ids of the
    items whose text was mostly taken out."""
    if len({a.source for a in items}) < 2:
        return list(items), set()  # nothing to copy from: most stories are one item
    trimmed: dict[str, Article] = {}
    copies: set[str] = set()
    seen: list[tuple[set[str], str]] = []  # shingles and source, earlier items
    for a in sorted(items, key=lambda a: a.published_at):
        chunks = PARAGRAPH_END.split(a.body) if a.body else [a.summary]
        kept, dropped, total, own = [], 0, 0, []
        for chunk in chunks:
            text = " ".join(html.unescape(TAG.sub(" ", chunk)).split())
            total += len(text)
            grams = _shingles(text)
            if len(text) >= MIN_PARAGRAPH and any(
                src != a.source and _copied(grams, other) for other, src in seen
            ):
                dropped += len(text)
            else:
                kept.append(chunk)
            own.append((grams, a.source))
        seen += own
        if total and dropped >= COPIED_SHARE * total:
            copies.add(a.id)
        if dropped:  # an empty body would make the writer read the summary
            body = "".join(kept) if a.body else None
            trimmed[a.id] = replace(a, body=body, summary=a.summary if kept else "")
    return [trimmed.get(a.id, a) for a in items], copies


def _shingles(text: str) -> set[str]:
    s = text.casefold()
    return {s[i : i + SHINGLE] for i in range(len(s) - SHINGLE + 1)}


def _copied(a: set[str], b: set[str]) -> bool:
    """Jaccard of the two shingle sets at COPY_THRESHOLD or above."""
    if not a or not b:
        return False
    small, large = sorted((len(a), len(b)))
    if small < COPY_THRESHOLD * large:  # the Jaccard cannot reach the threshold
        return False
    common = len(a & b)
    return common >= COPY_THRESHOLD * (len(a) + len(b) - common)
