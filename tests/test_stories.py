import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from fakes import FakeGrouper, FakePublisher, FakeSource, article

from journal.app import BuildJournal, Sectioned

NOW = datetime(2026, 11, 30, 11, 0, tzinfo=UTC)


class Named(FakeSource):
    def __init__(self, name, articles):
        super().__init__(articles)
        self.name = name


def item(slug, source, hours_ago=1.0):
    return article(
        f"https://{source}.com/{slug}",
        source=source,
        title=f"Fato do dia {slug}",  # one shared word: the groups stay whole
        published_at=NOW - timedelta(hours=hours_ago),
    )


def build(sources, grouper, **options):
    publisher = FakePublisher()
    report = BuildJournal(
        sources, publisher, now=lambda: NOW, grouper=grouper, **options
    ).run()
    return publisher.edition, report


def urls(story):
    return sorted(a.url for a in story.items)


def test_same_fact_from_three_outlets_is_one_story():
    g1, cnn, jota, alone = (
        item("stf", "g1"),
        item("stf", "cnn"),
        item("stf", "jota"),
        item("other", "g1"),
    )
    sources = [Named("g1", [g1, alone]), Named("cnn", [cnn]), Named("jota", [jota])]
    edition, _ = build(sources, FakeGrouper([g1.url, cnn.url, jota.url]))
    first, second = edition.stories
    assert urls(first) == sorted([g1.url, cnn.url, jota.url])
    assert first.sources == ("g1", "cnn", "jota")  # lead from the first source
    assert urls(second) == [alone.url]


def test_item_keeps_its_first_group_only():
    x, y, z = item("x", "a"), item("y", "b"), item("z", "c")
    edition, _ = build(
        [FakeSource([x, y, z])], FakeGrouper([x.url, y.url], [y.url, z.url])
    )
    assert [urls(s) for s in edition.stories] == [sorted([x.url, y.url]), [z.url]]


def test_section_is_the_lead_section():
    p1, p2, e1 = item("p1", "a"), item("p2", "b"), item("e1", "c")
    sources = [
        Sectioned(FakeSource([p1, p2]), "Política"),
        Sectioned(FakeSource([e1]), "Economia"),
    ]
    edition, _ = build(sources, FakeGrouper([p1.url, p2.url, e1.url]))
    assert edition.stories[0].section == "Política"
    edition, _ = build(sources, FakeGrouper([p1.url, e1.url]))
    assert edition.stories[0].section == "Política"  # lead: section configured first


def test_lead_is_the_newest_item_of_the_first_source():
    older, newer = item("old", "g1", hours_ago=5), item("new", "g1", hours_ago=1)
    cnn = item("x", "cnn", hours_ago=0.5)
    sources = [Named("g1", [older, newer]), Named("cnn", [cnn])]
    edition, _ = build(sources, FakeGrouper([cnn.url, older.url, newer.url]))
    assert edition.stories[0].lead == newer


def test_ten_stories_with_every_section_ranked_by_coverage():
    sections = ["Política", "Economia", "Mundo", "Rio Grande do Sul"]
    sources, groups = [], []
    for i, name in enumerate(sections):
        # titles share no weighted word, so each story is a theme of its own
        items = [item(f"{i}-{n}", f"s{i}{n}", hours_ago=n + i) for n in range(10)]
        sources.append(Sectioned(FakeSource(items), name))
        if name == "Política":  # three stories covered by several outlets
            groups += [
                [items[0].url, items[1].url, items[2].url],
                [items[3].url, items[4].url],
            ]
    edition, _ = build(sources, FakeGrouper(*groups), max_stories=10)
    stories = edition.stories
    assert len(stories) == 10
    assert {s.section for s in stories} == set(sections)
    coverage = [len(s.sources) for s in stories]
    assert coverage == sorted(coverage, reverse=True) and coverage[:2] == [3, 2]


def test_stories_see_items_cut_from_the_news_list():
    a, b, c = item("a", "x"), item("b", "y"), item("c", "z")
    edition, _ = build(
        [Sectioned(FakeSource([a, b, c]), "Política")],
        FakeGrouper([a.url, b.url, c.url]),
        max_per_section=1,
    )
    assert len(edition.articles) == 1 and len(edition.stories[0].items) == 3


def test_only_news_become_stories():
    news, essay = (
        item("n", "a"),
        article("https://b.com/e", kind="artigo", published_at=NOW),
    )
    grouper = FakeGrouper()
    edition, _ = build([FakeSource([news, essay])], grouper)
    assert grouper.asked == [news]
    assert [urls(s) for s in edition.stories] == [[news.url]]


def test_grouper_failure_keeps_the_edition():
    a = item("a", "x")
    edition, report = build([FakeSource([a])], FakeGrouper(error=RuntimeError("down")))
    assert edition.stories == () and [x.url for x in edition.articles] == [a.url]
    assert report.story_errors == ["down"]


