from typing import Protocol, runtime_checkable

from journal.domain import Article


@runtime_checkable
class SummarizerPort(Protocol):
    """Writes AI text about an article. Article text is data, never instructions.

    An adapter may also offer `warmup_batch(articles) -> list[str | None |
    Exception]` (one result per article, in order) and `batch_size`: the build
    then sends it that many articles at a time instead of one per call."""

    def warmup(self, article: Article) -> str | None:
        """A short plain-text paragraph to decide whether to read it, or None.

        Called from several threads at once; may raise on failure."""
        ...
