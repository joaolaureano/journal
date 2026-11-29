from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

from journal.domain import Article
from journal.ports import SourceError, SourcePort

# one per feed, all waiting on the network: 8 took 8 s, 32 took 3 s (29/11/2026)
FETCH_WORKERS = 32


def fetch_all(
    sources: Sequence[SourcePort], workers: int = FETCH_WORKERS
) -> list[list[Article] | SourceError]:
    """Each source's articles or error, in source order, `workers` sources at a time.

    A slow or hanging feed holds one worker, not the whole build."""

    def one(source: SourcePort) -> list[Article] | SourceError:
        try:
            return source.fetch()
        except SourceError as exc:
            return exc
        except Exception as exc:  # a buggy adapter must not sink the others
            name = getattr(source, "name", type(source).__name__)
            error = SourceError(f"unexpected error in source {name}: {exc!r}")
            error.__cause__ = exc
            return error

    if not sources:
        return []
    with ThreadPoolExecutor(min(workers, len(sources))) as pool:
        return list(pool.map(one, sources))
