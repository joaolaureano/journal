from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta, tzinfo

from journal.app.clustering import themes, words
from journal.app.copies import without_copies
from journal.app.fetch import fetch_all
from journal.app.filter import KeywordFilter
from journal.domain import Article, Edition, Story, dedup_key
from journal.ports import (
    GrouperPort,
    HistoryPort,
    PublisherPort,
    SourceError,
    SourcePort,
    SummarizerPort,
    WriterPort,
)

__all__ = ["BuildError", "BuildJournal", "BuildReport", "dedup_key"]

FUTURE_TOLERANCE = timedelta(days=1)
WARMUP_WORKERS = 8
WARMUP_TIMEOUT = 180.0  # seconds for the whole step; the Lambda has 600
MAX_STORIES = 10
MAX_RELATED = 4  # other stories of a kept story's theme, shown as related
STORY_WORKERS = 10  # every story at once: long texts take a minute each
STORY_TIMEOUT = 240.0  # seconds for writing every story
GROUP_TIMEOUT = 150.0  # seconds for grouping the day's news into stories
RESERVE = 45.0  # seconds kept for publishing when a deadline is given


class BuildError(Exception):
    """No source delivered articles, so nothing was published."""


@dataclass
class BuildReport:
    edition: Edition
    errors: list[SourceError] = field(default_factory=list)
    fetched: int = 0  # unique articles read, before filtering
    already_published: int = 0  # dropped: published in an earlier day's edition
    warmup_errors: list[str] = field(default_factory=list)  # distinct messages
    story_errors: list[str] = field(default_factory=list)  # grouping failed: none

    @property
    def warmups(self) -> int:
        return sum(a.warmup is not None for a in self.edition.articles)

    @property
    def articles(self) -> list[Article]:
        return list(self.edition.articles)