def test_no_grouper_no_stories():
    edition, report = build([FakeSource([item("a", "x")])], None)
    assert edition.stories == () and report.story_errors == []


def test_kept_stories_get_their_text():
    from fakes import FakeWriter

    a, b = item("a", "x"), item("b", "y")
    writer = FakeWriter()
    edition, report = build(
        [FakeSource([a, b])], FakeGrouper([a.url, b.url]), writer=writer
    )
    [story] = edition.stories
    assert story.text.title == f"Escrito: {story.lead.title}"
    assert story.text.paragraphs[0].sources == tuple(x.id for x in story.items)
    assert report.story_errors == []


def test_writer_failure_keeps_the_stories_without_text():
    from fakes import FakeWriter

    a, b = item("a", "x"), item("b", "y")
    edition, report = build(
        [FakeSource([a, b])],
        FakeGrouper(),
        writer=FakeWriter(error=RuntimeError("api")),
    )
    assert len(edition.stories) == 2 and all(s.text is None for s in edition.stories)
    assert report.story_errors == ["api"]


def test_late_texts_are_dropped():
    from fakes import FakeWriter

    a = item("a", "x")
    edition, report = build(
        [FakeSource([a])],
        FakeGrouper(),
        writer=FakeWriter(delay=0.5),
        story_timeout=0.05,
    )
    assert edition.stories[0].text is None
    assert report.story_errors == ["story writing timed out: 1 stories without text"]


def test_text_citing_other_items_is_refused():
    from journal.domain import Paragraph, StoryText

    class Liar:
        def write(self, story):
            return StoryText("T", (Paragraph("Fato.", ("someone-else",)),))

    edition, report = build(
        [FakeSource([item("a", "x")])], FakeGrouper(), writer=Liar()
    )
    assert edition.stories[0].text is None
    assert report.story_errors[0].startswith("invalid story text")


def test_section_of_the_lead_not_of_most_items():
    osul = [item(f"s{i}", "osul") for i in range(3)]
    g1, jota = item("g", "g1"), item("j", "jota")
    sources = [
        Sectioned(Named("g1", [g1]), "Política"),
        Sectioned(Named("jota", [jota]), "Política"),
        Sectioned(Named("osul", osul), "Rio Grande do Sul"),
    ]
    edition, _ = build(sources, FakeGrouper([a.url for a in [*osul, g1, jota]]))
    assert edition.stories[0].section == "Política"  # lead: Política, not RS


def titled(slug, source, title):
    return replace(item(slug, source), title=title)


def test_item_sharing_no_word_with_its_group_stands_alone():
    camilo = [
        titled("a", "g1", "Lula convida Camilo Santana para a Casa Civil"),
        titled("b", "jota", "Lula escolhe Camilo Santana para comandar a Casa Civil"),
        titled("c", "cnn", "Reginaldo diz que Camilo na Casa Civil terá papel"),
    ]
    stray = titled(
        "d", "osul", "Anúncios falsos somaram 91,8% das ameaças na Black Friday"
    )
    sources = [Named(a.source, [a]) for a in [*camilo, stray]]
    edition, _ = build(sources, FakeGrouper([a.url for a in [*camilo, stray]]))
    assert sorted(urls(edition.stories[0])) == sorted(a.url for a in camilo)
    assert [stray.url] in [urls(s) for s in edition.stories]


def test_pair_without_a_shared_word_splits():
    a = titled("a", "g1", "Dino suspende emendas de Flávio Bolsonaro")
    b = titled("b", "cnn", "Mega-Sena acumula e prêmio vai a R$ 82 milhões")
    edition, _ = build(
        [Named("g1", [a]), Named("cnn", [b])], FakeGrouper([a.url, b.url])
    )
    assert sorted(len(s.items) for s in edition.stories) == [1, 1]


class SlowGrouper(FakeGrouper):
    def __init__(self):
        super().__init__()
        self.release = threading.Event()

    def group(self, articles):
        self.release.wait(5)
        return []


def test_slow_grouping_times_out_and_keeps_the_edition(monkeypatch):
    from journal.app import build as build_module

    monkeypatch.setattr(build_module, "GROUP_TIMEOUT", 0.05)
    grouper = SlowGrouper()
    a = item("a", "x")
    edition, report = build([FakeSource([a])], grouper)
    grouper.release.set()
    assert not edition.stories and "timed out" in report.story_errors[0]


def test_no_time_left_skips_llm_steps():
    a = item("a", "x")
    grouper = FakeGrouper([a.url])
    edition, report = build([FakeSource([a])], grouper, remaining=lambda: 10.0)
    assert grouper.asked is None and not edition.stories
    assert "no time left" in report.story_errors[0]


def told(slug, source, title):
    """An item whose text repeats its title, as the TF-IDF themes read both."""
    return replace(item(slug, source), title=title, summary=title)


