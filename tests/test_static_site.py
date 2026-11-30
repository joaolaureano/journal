import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta

import pytest
from fakes import article, edition

from journal.adapters import static_site
from journal.adapters.static_site import StaticSitePublisher
from journal.adapters.storage import LocalStorage, StoragePort
from journal.domain import Edition
from journal.ports import HistoryPort, PublisherPort, PublishError

DAY = date(2026, 11, 26)


def publisher(out):
    return StaticSitePublisher(LocalStorage(out))


def publish(out, *articles, day=DAY):
    publisher(out).publish(edition(*articles, day=day))
    return out / manifest(out)[-1]["path"]


def manifest(out):
    return json.loads((out / "editions.json").read_text(encoding="utf-8"))


def read_index(folder):
    return json.loads((folder / "articles.json").read_text(encoding="utf-8"))


def pages(out, archive=False):
    """Every page; without the archive, only pages that show news (the default kind)."""
    return [
        p.read_text(encoding="utf-8")
        for p in out.rglob("*.html")
        if archive
        or (
            p != out / "edicoes" / "index.html"
            and p.name not in ("artigos.html", "menu.html")
        )
    ]


def snapshot(path):
    return {p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()}


@pytest.fixture
def out(tmp_path):
    return tmp_path / "dist"


def test_is_a_publisher(out):
    assert isinstance(publisher(out), PublisherPort)
    assert isinstance(publisher(out), HistoryPort)
    assert isinstance(LocalStorage(out), StoragePort)


# articles.json


def test_writes_articles_json_in_order(out):
    items = [article("https://a.com/2"), article("https://a.com/1")]
    folder = publish(out, *items)
    index = read_index(folder)
    assert [x["url"] for x in index] == ["https://a.com/2", "https://a.com/1"]
    assert index[0] == {
        "id": items[0].id,
        "title": "Title of https://a.com/2",
        "url": "https://a.com/2",
        "summary": "",
        "source": "fake",
        "published_at": "2026-01-01T00:00:00+00:00",
        "image": None,
        "image_caption": None,
        "image_credit": None,
        "section": None,
        "kind": "noticia",
        "warmup": None,
    }


def test_non_ascii_kept_as_utf8(out):
    folder = publish(out, article(title="Ciência à noite"))
    assert "Ciência à noite".encode() in (folder / "articles.json").read_bytes()


# pages


def test_index_lists_articles_in_order_with_links(out):
    a = article("https://a.com/1", title="Primeiro", summary="Resumo um")
    b = article("https://a.com/2", title="Segundo", summary="Resumo dois")
    folder = publish(out, a, b)
    index = (folder / "index.html").read_text(encoding="utf-8")
    assert index.index("Primeiro") < index.index("Segundo")
    assert f'href="articles/{a.id}.html"' in index
    assert f'href="articles/{b.id}.html"' in index
    assert "Resumo um" in index and "fake" in index
    assert "Edição de 26 nov 2026" in index
    assert re.search(r"Edição de 26 nov 2026, \d\d:\d\d<", index)  # hora em que saiu


def test_empty_site_says_no_articles(out):
    folder = publish(out)
    assert "Nenhuma notícia publicada." in (folder / "index.html").read_text()
    assert "Nenhum artigo nesta edição." in (folder / "artigos.html").read_text()