class BuildJournal:
    def __init__(
        self,
        sources: Sequence[SourcePort],
        publisher: PublisherPort,
        article_filter: KeywordFilter | None = None,
        max_articles: int | None = None,
        max_age_days: int | None = None,
        max_per_section: int | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        timezone: tzinfo = UTC,
        history: HistoryPort | None = None,
        summarizer: SummarizerPort | None = None,
        warmup_timeout: float = WARMUP_TIMEOUT,
        grouper: GrouperPort | None = None,
        max_stories: int = MAX_STORIES,
        writer: WriterPort | None = None,
        story_timeout: float = STORY_TIMEOUT,
        remaining: Callable[[], float] | None = None,
    ):
        self.sources = sources
        self.publisher = publisher
        self.article_filter = article_filter
        self.max_articles = max_articles
        self.max_age_days = max_age_days
        self.max_per_section = max_per_section
        self.now = now
        self.timezone = timezone  # decides which day an edition belongs to
        self.history = history  # what earlier editions already published
        self.summarizer = summarizer  # writes the articles' warm-up paragraph
        self.warmup_timeout = warmup_timeout
        self.grouper = grouper  # finds items about the same fact
        self.max_stories = max_stories
        self.writer = writer  # writes each kept story from its items
        self.story_timeout = story_timeout
        # seconds left before the run is killed (the Lambda's clock); AI steps
        # shrink to fit and keep RESERVE for publishing. None: no deadline.
        self.remaining = remaining

    def run(self) -> BuildReport:
        by_url: dict[str, Article] = {}
        errors: list[SourceError] = []
        succeeded = 0
        for fetched in fetch_all(self.sources):  # in parallel, results in order
            if isinstance(fetched, SourceError):
                errors.append(fetched)
                continue
            succeeded += 1
            for article in fetched:
                by_url.setdefault(article.key, article)
        if not succeeded:
            raise BuildError(
                "no source fetched successfully: "
                + ("; ".join(map(str, errors)) or "no sources configured")
            )
        day = self.now().astimezone(self.timezone).date()
        seen = self.history.published_before(day) if self.history else set()
        unique = _one_per_title(list(by_url.values()), seen)
        fresh = {a.key: a for a in unique if a.key not in seen}
        kept = [
            a
            for a in fresh.values()
            if self._in_window(a)
            and (not self.article_filter or self.article_filter.matches(a))
        ]
        articles = sorted(kept, key=lambda a: (-a.published_at.timestamp(), a.url))
        # sections in the order their first source was configured; others last
        order = list(dict.fromkeys(getattr(s, "section", None) for s in self.sources))
        rank = {name: i for i, name in enumerate(n for n in order if n is not None)}
        # stories see every candidate: the per-section cap is for the news list only
        stories, story_errors = self._stories(
            [a for a in articles if a.kind == "noticia"], rank
        )
        stories, write_errors = self._write(stories)
        story_errors += write_errors
        if self.max_per_section is not None:
            articles = _cap_per_section(articles, self.max_per_section)
        articles = articles[: self.max_articles]
        articles.sort(key=lambda a: rank.get(a.section, len(rank)))  # stable
        articles, warmup_errors = self._warm_up(articles)
        edition = Edition(day, tuple(articles), self.timezone, tuple(stories))
        self.publisher.publish(edition)
        return BuildReport(
            edition,
            errors,
            fetched=len(by_url),
            already_published=len(unique) - len(fresh),
            warmup_errors=warmup_errors,
            story_errors=story_errors,
        )

    def _stories(
        self, news: list[Article], rank: dict[str, int]
    ) -> tuple[list[Story], list[str]]:
        """The day's stories, best covered first; a grouper failure gives none."""
        if self.grouper is None or not news:
            return [], []
        timeout = self._budget(GROUP_TIMEOUT)
        if timeout <= 0:
            return [], ["no time left for grouping stories"]
        pool = ThreadPoolExecutor(1)
        future = pool.submit(self.grouper.group, news)
        pool.shutdown(wait=False)
        try:
            groups = [_coherent(g) for g in future.result(timeout=timeout)]
        except TimeoutError:
            return [], [f"story grouping timed out after {timeout:.0f}s"]
        except Exception as exc:  # any adapter failure only costs the stories
            return [], [str(exc) or repr(exc)]
        candidates = {a.key for a in news}
        taken: set[str] = set()
        sets: list[list[Article]] = []
        for group in [*groups, *([a] for a in news)]:  # leftovers stand alone
            items = []
            for a in group:
                if a.key in candidates and a.key not in taken:
                    taken.add(a.key)
                    items.append(a)
            if items:
                sets.append(items)
        sources = {getattr(s, "name", None): i for i, s in enumerate(self.sources)}
        ranked = sorted((_story(items, rank, sources) for items in sets), key=_coverage)
        ranked = _one_per_theme(ranked)
        best: dict[str | None, Story] = {}
        for story in ranked:
            best.setdefault(story.section, story)
        firsts = sorted(best.values(), key=lambda s: rank.get(s.section, len(rank)))
        chosen = {s.id for s in firsts[: self.max_stories]}
        for story in ranked:
            if len(chosen) >= self.max_stories:
                break
            chosen.add(story.id)
        return [s for s in ranked if s.id in chosen], []

    def _write(self, stories: list[Story]) -> tuple[list[Story], list[str]]:
        """Adds the writer's text to each story; failures only leave it without."""
        if self.writer is None or not stories:
            return stories, []
        timeout = self._budget(self.story_timeout)
        if timeout <= 0:
            return stories, ["no time left for writing stories"]
        pool = ThreadPoolExecutor(STORY_WORKERS)
        futures = {pool.submit(self.writer.write, _trimmed(s)): s for s in stories}
        done, pending = wait(futures, timeout=timeout)
        pool.shutdown(wait=False, cancel_futures=True)  # late answers are dropped
        texts, errors = {}, []
        for future in done:
            try:
                text = future.result()
            except Exception as exc:  # any adapter failure only costs this text
                errors.append(str(exc) or repr(exc))
                continue
            if text:
                texts[futures[future].id] = text
        if pending:
            errors.append(
                f"story writing timed out: {len(pending)} stories without text"
            )
        written = []
        for story in stories:
            if story.id in texts:
                try:
                    story = replace(story, text=texts[story.id])
                except ValueError as exc:  # cites items outside the story
                    errors.append(f"invalid story text: {exc}")
            written.append(story)
        return written, list(dict.fromkeys(errors))

    def _warm_up(self, articles: list[Article]) -> tuple[list[Article], list[str]]:
        """Adds the summarizer's warm-up to each `artigo`; failures only skip it."""
        targets = [a for a in articles if a.kind == "artigo"]
        if self.summarizer is None or not targets:
            return articles, []
        timeout = self._budget(self.warmup_timeout)
        if timeout <= 0:
            return articles, ["no time left for warm-ups"]
        size = max(1, int(getattr(self.summarizer, "batch_size", 1)))
        chunks = [targets[i : i + size] for i in range(0, len(targets), size)]
        pool = ThreadPoolExecutor(WARMUP_WORKERS)
        futures = {pool.submit(self._warm_chunk, c): c for c in chunks}
        done, pending = wait(futures, timeout=timeout)
        pool.shutdown(wait=False, cancel_futures=True)  # late calls are dropped
        texts, errors = {}, []
        for future in done:
            for a, result in zip(futures[future], future.result(), strict=True):
                if isinstance(result, Exception):
                    errors.append(str(result) or repr(result))
                elif result:
                    texts[a.key] = result
        if pending:
            late = sum(len(futures[f]) for f in pending)
            errors.append(f"warm-up timed out: {late} articles without it")
        warmed = [
            replace(a, warmup=texts[a.key]) if a.key in texts else a for a in articles
        ]
        return warmed, list(dict.fromkeys(errors))

    def _warm_chunk(self, chunk: list[Article]) -> list[str | None | Exception]:
        """Warm-ups of one chunk, one result per article; never raises. Uses the
        summarizer's `warmup_batch` when it has one (several articles per call)."""
        batch = getattr(self.summarizer, "warmup_batch", None)
        if batch is not None:
            try:
                results = list(batch(chunk))
                if len(results) == len(chunk):
                    return results
                raise ValueError(f"{len(results)} warm-ups for {len(chunk)} articles")
            except Exception as exc:  # any adapter failure only skips these items
                return [exc] * len(chunk)
        results: list[str | None | Exception] = []
        for a in chunk:
            try:
                results.append(self.summarizer.warmup(a))
            except Exception as exc:
                results.append(exc)
        return results

    def _budget(self, step: float) -> float:
        """Seconds this AI step may take: its own limit, cut to the deadline."""
        if self.remaining is None:
            return step
        return min(step, self.remaining() - RESERVE)

    def _in_window(self, article: Article) -> bool:
        """Drops stale articles and ones dated implausibly far in the future."""
        now = self.now()
        if article.published_at > now + FUTURE_TOLERANCE:
            return False
        if self.max_age_days is None or article.evergreen:
            return True
        return article.published_at >= now - timedelta(days=self.max_age_days)


