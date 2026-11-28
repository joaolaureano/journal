"""Profiles the story step (TF-IDF grouping, themes, copies) without the network.

Reads every entry of a pool folder (a copy of the site's `pool/`, e.g. from
`aws s3 sync s3://<bucket>/pool/ /tmp/pool/`), or, without one, makes N fake news
items with full text. Prints time and peak memory of each stage; for a line by
line view of CPU and memory, run it under Scalene or py-spy:

    uv run python scripts/profile_stories.py /tmp/pool
    uvx scalene --cli --cpu --memory scripts/profile_stories.py --- /tmp/pool
    uvx py-spy record -o /tmp/stories.svg -- python scripts/profile_stories.py
"""

import json
import random
import sys
import time
import tracemalloc
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from journal.app import build
from journal.app.clustering import TfidfGrouper, _last, themes
from journal.domain import Article

FAKE_ITEMS = 450


def pooled(folder: Path) -> list[Article]:
    """News items of every pool entry, deduplicated by key."""
    seen: dict[str, Article] = {}
    for path in sorted(folder.glob("*.json")):
        data = json.loads(path.read_bytes())
        for item in data["articles"]:
            values = {k: v for k, v in item.items() if k in Article.__match_args__}
            values["published_at"] = datetime.fromisoformat(values["published_at"])
            a = Article(**values)
            if a.kind == "noticia":
                seen.setdefault(a.key, a)
    return list(seen.values())


def fake(n: int) -> list[Article]:
    rng = random.Random(1)
    letters = "abcdefghijlmnoprstuv"
    vocab = [
        "".join(rng.choice(letters) for _ in range(rng.randint(4, 10)))
        for _ in range(8000)
    ]
    now = datetime(2026, 11, 28, tzinfo=UTC)
    items = []
    for i in range(n):
        topic = rng.sample(vocab[:300], 15)
        body = "".join(
            "<p>" + " ".join(rng.choice(topic + vocab) for _ in range(60)) + "</p>"
            for _ in range(8)
        )
        title = " ".join(rng.choice(topic) for _ in range(10))
        items.append(
            Article(
                title=title,
                url=f"https://example.com/{i}",
                summary="",
                source=f"fonte{i % 25}",
                published_at=now - timedelta(minutes=i),
                body=body,
            )
        )
    return items


def stage(name, fn, *args):
    tracemalloc.start()
    start = time.perf_counter()
    result = fn(*args)
    took = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"{name:<10} {took:7.2f} s  {peak / 2**20:7.1f} MB pico")
    return result


def main(args: list[str]) -> None:
    news = pooled(Path(args[0])) if args else fake(FAKE_ITEMS)
    print(f"{len(news)} notícias")
    _last.clear()
    groups = stage("fatos", TfidfGrouper().group, news)
    grouped = {a.key for g in groups for a in g}
    units = groups + [[a] for a in news if a.key not in grouped]
    stories = stage("cópias", lambda: [build._story(list(u), {}, {}) for u in units])
    stage("temas", themes, [s.items for s in stories])
    stage("escritor", lambda: [build._trimmed(replace(s)) for s in stories[:10]])


if __name__ == "__main__":
    main(sys.argv[1:])
