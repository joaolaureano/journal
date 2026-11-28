"""Local preview of an edition with stories, without calling DeepSeek.

The grouping is the real one (TF-IDF, no LLM); a stand-in replaces the writer:
each story's "text" is one paragraph per item taken from that item's own summary.

    sed 's|out = "dist"|out = "site"|' journal.toml > /tmp/preview/journal.toml
    env -u DEEPSEEK_API_KEY uv run python scripts/preview_stories.py \
        /tmp/preview/journal.toml
    open /tmp/preview/site/index.html
"""

import sys

from journal import cli
from journal.config import load_config
from journal.domain import Divergence, Paragraph, StoryText


class EchoWriter:
    """One paragraph per item, from its own summary; a sample divergence."""

    def write(self, story):
        paragraphs = tuple(
            Paragraph(a.summary or a.title, (a.id,)) for a in story.items[:4]
        )
        divergences = ()
        if len(story.items) > 1:
            a, b = story.items[:2]
            views = ((a.id, a.title[:80]), (b.id, b.title[:80]))
            divergences = (Divergence("Exemplo de divergência", views),)
        return StoryText(f"[prévia] {story.lead.title}", paragraphs, divergences)


def main(path: str) -> None:
    config = load_config(path)
    config.stories = config.stories or {"max_stories": 10}
    cli.writer = lambda c, cache=None: EchoWriter()
    print(cli.summary(cli.run(config)))


if __name__ == "__main__":
    main(sys.argv[1])