def _coherent(group: list[Article]) -> list[Article]:
    """The group without items whose title shares no word with the others' (with
    two of them, in groups of four or more): the grouper sometimes adds a different
    fact. Dropped items stand alone."""
    titles = [set(words(a.title)) for a in group]
    need = 2 if len(group) >= 4 else 1
    kept = []
    for i, a in enumerate(group):
        others = Counter(w for j, ws in enumerate(titles) if j != i for w in ws)
        if any(others[w] >= need for w in titles[i]):
            kept.append(a)
    return kept


def _story(items: list[Article], rank: dict[str, int], sources: dict) -> Story:
    """Lead: newest item of the source configured first. Section: the lead's, so a
    regional section configured last keeps only stories no other section covered."""
    items.sort(
        key=lambda a: (sources.get(a.source, len(sources)), -a.published_at.timestamp())
    )
    _, copies = without_copies(tuple(items))
    return Story(tuple(items), items[0].section, copies=frozenset(copies))


def _trimmed(story: Story) -> Story:
    """The story as the writer gets it: without paragraphs another source of the
    story published first. Same ids, so the text still fits the full story."""
    items, _ = without_copies(story.items)
    return replace(story, items=tuple(items))


def _one_per_theme(ranked: list[Story]) -> list[Story]:
    """The best-ranked story of each theme, carrying the leads of the theme's other
    stories, best ranked first, as related. Themes covered by more distinct sources
    come first, so the day's big subject leads even when split into facts."""
    firsts: dict[int, Story] = {}
    related: dict[int, list[Article]] = {}
    sources: dict[int, set[str]] = {}
    for story, theme in zip(ranked, themes([s.items for s in ranked]), strict=True):
        sources.setdefault(theme, set()).update(story.counted_sources)
        if theme not in firsts:
            firsts[theme], related[theme] = story, []
        elif len(related[theme]) < MAX_RELATED:
            related[theme].append(story.lead)
    order = sorted(firsts, key=lambda t: -len(sources[t]))  # stable: rank breaks ties
    return [replace(firsts[t], related=tuple(related[t])) for t in order]


def _coverage(story: Story) -> tuple[int, float]:
    """More distinct sources of their own first, then the newest item."""
    return (
        -len(story.counted_sources),
        -max(a.published_at.timestamp() for a in story.items),
    )


def _cap_per_section(articles: list[Article], limit: int) -> list[Article]:
    """Keeps the first `limit` articles of each section and kind, preserving order."""
    counts: dict[tuple[str | None, str], int] = {}
    kept = []
    for a in articles:
        key = (a.section, a.kind)  # news and articles of a section count apart
        counts[key] = counts.get(key, 0) + 1
        if counts[key] <= limit:
            kept.append(a)
    return kept


def _one_per_title(articles: list[Article], seen: set[str]) -> list[Article]:
    """One article per source and title, in their order: a site that posts the same
    piece under two URLs shows it once. One an earlier edition published stands for
    the pair, so the other is not news the next day."""
    kept: dict[object, Article] = {}
    for a in articles:
        title = " ".join(a.title.casefold().split())
        group = (a.source, title) if title else a.key
        if group not in kept or (a.key in seen and kept[group].key not in seen):
            kept[group] = a
    return list(kept.values())
