"""Groups news about the same fact, and facts of one theme, by TF-IDF cosine.

Pure Python: the Lambda package has no numpy. Thresholds were tuned on the
28/11/2026 pool (446 news items): facts at 0.2 never merged two different
stories the LLM had told apart; themes at 0.1 split the 65-item Trabuco theme
into government and market, without the one-word links 0.08 let through.
"""

import html
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

from journal.domain import Article

TITLE_WEIGHT = 0.5  # the rest is the text's
FACT_THRESHOLD = 0.2  # average similarity to every member of a fact group
THEME_THRESHOLD = 0.1  # average similarity between the items of two stories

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


def similarity(articles: Sequence[Article]) -> list[list[float]]:
    """Pairwise cosine of TF-IDF vectors, the title's and the text's averaged."""
    titles = _tfidf([words(a.title) for a in articles])
    texts = _tfidf([words(a.body or a.summary) for a in articles])
    n = len(articles)
    sim = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            s = TITLE_WEIGHT * _cos(titles[i], titles[j]) + (1 - TITLE_WEIGHT) * _cos(
                texts[i], texts[j]
            )
            sim[i][j] = sim[j][i] = s
    return sim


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
    units: list[list[int]], sim: list[list[float]], threshold: float
) -> list[list[int]]:
    """Each unit, in order, joins the cluster with the best average similarity
    between their items when it reaches `threshold`; else it starts one."""
    clusters: list[list[int]] = []
    for unit in units:
        best, score = None, threshold
        for c in clusters:
            avg = sum(sim[i][j] for i in unit for j in c) / (len(unit) * len(c))
            if avg >= score:
                best, score = c, avg
        if best is None:
            clusters.append(list(unit))
        else:
            best.extend(unit)
    return clusters


def _tfidf(docs: list[list[str]]) -> list[dict[str, float]]:
    """Unit vectors with log-scaled term frequency and smoothed IDF."""
    df = Counter(w for d in docs for w in set(d))
    n = len(docs)
    vectors = []
    for d in docs:
        v = {
            w: (1 + math.log(c)) * math.log((1 + n) / (1 + df[w]))
            for w, c in Counter(d).items()
        }
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vectors.append({w: x / norm for w, x in v.items()})
    return vectors


def _cos(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())