def test_article_page_content(out):
    a = article("https://a.com/1", title="Título", summary="Resumo", source="Nature")
    folder = publish(out, a)
    page = (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    for text in ("Título", "Resumo", "Nature"):
        assert text in page
    assert 'href="https://a.com/1" target="_blank"' in page  # source opens in a new tab
    assert 'href="../index.html"' in page


def test_dates_shown_in_edition_timezone(out):
    from zoneinfo import ZoneInfo

    a = article(published_at=datetime(2026, 11, 2, 10, tzinfo=UTC))
    tz = ZoneInfo("America/Sao_Paulo")
    publisher(out).publish(Edition(DAY, (a,), tz))
    for page in pages(out):
        assert "2 nov 2026, 07:00" in page
        assert 'datetime="2026-11-02T10:00:00+00:00"' in page


def test_feed_text_is_escaped(out):
    a = article(title="<script>alert(1)</script>", summary='"><img src=x>')
    publish(out, a)
    for page in pages(out):
        assert "<script" not in page and "<img" not in page
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_image_shown_in_list_and_article_page(out):
    a = article(image="https://cdn.example.com/a.jpg")
    folder = publish(out, a)
    assert read_index(folder)[0]["image"] == "https://cdn.example.com/a.jpg"
    for page in pages(out):
        img = re.search(r"<img [^>]*>", page).group(0)
        assert 'src="https://cdn.example.com/a.jpg"' in img
        assert 'alt=""' in img
        assert 'loading="lazy"' in img
        assert 'referrerpolicy="no-referrer"' in img


def test_no_image_element_without_image(out):
    publish(out, article())
    assert not any("<img" in p or "<figcaption" in p for p in pages(out))


def article_page(folder, a):
    return (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")


def test_caption_with_credit_on_article_page(out):
    a = article(
        source="Ars Technica",
        image="https://cdn.example.com/a.jpg",
        image_caption="Asteroid Dimorphos",
        image_credit="ESA",
    )
    folder = publish(out, a)
    caption = re.search(r"<figcaption>(.*?)</figcaption>", article_page(folder, a))
    assert "Asteroid Dimorphos" in caption.group(1)
    assert "Imagem: ESA, via Ars Technica" in caption.group(1)
    assert read_index(folder)[0]["image_credit"] == "ESA"
    assert "<figcaption" not in (folder / "index.html").read_text(encoding="utf-8")


def test_caption_without_credit_names_source(out):
    a = article(source="BBC News World", image="https://cdn.example.com/a.jpg")
    folder = publish(out, a)
    caption = re.search(r"<figcaption>(.*?)</figcaption>", article_page(folder, a))
    assert "Imagem: BBC News World" in caption.group(1)
    assert ", via" not in caption.group(1)


def test_caption_and_credit_are_escaped(out):
    a = article(
        image="https://cdn.example.com/a.jpg",
        image_caption="<script>x()</script>",
        image_credit="<b>ESA</b>",
    )
    folder = publish(out, a)
    page = article_page(folder, a)
    assert "<script" not in page and "<b>" not in page
    assert "&lt;b&gt;ESA&lt;/b&gt;" in page


def test_image_url_is_escaped(out):
    a = article(image='https://cdn.example.com/a.jpg?q="><script>x()</script>')
    publish(out, a)
    for page in pages(out):
        assert "<script" not in page
        assert "&quot;&gt;&lt;script&gt;" in page


def test_site_is_self_contained(out):
    publish(out, article())
    assert (out / "style.css").is_file()
    [fingerprinted] = out.glob("style.*.css")
    for page in pages(out, archive=True):
        assert 'lang="pt-BR"' in page
        assert re.search(rf'href="(\.\./)*{fingerprinted.name}"', page)
        assert "<script" not in page
        internal = [h for h in re.findall(r'href="([^"]+)"', page) if "://" not in h]
        assert internal and not any(h.startswith("/") for h in internal)


# editions


def test_edition_folder_named_by_date(out):
    folder = publish(out, article())
    assert folder == out / "edicoes" / "2026-11-26"
    assert manifest(out) == [
        {
            "date": "2026-11-26",
            "revision": 1,
            "path": "edicoes/2026-11-26/",
            "articles": 1,
            "published_at": manifest(out)[0]["published_at"],
        }
    ]


def test_front_page_shows_latest_edition_with_links_into_it(out):
    publish(out, article("https://a.com/old"), day=date(2026, 11, 25))
    new = article("https://a.com/new", title="Nova", summary="Resumo")
    publish(out, new)
    front = (out / "index.html").read_text(encoding="utf-8")
    assert "Nova" in front and "Edição de 26 nov 2026" in front
    assert f'href="edicoes/2026-11-26/articles/{new.id}.html"' in front
    assert 'href="edicoes/index.html"' in menu(out)  # the archive, through the menu


def test_same_day_publish_adds_revision_without_overwriting(out):
    first = publish(out, article("https://a.com/1"))
    before = snapshot(first)
    second = publish(out, article("https://a.com/2"))
    assert second == out / "edicoes" / "2026-11-26-2"
    assert snapshot(first) == before
    assert [e["revision"] for e in manifest(out)] == [1, 2]
    assert "(revisão 2)" in (out / "index.html").read_text(encoding="utf-8")


def test_existing_folder_not_in_manifest_is_not_overwritten(out):
    publish(out, article())
    (out / "editions.json").write_text("[]")  # manifest lost
    folder = publish(out, article("https://a.com/x"))
    assert folder == out / "edicoes" / "2026-11-26-2"


def test_archive_lists_editions_newest_first(out):
    publish(out, article(), day=date(2026, 11, 25))
    publish(out, article(), article("https://a.com/2"))
    archive = (out / "edicoes" / "index.html").read_text(encoding="utf-8")
    assert archive.index("26 nov 2026") < archive.index("25 nov 2026")
    assert 'href="2026-11-26/index.html"' in archive
    assert "2 artigos" in archive


def test_article_page_links_back_to_its_edition(out):
    a = article()
    folder = publish(out, a)
    page = (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    assert 'href="../index.html"' in page
    assert re.search(r'href="\.\./\.\./\.\./style\.[0-9a-f]{10}\.css"', page)


def test_stylesheet_file_is_named_after_its_content(out):
    page = (publish(out, article()) / "index.html").read_text(encoding="utf-8")
    css = (out / "style.css").read_bytes()
    name = f"style.{hashlib.sha256(css).hexdigest()[:10]}.css"
    assert (out / name).read_bytes() == css
    assert f'href="../../{name}"' in page


def test_changed_stylesheet_gets_a_new_file(out, monkeypatch):
    publish(out, article("https://a.com/1"))
    first = {p.name for p in out.glob("style.*.css")}
    read = static_site._read
    monkeypatch.setattr(
        static_site,
        "_read",
        lambda name: read(name) + "/* mudou */" if name == "style.css" else read(name),
    )
    publish(out, article("https://a.com/2"))
    second = {p.name for p in out.glob("style.*.css")} - first
    assert len(second) == 1
    assert f'href="{second.pop()}"' in (out / "index.html").read_text(encoding="utf-8")


def test_tabs_sit_between_edition_date_and_section_index(out):
    publish(out, article(summary="x", section="Ciência"))
    page = (out / "index.html").read_text(encoding="utf-8")
    assert page.index("Edição de") < page.index('nav class="tabs"')
    assert page.index('nav class="tabs"') < page.index('nav class="sections"')


# failure and safety


def test_failed_publish_keeps_front_page_and_manifest(out, monkeypatch):
    publish(out, article("https://a.com/a"))
    front, listed = (out / "index.html").read_bytes(), manifest(out)

    def broken(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(static_site, "_article_page", broken)
    with pytest.raises(PublishError, match="disk full"):
        publish(out, article("https://a.com/b"))
    assert (out / "index.html").read_bytes() == front
    assert manifest(out) == listed


def test_corrupt_manifest_raises_publish_error(out):
    publish(out, article())
    (out / "editions.json").write_text("{not json")
    with pytest.raises(PublishError, match="editions.json"):
        publish(out, article())


def test_refuses_unrelated_directory(tmp_path):
    (tmp_path / "notes.txt").write_text("precious")
    with pytest.raises(PublishError, match="refusing"):
        publisher(tmp_path).publish(edition(article()))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["notes.txt"]


def test_accepts_site_from_before_editions(tmp_path):
    (tmp_path / "articles.json").write_text("[]")
    publisher(tmp_path).publish(edition(article()))
    assert (tmp_path / "editions.json").is_file()


def test_accepts_folder_with_only_the_llm_cache(tmp_path):
    (tmp_path / "llm-cache" / "warmup").mkdir(parents=True)
    publisher(tmp_path).publish(edition(article()))
    assert (tmp_path / "editions.json").is_file()


def test_publishes_into_empty_directory(out):
    out.mkdir()
    publish(out, article())
    assert (out / "index.html").is_file()


def test_storage_rejects_keys_outside_root(out):
    with pytest.raises(PublishError, match="outside"):
        LocalStorage(out).write("../escape.txt", b"x")


# history (seen.json)


def test_history_lists_stories_from_earlier_days_only(out):
    a, b = article("https://a.com/a"), article("https://a.com/b")
    publish(out, a, day=date(2026, 11, 25))
    publish(out, b)
    history = publisher(out)
    assert history.published_before(date(2026, 11, 26)) == {a.key}
    assert history.published_before(date(2026, 11, 27)) == {a.key, b.key}
    assert history.published_before(date(2026, 11, 25)) == set()


def test_history_keeps_first_date_on_revision(out):
    a = article()
    publish(out, a, day=date(2026, 11, 25))
    publish(out, a)
    assert publisher(out).published_before(date(2026, 11, 26)) == {a.key}


def test_history_forgets_after_retention(out):
    a = article("https://a.com/a")
    publish(out, a, day=date(2026, 8, 1))
    publish(out, article("https://a.com/b"), day=date(2026, 11, 26))
    assert a.key not in publisher(out).published_before(date(2026, 11, 27))


def test_empty_site_has_no_history(out):
    assert publisher(out).published_before(DAY) == set()


def test_corrupt_history_raises_publish_error(out):
    publish(out, article())
    (out / "seen.json").write_text("[]")
    with pytest.raises(PublishError, match="seen.json"):
        publisher(out).published_before(DAY)


# sections


def test_edition_grouped_by_section_with_headings(out):
    a = article("https://a.com/1", title="Ciencia 1", section="Ciência")
    b = article("https://a.com/2", title="Tech 1", section="Tecnologia")
    c = article("https://a.com/3", title="Solta")
    folder = publish(out, a, b, c)
    index = (folder / "index.html").read_text(encoding="utf-8")
    assert index.index('<h1 id="ciencia">Ciência</h1>') < index.index("Ciencia 1")
    assert index.index("Ciencia 1") < index.index('<h1 id="tecnologia">Tecnologia</h1>')
    assert index.index('<h1 id="tecnologia">Tecnologia</h1>') < index.index(
        '<h1 id="outras">Outras</h1>'
    )
    assert read_index(folder)[0]["section"] == "Ciência"


def test_no_section_headings_without_sections(out):
    folder = publish(out, article())
    assert "<h1>" not in (folder / "index.html").read_text(encoding="utf-8")


# editions menu


def menu(out):
    return (out / "menu.html").read_text(encoding="utf-8")


def frame(page):
    return re.search(r'<nav class="editions-menu".*?<iframe src="([^"]+)"', page, re.S)[
        1
    ]


def test_menu_lists_editions_newest_first_and_marks_current(out):
    publish(out, article("https://a.com/old"), day=date(2026, 11, 25))
    publish(out, article("https://a.com/new"))
    shared = menu(out)
    assert shared.index("26/11/2026") < shared.index("25/11/2026")
    assert '<li id="e-2026-11-26"><a href="edicoes/2026-11-26/index.html">' in shared
    assert 'href="index.html">Última edição' in shared
    assert 'href="edicoes/index.html">Todas as edições' in shared
    assert '<base target="_top">' in shared
    front = (out / "index.html").read_text(encoding="utf-8")
    assert frame(front) == "menu.html#e-2026-11-26"


def test_earlier_edition_shows_the_later_ones(out):
    publish(out, article("https://a.com/old"), day=date(2026, 11, 25))
    publish(out, article("https://a.com/new"))
    page = (out / "edicoes" / "2026-11-25" / "index.html").read_text(encoding="utf-8")
    assert frame(page) == "../../menu.html#e-2026-11-25"
    assert "26/11/2026" in menu(out)  # the shared menu, rewritten by the later one


def test_menu_shows_revision_number(out):
    publish(out, article("https://a.com/1"))
    publish(out, article("https://a.com/2"))
    second = '<a href="edicoes/2026-11-26-2/index.html">26/11/2026 · 2</a>'
    assert f'<li id="e-2026-11-26-2">{second}' in menu(out)
    assert ">26/11/2026</a>" in menu(out)
    front = (out / "index.html").read_text(encoding="utf-8")
    assert frame(front) == "menu.html#e-2026-11-26-2"


def test_menu_keeps_the_30_most_recent(out):
    for back in range(30, -1, -1):
        publish(out, article(), day=DAY - timedelta(days=back))
    shared = menu(out)
    assert len(re.findall(r"<li ", shared)) == 30
    assert "28/10/2026" in shared and "27/10/2026" not in shared


def test_every_page_has_the_menu(out):
    a = article()
    folder = publish(out, a)
    others = [p for p in out.rglob("*.html") if p.name != "menu.html"]
    assert all('class="editions-menu"' in p.read_text(encoding="utf-8") for p in others)
    page = (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    assert frame(page) == "../../../menu.html#e-2026-11-26"
    archive = (out / "edicoes" / "index.html").read_text(encoding="utf-8")
    assert frame(archive) == "../menu.html"


# section index


def test_section_index_links_to_each_section_in_order(out):
    a = article("https://a.com/1", section="Ciência")
    b = article("https://a.com/2", section="Brasil e mundo")
    page = (publish(out, a, b) / "index.html").read_text(encoding="utf-8")
    nav = re.search(r'<nav class="sections".*?</nav>', page).group(0)
    assert nav.index('href="#ciencia"') < nav.index('href="#brasil-e-mundo"')
    assert '<h1 id="brasil-e-mundo">Brasil e mundo</h1>' in page
    assert page.index('class="edition"') < page.index('class="sections"')


def test_no_section_index_without_sections(out):
    page = (publish(out, article()) / "index.html").read_text(encoding="utf-8")
    assert 'class="sections"' not in page


def test_article_without_summary_or_image_links_to_its_source(out):
    bare = article("https://news.example/x", title="Só link")
    folder = publish(out, bare)
    index = (folder / "index.html").read_text(encoding="utf-8")
    link = 'href="https://news.example/x" target="_blank" rel="noopener noreferrer"'
    assert f"<a {link}>Só link" in index
    assert f"articles/{bare.id}.html" not in index
    assert (folder / "articles" / f"{bare.id}.html").is_file()


# full text


def test_article_page_shows_body_in_place_of_summary(out):
    body = '<p>Um <strong>dois</strong></p><p>três</p><img src="https://c.com/f.jpg">'
    a = article(summary="Resumo curto", body=body)
    folder = publish(out, a)
    page = (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    assert f'<div class="body">{body}</div>' in page
    assert "Resumo curto" not in page
    assert "Resumo curto" in (folder / "index.html").read_text(encoding="utf-8")


def test_article_page_without_body_shows_summary(out):
    a = article(summary="Só o resumo")
    page = (publish(out, a) / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    assert "<p>Só o resumo</p>" in page and 'class="body"' not in page


def test_pages_ask_not_to_be_indexed(out):
    publish(out, article(summary="x"))
    for page in pages(out, archive=True):
        assert '<meta name="robots" content="noindex, nofollow">' in page


# news and articles


def test_news_and_articles_get_their_own_pages(out):
    news = article("https://a.com/n", title="Notícia", summary="n")
    essay = article("https://a.com/e", title="Ensaio", summary="e", kind="artigo")
    folder = publish(out, news, essay)
    for where in (folder, out):
        index = (where / "index.html").read_text(encoding="utf-8")
        artigos = (where / "artigos.html").read_text(encoding="utf-8")
        assert "Notícia" in index and "Ensaio" not in index
        assert "Ensaio" in artigos and ">Notícia<" not in artigos


def test_tabs_mark_the_current_page(out):
    folder = publish(out, article(summary="x"))
    artigos = (folder / "artigos.html").read_text(encoding="utf-8")
    index = (folder / "index.html").read_text(encoding="utf-8")
    assert '<a href="artigos.html" aria-current="page">Artigos</a>' in artigos
    assert '<a href="index.html">Notícias</a>' in artigos
    assert '<a href="index.html" aria-current="page">Notícias</a>' in index


def test_articles_show_reading_time(out):
    body = "<p>" + " ".join(["palavra"] * 2400) + "</p>"
    long = article("https://a.com/l", summary="s", body=body, kind="artigo")
    bare = article("https://a.com/b", summary="s", kind="artigo")
    news = article("https://a.com/n", summary="s", body=body)
    folder = publish(out, long, bare, news)
    artigos = (folder / "artigos.html").read_text(encoding="utf-8")
    assert artigos.count("min de leitura") == 1 and "12 min de leitura" in artigos
    assert "min de leitura" not in (folder / "index.html").read_text(encoding="utf-8")


def test_article_page_links_back_to_its_kind(out):
    essay = article(summary="e", kind="artigo")
    page = (publish(out, essay) / "articles" / f"{essay.id}.html").read_text()
    assert 'href="../artigos.html"' in page


def test_root_index_is_written_last(out):
    written = []
    storage = LocalStorage(out)
    original = storage.write
    storage.write = lambda key, data: (written.append(key), original(key, data))[1]
    StaticSitePublisher(storage).publish(edition(article()))
    assert written[-2:] == ["artigos.html", "index.html"]


# AI warm-up


def test_warmup_replaces_summary_and_is_labelled(out):
    a = article(kind="artigo", summary="Do feed.", warmup="Da IA <b>x</b>.")
    folder = publish(out, a)
    listing = (folder / "artigos.html").read_text(encoding="utf-8")
    assert "Resumo por IA</span> Da IA &lt;b&gt;x&lt;/b&gt;." in listing
    assert "Do feed." not in listing and "<b>x" not in listing
    page = (folder / "articles" / f"{a.id}.html").read_text(encoding="utf-8")
    label = "Resumo gerado por IA a partir de fake"
    assert page.index(label) < page.index("Da IA &lt;b&gt;") < page.index("Do feed.")
    assert read_index(folder)[0]["warmup"] == "Da IA <b>x</b>."


def test_article_without_warmup_has_no_ai_label(out):
    a = article(kind="artigo", summary="Do feed.")
    folder = publish(out, a)
    for name in ("artigos.html", f"articles/{a.id}.html"):
        assert "por IA" not in (folder / name).read_text(encoding="utf-8")


# stories


def story_edition():
    from journal.domain import Story

    g1 = article("https://g1.com/stf", source="g1 política", title="STF <decide>")
    cnn = article("https://cnn.com/stf", source="CNN Brasil política", summary="Resumo")
    jota = article("https://jota.info/stf", source="JOTA")
    alone = article("https://g1.com/other", source="g1 política")
    stories = (Story((g1, cnn, jota), "Política"), Story((alone,), "Política"))
    # only g1 and alone made the news list; cnn and jota were cut by the limit
    return Edition(DAY, (g1, alone), stories=stories), stories


def test_front_page_opens_with_the_stories(out):
    ed, stories = story_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    for page in (folder / "index.html", out / "index.html"):
        html = page.read_text(encoding="utf-8")
        block = html.split("Histórias do dia", 1)[1].split("Todas as notícias", 1)[0]
        assert (
            "STF &lt;decide&gt;" in block
            and "3 fontes" in block
            and "1 fonte ·" in block
        )
        for a in stories[0].items:
            assert f'articles/{a.id}.html">{a.source}</a>' in block
    assert "Histórias do dia" not in (folder / "artigos.html").read_text(
        encoding="utf-8"
    )


def test_stories_json_and_pages_for_items_cut_from_the_list(out):
    ed, stories = story_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    data = json.loads((folder / "stories.json").read_text(encoding="utf-8"))
    assert data[0] == {
        "id": stories[0].id,
        "section": "Política",
        "ids": [a.id for a in stories[0].items],
        "sources": ["g1 política", "CNN Brasil política", "JOTA"],
        "text": None,
    }
    for a in stories[0].items:
        assert (folder / "articles" / f"{a.id}.html").exists()
    assert len(read_index(folder)) == 2  # the news list is unchanged


def test_story_items_count_as_published(out):
    ed, stories = story_edition()
    publisher(out).publish(ed)
    history = publisher(out)
    later = history.published_before(DAY + timedelta(days=1))
    assert {a.key for a in stories[0].items} <= later


def test_no_stories_no_block(out):
    folder = publish(out, article())
    assert "Histórias do dia" not in (folder / "index.html").read_text(encoding="utf-8")
    assert json.loads((folder / "stories.json").read_text(encoding="utf-8")) == []


def written_edition():
    from journal.domain import Divergence, Paragraph, Story, StoryText

    g1 = article("https://g1.com/stf", source="g1 política", title="STF decide")
    jota = article("https://jota.info/stf", source="JOTA")
    text = StoryText(
        "O STF <decidiu>",
        (
            Paragraph("Primeiro <script>alert(1)</script>.", (g1.id, jota.id)),
            Paragraph("Segundo, segundo o JOTA.", (jota.id,)),
        ),
        (Divergence("Placar", ((g1.id, "7 a 4"), (jota.id, "8 a 3"))),),
    )
    story = Story((g1, jota), "Política", text)
    return Edition(DAY, (g1, jota), stories=(story,)), story


def test_story_page_credits_and_escapes(out):
    ed, story = written_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    html = (folder / "historias" / f"{story.id}.html").read_text(encoding="utf-8")
    g1, jota = story.items
    assert "<h1>O STF &lt;decidiu&gt;</h1>" in html
    assert "Texto por IA" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    first = html.split("Primeiro", 1)[1].split("</p>", 1)[0]
    assert f'../articles/{g1.id}.html">g1 política' in first and "JOTA</a>" in first
    block = html.split("Divergências", 1)[1]
    assert "Placar" in block and "7 a 4" in block and "8 a 3" in block
    for a in story.items:
        assert f'href="{a.url}" target="_blank" rel="noopener noreferrer"' in html


def test_front_page_shows_the_written_story(out):
    ed, story = written_edition()
    publisher(out).publish(ed)
    html = (out / "index.html").read_text(encoding="utf-8")
    block = html.split("Histórias do dia", 1)[1].split("Todas as notícias", 1)[0]
    assert f'historias/{story.id}.html">O STF &lt;decidiu&gt;</a>' in block
    assert "Texto por IA" in block and "Primeiro &lt;script&gt;" in block
    assert "divergência" in block


def test_stories_json_has_the_text(out):
    ed, story = written_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    [entry] = json.loads((folder / "stories.json").read_text(encoding="utf-8"))
    g1, jota = story.items
    assert entry["text"]["title"] == "O STF <decidiu>"
    assert entry["text"]["paragraphs"][1] == {
        "text": "Segundo, segundo o JOTA.",
        "sources": [jota.id],
    }
    assert entry["text"]["divergences"][0]["views"] == [
        {"id": g1.id, "says": "7 a 4"},
        {"id": jota.id, "says": "8 a 3"},
    ]


def test_story_without_text_has_no_page(out):
    ed, stories = story_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    assert not (folder / "historias").exists()


def stories_block(out):
    html = (out / "index.html").read_text(encoding="utf-8")
    return html.split("Histórias do dia", 1)[1].split("Todas as notícias", 1)[0]


def test_front_page_entries_have_section_and_ai_label_in_meta(out):
    ed, _ = written_edition()
    publisher(out).publish(ed)
    block = stories_block(out)
    assert '<p class="kicker s-politica">Política</p>' in block
    meta = block.split('<p class="meta">', 1)[1].split("</p>", 1)[0]
    assert "Texto por IA" in meta and "divergência" in meta


def test_lead_story_shows_its_image_with_credit(out):
    from journal.domain import Story

    lead = article(
        "https://g1.com/a", image="https://g1.com/a.jpg", image_credit="Fulano"
    )
    other = article("https://g1.com/b", image="https://g1.com/b.jpg")
    ed = Edition(DAY, (lead, other), stories=(Story((lead,)), Story((other,))))
    publisher(out).publish(ed)
    block = stories_block(out)
    first, second = block.split("<li>")[1:3]
    assert "<figure>" in first and "Imagem: Fulano, via fake" in first
    assert "<figure>" not in second and 'class="thumb"' in second


def test_lead_story_without_image_has_no_figure(out):
    ed, _ = story_edition()
    publisher(out).publish(ed)
    assert "<figure>" not in stories_block(out)


def test_front_page_links_each_source_once(out):
    from journal.domain import Story

    a, b = (article(f"https://g1.com/{n}", source="g1 política") for n in "ab")
    jota = article("https://jota.info/c", source="JOTA")
    ed = Edition(DAY, (a, b, jota), stories=(Story((a, b, jota), "Política"),))
    publisher(out).publish(ed)
    sources = stories_block(out).split('class="story-sources">', 1)[1].split("</p>")[0]
    assert sources.count("g1 política") == 1 and sources.count("JOTA") == 1
    assert f"articles/{a.id}.html" in sources and f"articles/{b.id}.html" not in sources


def test_every_page_has_the_icon(out):
    publish(out, article())
    shown = [p for p in out.rglob("*.html") if p.name != "menu.html"]  # menu: a frame
    assert all(
        '<link rel="icon" href="data:image/svg+xml,' in p.read_text() for p in shown
    )


def test_story_page_header(out):
    from journal.domain import Paragraph, Story, StoryText

    sul = article(
        "https://osul.com.br/a",
        source="O Sul",
        image="https://cdn.example.com/a.jpg",
        published_at=datetime(2026, 11, 26, 18, 30, tzinfo=UTC),
    )
    sul2 = article("https://osul.com.br/b", source="O Sul")
    jota = article("https://jota.info/a", source="JOTA")
    text = StoryText("Título", (Paragraph("Texto.", (sul.id, sul2.id, jota.id)),), ())
    story = Story((sul, sul2, jota), "Rio Grande do Sul", text)
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("America/Sao_Paulo")
    publisher(out).publish(
        Edition(DAY, (sul, sul2, jota), stories=(story,), timezone=tz)
    )
    folder = out / manifest(out)[-1]["path"]
    html = (folder / "historias" / f"{story.id}.html").read_text(encoding="utf-8")
    head = html.split('<article class="story">', 1)[1].split("Texto.", 1)[0]
    assert head.index("Rio Grande do Sul") < head.index("<h1>Título</h1>")
    meta = head.split('<p class="meta">', 1)[1].split("</p>", 1)[0]
    assert "26 nov 2026, 15:30" in meta and "Texto por IA" in meta
    assert meta.count("O Sul</a>") == 1 and meta.count("JOTA</a>") == 1
    assert '<figure><img class="photo" src="https://cdn.example.com/a.jpg"' in head
    assert "Imagem: O Sul" in head


def test_story_page_without_image_has_no_figure(out):
    ed, story = written_edition()
    publisher(out).publish(ed)
    folder = out / manifest(out)[-1]["path"]
    html = (folder / "historias" / f"{story.id}.html").read_text(encoding="utf-8")
    assert "<figure" not in html


def test_section_colours_are_readable_on_white():
    def luminance(hex_colour: str) -> float:
        rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    css = static_site._read("style.css")
    colours = re.findall(r"\.kicker\.s-[\w-]+ \{ color: (#[0-9a-f]{6}); \}", css)
    assert len(colours) >= 4
    for c in colours:
        assert 1.05 / (luminance(c) + 0.05) >= 4.5, c


def test_related_stories_on_front_page_and_story_page(out):
    from dataclasses import replace

    ed, story = written_edition()
    market = article(
        "https://infomoney.com/m", source="InfoMoney", title="Bolsa <sobe>"
    )
    praise = article("https://g1.com/p", source="g1 política", title="Reações")
    story = replace(story, related=(market, praise))
    publisher(out).publish(replace(ed, stories=(story,)))
    folder = out / manifest(out)[-1]["path"]
    front = (out / "index.html").read_text(encoding="utf-8")
    page = (folder / "historias" / f"{story.id}.html").read_text(encoding="utf-8")
    for html, pages in (
        (front, f"{manifest(out)[-1]['path']}articles/"),
        (page, "../articles/"),
    ):
        block = html.split("Leia também", 1)[1].split("</ul>", 1)[0]
        assert f'href="{pages}{market.id}.html">Bolsa &lt;sobe&gt;</a>' in block
        assert f'href="{pages}{praise.id}.html">Reações</a>' in block
    assert page.index("Leia também") < page.index("<h2>Fontes</h2>")
    for a in (market, praise):
        assert (folder / "articles" / f"{a.id}.html").exists()


def test_no_related_no_block(out):
    ed, _ = written_edition()
    publisher(out).publish(ed)
    assert "Leia também" not in (out / "index.html").read_text(encoding="utf-8")


def test_copied_item_is_linked_but_not_counted(out):
    from journal.domain import Story

    g1 = article("https://g1.com/stf", source="g1 política", title="STF decide")
    jota = article("https://jota.info/stf", source="JOTA")
    osul = article("https://osul.com.br/stf", source="O Sul")
    story = Story((g1, jota, osul), "Política", copies=frozenset({osul.id}))
    publisher(out).publish(Edition(DAY, (g1,), stories=(story,)))
    block = (
        (out / "index.html").read_text(encoding="utf-8").split("Histórias do dia")[1]
    )
    assert "2 fontes ·" in block and f'articles/{osul.id}.html">O Sul</a>' in block