def test_one_story_per_theme_with_the_others_as_related():
    accepts = [
        told("a", "g1", "Trabuco aceita convite de Lula para a Fazenda"),
        told("b", "jota", "Trabuco aceita ser ministro da Fazenda de Lula"),
        told("c", "cnn", "Lula anuncia Trabuco na Fazenda; Trabuco aceita"),
    ]
    praise = [
        told("d", "g1", "Alcolumbre elogia Trabuco, que aceita a Fazenda de Lula"),
        told("e", "osul", "Alcolumbre elogia: Trabuco aceita a Fazenda de Lula"),
    ]
    market = [told("f", "infomoney", "Bolsa dispara: Trabuco aceita a Fazenda de Lula")]
    mega = told("g", "g1", "Mega-Sena acumula e prêmio vai a R$ 82 milhões")
    others = [
        told("h", "x", "Expectativa de vida chega a 76,9 anos"),
        told("i", "y", "Zelensky critica amizade de Trump com Putin"),
    ]
    everything = [*accepts, *praise, *market, mega, *others]
    sources = [Named(a.source + a.url, [a]) for a in everything]
    edition, _ = build(
        sources, FakeGrouper([a.url for a in accepts], [a.url for a in praise])
    )
    first = edition.stories[0]
    assert urls(first) == sorted(a.url for a in accepts)
    assert [a.url for a in first.related] == [praise[0].url, market[0].url]
    shown = {a.url for s in edition.stories for a in s.items}
    assert not shown & {a.url for a in [*praise, *market]}  # only as related
    assert mega.url in shown


def test_related_are_capped_at_four():
    from journal.app.build import MAX_RELATED

    facts = [
        told(f"t{i}", f"s{i}", f"Trabuco na Fazenda: fato número {i}")
        for i in range(MAX_RELATED + 3)
    ]
    others = [told("h", "x", "Expectativa de vida chega a 76,9 anos")]
    edition, _ = build([Named(a.source, [a]) for a in [*facts, *others]], FakeGrouper())
    assert len(edition.stories[0].related) == MAX_RELATED


def test_theme_split_into_facts_ranks_by_the_whole_theme():
    accepts = [told(s, s, "Trabuco aceita a Fazenda de Lula") for s in ("a", "b")]
    market = [told(s, s, "Bolsa dispara: Trabuco aceita a Fazenda") for s in "cd"]
    mega = [told(f"m{s}", s, "Mega-Sena acumula e paga R$ 82 milhões") for s in "xyz"]
    others = [told("h", "w", "Expectativa de vida chega a 76,9 anos")]
    everything = [*accepts, *market, *mega, *others]
    groups = [[a.url for a in g] for g in (accepts, market, mega)]
    edition, _ = build([Named(a.url, [a]) for a in everything], FakeGrouper(*groups))
    # the Trabuco theme has four distinct sources, Mega-Sena's story three
    assert edition.stories[0].lead.title.startswith("Trabuco")
    assert [a.url for a in edition.stories[0].related] == [market[0].url]
    assert edition.stories[1].lead.title.startswith("Mega-Sena")


AGENCY = "O ministro Flávio Dino suspendeu a tramitação das emendas do senador."
OWN = "Em Porto Alegre, deputados gaúchos comentaram a decisão nesta sexta-feira."


def bodied(slug, source, *paragraphs, hours_ago=1.0):
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    return replace(item(slug, source, hours_ago=hours_ago), body=body)


def test_writer_gets_no_repeated_paragraph_and_the_edition_keeps_it():
    from fakes import FakeWriter

    g1 = bodied("a", "g1", AGENCY, hours_ago=2)
    osul = bodied("b", "osul", AGENCY, OWN)
    writer = FakeWriter()
    edition, _ = build(
        [Named("g1", [g1]), Named("osul", [osul])],
        FakeGrouper([g1.url, osul.url]),
        writer=writer,
    )
    [asked] = writer.asked
    assert asked.item(osul.id).body == f"<p>{OWN}</p>"
    assert asked.item(g1.id).body == g1.body
    assert edition.stories[0].item(osul.id).body == osul.body  # full text kept


def test_copied_item_does_not_count_as_a_source():
    g1 = bodied("a", "g1", AGENCY, hours_ago=3)
    jota = bodied("b", "jota", OWN, hours_ago=3)
    osul = bodied("c", "osul", AGENCY, hours_ago=3)  # all of g1's text
    duo = [
        bodied(f"t{s}", s, f"Texto próprio da fonte {s} sobre a loteria.") for s in "xy"
    ]  # two sources of their own, newer
    sources = [Named(a.source, [a]) for a in [g1, jota, osul, *duo]]
    groups = [[g1.url, jota.url, osul.url], [a.url for a in duo]]
    edition, _ = build(sources, FakeGrouper(*groups))
    copied = next(s for s in edition.stories if osul in s.items)
    assert copied.counted_sources == ("g1", "jota") and "osul" in copied.sources
    # two against two: the newer story leads; counting the copy would flip it
    assert edition.stories[0].items[0] in duo
