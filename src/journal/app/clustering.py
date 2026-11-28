"""Groups news about the same fact, and facts of one theme, by TF-IDF cosine.

numpy does the vectors and the cosine. On ~450 items with full text that is
far faster than plain Python and uses less memory, and the similarity of the
day's news is computed once and reused for the themes (same items, same
weights). Thresholds were tuned on the 28/11/2026 pool (446 news items): facts
at 0.2 never merged two different stories the LLM had told apart; themes at 0.1
split the 65-item Trabuco theme into government and market, without the
one-word links 0.08 let through.
"""

import html
import re
import threading
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence

import numpy as np

from journal.domain import Article

TITLE_WEIGHT = 0.5  # the rest is the text's
FACT_THRESHOLD = 0.2  # average similarity to every member of a fact group
THEME_THRESHOLD = 0.1  # average similarity between the items of two stories
VOCAB_BLOCK = 512  # shared words per matrix product: bounds the memory

STOP_WORDS = set(
    "para pelo pela pelos pelas sobre apos entre como mais veja nesta neste nessa "
    "nesse essa esse isso quando onde depois ainda tambem seus suas pode sera esta "
    "estao foram quem qual contra diz dizem afirma".split()
)
TAG = re.compile(r"<[^>]+>")


def words(text: str) -> list[str]:
    """Lowercase words of four letters or more, without accents, tags or stop words."""
    plain = unicodedata.normalize("NFKD", html.unescape(TAG.sub(" ", text)))
    plain = "".join(c for c in plain if not unicodedata.combining(c)).casefold()
    return [w for w in re.findall(r"\w+", plain) if len(w) > 3 and w not in STOP_WORDS]


def similarity(articles: Sequence[Article]) -> np.ndarray:
    """Pairwise cosine of TF-IDF vectors, the title's and the text's averaged,
    0 on the diagonal. Asked again for the same set of items (the themes read the
    news the grouper read), the last matrix is reordered instead of rebuilt."""
    key = frozenset((a.id, a.title, a.body or a.summary) for a in articles)
    with _last_lock:
        cached = _last.get(key)
    if cached is not None and len(key) == len(articles):
        index, sim = cached
        order = [index[a.id] for a in articles]
        return sim[np.ix_(order, order)]
    titles = _cosines([words(a.title) for a in articles])
    texts = _cosines(words(a.body or a.summary) for a in articles)
    sim = TITLE_WEIGHT * titles + (1 - TITLE_WEIGHT) * texts
    np.fill_diagonal(sim, 0.0)
    with _last_lock:
        _last.clear()  # one day's news at a time
        _last[key] = ({a.id: i for i, a in enumerate(articles)}, sim)
    return sim


_last: dict[frozenset[str], tuple[dict[str, int], np.ndarray]] = {}
_last_lock = threading.Lock()


class TfidfGrouper:
    """Same fact: oldest first, an item joins the group it is most similar to on
    average, over all members, so one bridging item cannot chain two facts."""

    def group(self, articles: Sequence[Article]) -> list[list[Article]]:
        order = sorted(range(len(articles)), key=lambda i: articles[i].published_at)
        groups = _single_pass(
            [[i] for i in order], similarity(articles), FACT_THRESHOLD
        )
        return [[articles[i] for i in g] for g in groups if len(g) > 1]


def themes(groups: Sequence[Sequence[Article]]) -> list[int]:
    """The theme number of each group: largest first, a group joins the theme whose
    items are most similar to its own on average."""
    items = [a for g in groups for a in g]
    sim = similarity(items)
    starts = [0]
    for g in groups:
        starts.append(starts[-1] + len(g))
    units = [list(range(starts[k], starts[k + 1])) for k in range(len(groups))]
    order = sorted(range(len(groups)), key=lambda k: -len(groups[k]))
    clusters = _single_pass([units[k] for k in order], sim, THEME_THRESHOLD)
    theme_of_item = {i: t for t, c in enumerate(clusters) for i in c}
    return [theme_of_item[u[0]] for u in units]


def _single_pass(
    units: list[list[int]], sim: np.ndarray, threshold: float
) -> list[list[int]]:
    """Each unit, in order, joins the cluster with the best average similarity
    between their items when it reaches `threshold` (the latest on a tie); else
    it starts one.

    `totals[i, k]` is the summed similarity of item i to cluster k's items, so a
    unit costs one vector operation instead of a loop over every cluster."""
    clusters: list[list[int]] = []
    totals = np.zeros((len(sim), len(units)))
    sizes = np.zeros(len(units))
    for unit in units:
        k = len(clusters)
        best = None
        if k:
            avg = totals[unit, :k].sum(axis=0) / (len(unit) * sizes[:k])
            top = k - 1 - int(np.argmax(avg[::-1]))
            if avg[top] >= threshold:
                best = top
        if best is None:
            best = k
            clusters.append([])
        clusters[best].extend(unit)
        totals[:, best] += sim[:, unit].sum(axis=1)
        sizes[best] += len(unit)
    return clusters


def _cosines(docs: Iterable[list[str]]) -> np.ndarray:
    """Cosine matrix of unit vectors with log-scaled term frequency and smoothed
    IDF. Each document is kept only as word numbers and counts. A word of a single
    document cannot match another one: it only counts in the norm, so only shared
    words enter the product, VOCAB_BLOCK of them at a time, which bounds memory."""
    vocab: dict[str, int] = {}
    terms, counts = [], []
    for d in docs:
        c = Counter(d)
        terms.append(
            np.fromiter((vocab.setdefault(w, len(vocab)) for w in c), np.int32, len(c))
        )
        counts.append(np.fromiter(c.values(), float, len(c)))
    n = len(terms)
    df = np.bincount(np.concatenate(terms), minlength=len(vocab)) if vocab else []
    idf = np.log((1 + n) / (1 + np.asarray(df, float)))
    column = np.cumsum(np.asarray(df) > 1) - 1  # shared words, numbered from 0
    width = int(column[-1]) + 1 if vocab else 0
    rows, cols, vals = [], [], []
    for i, (t, c) in enumerate(zip(terms, counts, strict=True)):
        weights = (1 + np.log(c)) * idf[t]
        weights /= np.linalg.norm(weights) or 1.0
        keep = df[t] > 1 if len(t) else np.zeros(0, bool)
        rows.append(np.full(int(keep.sum()), i, np.int32))
        cols.append(column[t[keep]])
        vals.append(weights[keep])
    sim = np.zeros((n, n))
    if not width:
        return sim
    rows_a, cols_a, vals_a = map(np.concatenate, (rows, cols, vals))
    for start in range(0, width, VOCAB_BLOCK):
        inside = (cols_a >= start) & (cols_a < start + VOCAB_BLOCK)
        block = np.zeros((n, min(VOCAB_BLOCK, width - start)))
        block[rows_a[inside], cols_a[inside] - start] = vals_a[inside]
        sim += block @ block.T
    return sim
