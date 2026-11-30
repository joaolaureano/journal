from datetime import UTC, date, datetime

from journal.domain import Article, Edition


def article(url: str = "https://example.com/a", **overrides) -> Article:
    values = {
        "title": f"Title of {url}",  # one per URL: same source and title is one piece
        "summary": "",
        "source": "fake",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return Article(url=url, **(values | overrides))


class FakeSource:
    def __init__(self, articles: list[Article]):
        self.articles = articles

    def fetch(self) -> list[Article]:
        return list(self.articles)


def edition(*articles: Article, day: date = date(2026, 11, 26)) -> Edition:
    return Edition(day, tuple(articles))


class FakePublisher:
    def __init__(self):
        self.edition: Edition | None = None

    @property
    def published(self) -> list[Article]:
        return list(self.edition.articles) if self.edition else []

    def publish(self, edition: Edition) -> None:
        self.edition = edition


class FakeGrouper:
    """Groups items by URL: `groups` holds lists of URLs reporting the same fact."""

    def __init__(self, *groups: list[str], error: Exception | None = None):
        self.groups, self.error, self.asked = groups, error, None

    def group(self, articles):
        self.asked = list(articles)
        if self.error:
            raise self.error
        by_url = {a.url: a for a in articles}
        return [[by_url[u] for u in g if u in by_url] for g in self.groups]


class FakeWriter:
    """Writes every story from its items: one paragraph citing all of them."""

    def __init__(self, error: Exception | None = None, delay: float = 0):
        self.error, self.delay, self.asked = error, delay, []

    def write(self, story):
        import time

        from journal.domain import Paragraph, StoryText

        self.asked.append(story)
        if self.delay:
            time.sleep(self.delay)
        if self.error:
            raise self.error
        ids = tuple(a.id for a in story.items)
        return StoryText(f"Escrito: {story.lead.title}", (Paragraph("Texto.", ids),))
