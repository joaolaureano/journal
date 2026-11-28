from importlib.metadata import EntryPoint, EntryPoints
from pathlib import Path

import pytest
from fakes import FakeSource, article

from journal import config
from journal.adapters.rss import RssSource
from journal.adapters.static_site import StaticSitePublisher
from journal.config import AdapterType, ConfigError, load_config

PUBLISHER = '[publisher]\ntype = "static-site"\n'
RSS = '[[sources]]\ntype = "rss"\nname = "{name}"\nurl = "{url}"\n'


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "journal.toml"
    path.write_text(text, encoding="utf-8")
    return path


def rss(name="Nature", url="https://www.nature.com/nature.rss", extra=""):
    return RSS.format(name=name, url=url) + extra


def test_two_sources_in_order_and_publisher(tmp_path):
    cfg = load_config(
        write(
            tmp_path,
            rss("A", "https://a.com/feed") + rss("B", "https://b.com/feed") + PUBLISHER,
        )
    )
    assert [type(s) for s in cfg.sources] == [RssSource, RssSource]
    assert [s.name for s in cfg.sources] == ["A", "B"]
    assert isinstance(cfg.publisher, StaticSitePublisher)


def test_rss_source_options(tmp_path):
    cfg = load_config(write(tmp_path, rss(extra="timeout = 3\n") + PUBLISHER))
    source = cfg.sources[0]
    assert (source.location, source.name, source.timeout) == (
        "https://www.nature.com/nature.rss",
        "Nature",
        3,
    )


def test_rss_timeout_defaults_to_10(tmp_path):
    assert load_config(write(tmp_path, rss() + PUBLISHER)).sources[0].timeout == 10


def test_rss_full_text_is_opt_in(tmp_path):
    assert not load_config(write(tmp_path, rss() + PUBLISHER)).sources[0].full_text
    cfg = load_config(write(tmp_path, rss(extra="full_text = true\n") + PUBLISHER))
    assert cfg.sources[0].full_text


def test_relative_out_resolved_against_config_dir(tmp_path, monkeypatch):
    site = tmp_path / "site"
    site.mkdir()
    monkeypatch.chdir(tmp_path)
    path = site / "journal.toml"
    path.write_text(rss() + PUBLISHER + 'out = "public"\n')
    assert load_config(path).publisher.storage.root == site.resolve() / "public"


def test_out_defaults_to_dist(tmp_path):
    publisher = load_config(write(tmp_path, rss() + PUBLISHER)).publisher
    assert publisher.storage.root == tmp_path.resolve() / "dist"


def test_registered_source_type_is_usable(tmp_path, monkeypatch):
    fake = FakeSource([])
    monkeypatch.setitem(
        config.SOURCE_TYPES,
        "fake",
        AdapterType(build=lambda options, _dir: fake, required={"label": str}),
    )
    text = '[[sources]]\ntype = "fake"\nlabel = "x"\n' + PUBLISHER
    assert load_config(write(tmp_path, text)).sources == [fake]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("sources = [\n", "invalid TOML"),
        (PUBLISHER, "sources"),
        ("sources = []\n" + PUBLISHER, "sources"),
        (rss(), "publisher"),
        (
            '[[sources]]\ntype = "carrier-pigeon"\n' + PUBLISHER,
            r"source #1: unknown type 'carrier-pigeon' \(known: rss, rss-archive\)",
        ),
        (
            rss() + '[[sources]]\ntype = "rss"\nname = "x"\n' + PUBLISHER,
            r"source #2.*'url'",
        ),
        (rss(extra='ulr = "x"\n') + PUBLISHER, "'ulr'"),
        (rss(extra='timeout = "fast"\n') + PUBLISHER, "'timeout'"),
        (rss(extra="timeout = true\n") + PUBLISHER, "'timeout'"),
        (rss(extra="timeout = 0\n") + PUBLISHER, "'timeout' must be > 0"),
        (rss(extra='full_text = "yes"\n') + PUBLISHER, "'full_text'"),
        (rss() + '[publisher]\ntype = "ftp"\n', "publisher: unknown type 'ftp'"),
    ],
    ids=[
        "invalid-toml",
        "no-sources",
        "empty-sources",
        "no-publisher",
        "unknown-type",
        "missing-option",
        "unknown-option",
        "wrong-type",
        "bool-is-not-a-number",
        "timeout-not-positive",
        "full-text-not-bool",
        "unknown-publisher-type",
    ],
)
def test_invalid_configuration_rejected(tmp_path, text, message):
    with pytest.raises(ConfigError, match=message):
        load_config(write(tmp_path, text))


def test_missing_file_rejected(tmp_path):
    with pytest.raises(ConfigError, match="nope.toml"):
        load_config(tmp_path / "nope.toml")


# plugins (entry points)


def plugins(monkeypatch, *declared):
    """Pretend the given (name, value, group) entry points are installed."""
    installed = EntryPoints(EntryPoint(n, v, g) for n, v, g in declared)
    monkeypatch.setattr(config, "entry_points", lambda **p: installed.select(**p))


FAKE_SOURCE = '[[sources]]\ntype = "fake"\nurl = "https://plugin.example/a"\n'


def test_plugin_source_type_used_like_builtin(tmp_path, monkeypatch):
    plugins(monkeypatch, ("fake", "sample_plugin:FAKE", "journal.sources"))
    source = load_config(write(tmp_path, FAKE_SOURCE + PUBLISHER)).sources[0]
    assert [a.url for a in source.fetch()] == ["https://plugin.example/a"]


def test_plugin_types_listed_as_known(tmp_path, monkeypatch):
    plugins(monkeypatch, ("fake", "sample_plugin:FAKE", "journal.sources"))
    text = '[[sources]]\ntype = "nope"\n' + PUBLISHER
    with pytest.raises(ConfigError, match=r"known: fake, rss"):
        load_config(write(tmp_path, text))


def test_unused_broken_plugin_is_ignored(tmp_path, monkeypatch):
    plugins(monkeypatch, ("broken", "no_such_module:X", "journal.sources"))
    assert load_config(write(tmp_path, rss() + PUBLISHER)).sources


def test_used_broken_plugin_rejected(tmp_path, monkeypatch):
    plugins(monkeypatch, ("broken", "no_such_module:X", "journal.sources"))
    text = '[[sources]]\ntype = "broken"\n' + PUBLISHER
    with pytest.raises(ConfigError, match=r"'broken' \(no_such_module:X\)"):
        load_config(write(tmp_path, text))


def test_entry_point_not_an_adapter_type_rejected(tmp_path, monkeypatch):
    plugins(monkeypatch, ("odd", "sample_plugin:NOT_AN_ADAPTER", "journal.sources"))
    text = '[[sources]]\ntype = "odd"\n' + PUBLISHER
    with pytest.raises(ConfigError, match="'odd'.*not an AdapterType"):
        load_config(write(tmp_path, text))


def test_plugin_reusing_builtin_name_is_ambiguous(tmp_path, monkeypatch):
    plugins(monkeypatch, ("rss", "sample_plugin:FAKE", "journal.sources"))
    with pytest.raises(ConfigError, match="built-in, sample_plugin:FAKE"):
        load_config(write(tmp_path, rss() + PUBLISHER))


def test_non_string_type_rejected(tmp_path):
    text = "[[sources]]\ntype = [1]\n" + PUBLISHER
    with pytest.raises(ConfigError, match="'type' must be a string"):
        load_config(write(tmp_path, text))


# [filter]


def test_no_filter_by_default(tmp_path):
    cfg = load_config(write(tmp_path, rss() + PUBLISHER))
    assert cfg.article_filter is None and cfg.max_articles is None


def test_filter_from_configuration(tmp_path):
    text = rss() + PUBLISHER + '[filter]\ninclude = ["selic"]\nmax_articles = 5\n'
    cfg = load_config(write(tmp_path, text))
    assert cfg.max_articles == 5
    assert cfg.max_age_days is None
    assert cfg.article_filter.matches(article(title="Copom mantém a Selic"))
    assert not cfg.article_filter.matches(article(title="Futebol"))


@pytest.mark.parametrize(
    "table, key",
    [
        ("max_articles = 0", "max_articles"),
        ("max_age_days = 0", "max_age_days"),
        ("max_age_days = 1.5", "max_age_days"),
        ("max_articles = true", "max_articles"),
        ('max_articles = "5"', "max_articles"),
        ('include = "selic"', "include"),
        ('include = [""]', "include"),
        ("exclude = [1]", "exclude"),
        ('exclude_domains = [""]', "exclude_domains"),
        ('inclde = ["selic"]', "inclde"),
    ],
)
def test_invalid_filter_rejected(tmp_path, table, key):
    with pytest.raises(ConfigError, match=key):
        load_config(write(tmp_path, rss() + PUBLISHER + f"[filter]\n{table}\n"))


def test_max_age_days_from_configuration(tmp_path):
    cfg = load_config(
        write(tmp_path, rss() + PUBLISHER + "[filter]\nmax_age_days = 2\n")
    )
    assert cfg.max_age_days == 2


def test_filter_must_be_table(tmp_path):
    with pytest.raises(ConfigError, match=r"\[filter\]"):
        load_config(write(tmp_path, 'filter = "selic"\n' + rss() + PUBLISHER))


# storage and timezone


def test_storage_table_selects_local_out(tmp_path):
    text = rss() + PUBLISHER + 'storage = { type = "local", out = "site" }\n'
    assert load_config(write(tmp_path, text)).publisher.storage.root == (
        tmp_path.resolve() / "site"
    )


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ('out = "a"\nstorage = { type = "local" }\n', "either 'out' or 'storage'"),
        ('storage = { type = "ftp" }\n', "storage: unknown type 'ftp'"),
        ('storage = { type = "local", dir = "x" }\n', "'dir'"),
        ('storage = "local"\n', "'storage'"),
    ],
)
def test_invalid_storage_rejected(tmp_path, extra, message):
    with pytest.raises(ConfigError, match=message):
        load_config(write(tmp_path, rss() + PUBLISHER + extra))


def test_timezone_defaults_to_sao_paulo(tmp_path):
    assert str(load_config(write(tmp_path, rss() + PUBLISHER)).timezone) == (
        "America/Sao_Paulo"
    )


def test_timezone_from_configuration(tmp_path):
    text = 'timezone = "Europe/Lisbon"\n' + rss() + PUBLISHER
    assert str(load_config(write(tmp_path, text)).timezone) == "Europe/Lisbon"


@pytest.mark.parametrize("value", ['"Mars/Olympus"', "3"])
def test_invalid_timezone_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="timezone"):
        load_config(write(tmp_path, f"timezone = {value}\n" + rss() + PUBLISHER))


# sections


def test_section_wraps_any_source(tmp_path):
    from journal.app import Sectioned

    cfg = load_config(write(tmp_path, rss(extra='section = "Ciência"\n') + PUBLISHER))
    [source] = cfg.sources
    assert isinstance(source, Sectioned) and source.section == "Ciência"
    assert isinstance(source.source, RssSource)


def test_kind_wraps_any_source(tmp_path):
    cfg = load_config(write(tmp_path, rss(extra='kind = "artigo"\n') + PUBLISHER))
    [source] = cfg.sources
    assert source.kind == "artigo" and source.section is None


@pytest.mark.parametrize("value", ['"blog"', "1"])
def test_invalid_kind_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="kind"):
        load_config(write(tmp_path, rss(extra=f"kind = {value}\n") + PUBLISHER))


@pytest.mark.parametrize("value", ['""', "3"])
def test_invalid_section_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="section"):
        load_config(write(tmp_path, rss(extra=f"section = {value}\n") + PUBLISHER))


def test_max_per_section_from_configuration(tmp_path):
    text = rss() + PUBLISHER + "[filter]\nmax_per_section = 3\n"
    assert load_config(write(tmp_path, text)).max_per_section == 3


def test_s3_storage_from_configuration(tmp_path, monkeypatch):
    from journal.adapters import s3

    monkeypatch.setattr(
        s3.S3Storage, "__init__", lambda self, b, p="": setattr(self, "bucket", b)
    )
    text = rss() + PUBLISHER + 'storage = { type = "s3", bucket = "meu-jornal" }\n'
    storage = load_config(write(tmp_path, text)).publisher.storage
    assert isinstance(storage, s3.S3Storage) and storage.bucket == "meu-jornal"


def test_summarizer_options(tmp_path):
    text = rss() + PUBLISHER + "[summarizer]\nmax_calls = 10\ntimeout = 90\n"
    assert load_config(write(tmp_path, text)).summarizer == {
        "max_calls": 10,
        "timeout": 90,
    }
    assert load_config(write(tmp_path, rss() + PUBLISHER)).summarizer is None


@pytest.mark.parametrize(
    "line", ["max_calls = 0", "max_call = 5", 'model = ""', "timeout = true"]
)
def test_invalid_summarizer_option(tmp_path, line):
    key = line.split()[0]
    with pytest.raises(ConfigError, match=f"'{key}'"):
        load_config(write(tmp_path, rss() + PUBLISHER + f"[summarizer]\n{line}\n"))


def test_paths_wraps_any_source(tmp_path):
    extra = 'paths = ["/politica/", "/economia/"]\n'
    cfg = load_config(write(tmp_path, rss(extra=extra) + PUBLISHER))
    [source] = cfg.sources
    assert source.paths == ("/politica/", "/economia/") and source.section is None


@pytest.mark.parametrize("value", ['["politica"]', "[]", '"/politica/"', "[1]"])
def test_invalid_paths_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="paths"):
        load_config(write(tmp_path, rss(extra=f"paths = {value}\n") + PUBLISHER))


def test_pool_table(tmp_path):
    assert load_config(write(tmp_path, rss() + PUBLISHER)).pool is None
    cfg = load_config(write(tmp_path, rss() + PUBLISHER + "[pool]\n"))
    assert cfg.pool == 48
    cfg = load_config(write(tmp_path, rss() + PUBLISHER + "[pool]\nhours = 36\n"))
    assert cfg.pool == 36


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ("hours = 0", "hours"),
        ("hours = true", "hours"),
        ('hours = "48"', "hours"),
        ("hour = 48", "hour"),
    ],
)
def test_invalid_pool_rejected(tmp_path, table, key):
    with pytest.raises(ConfigError, match=key):
        load_config(write(tmp_path, rss() + PUBLISHER + f"[pool]\n{table}\n"))


def archive(extra=""):
    return (
        '[[sources]]\ntype = "rss-archive"\nname = "The Morning Paper"\n'
        f'url = "https://blog.acolyer.org/feed/"\n{extra}'
    )


def test_archive_source(tmp_path):
    from journal.adapters.archive import ArchiveSource

    cfg = load_config(write(tmp_path, archive("pages = 108\n") + PUBLISHER))
    [source] = cfg.sources
    assert isinstance(source, ArchiveSource) and source.pages == 108


@pytest.mark.parametrize("value", ["0", "true"])
def test_archive_needs_positive_pages(tmp_path, value):
    with pytest.raises(ConfigError, match="pages"):
        load_config(write(tmp_path, archive(f"pages = {value}\n") + PUBLISHER))


def test_archive_without_pages_rejected(tmp_path):
    with pytest.raises(ConfigError, match="pages"):
        load_config(write(tmp_path, archive() + PUBLISHER))


def test_stories_table(tmp_path):
    assert load_config(write(tmp_path, rss() + PUBLISHER)).stories is None
    cfg = load_config(
        write(tmp_path, rss() + PUBLISHER + "[stories]\nmax_stories = 8\n")
    )
    assert cfg.stories == {"max_stories": 8}


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ("max_stories = 0", "max_stories"),
        ("max_stories = 2.5", "max_stories"),
        ('model = ""', "model"),
        ("timeout = -1", "timeout"),
        ("max_story = 8", "max_story"),
        ("max_calls = 0", "max_calls"),
        ("max_input_chars = 0", "max_input_chars"),
    ],
)
def test_invalid_stories_rejected(tmp_path, table, key):
    with pytest.raises(ConfigError, match=key):
        load_config(write(tmp_path, rss() + PUBLISHER + f"[stories]\n{table}\n"))


def test_pool_refresh_on_build(tmp_path):
    cfg = load_config(write(tmp_path, rss() + PUBLISHER + "[pool]\n"))
    assert cfg.pool_refresh is True
    text = rss() + PUBLISHER + "[pool]\nrefresh_on_build = false\n"
    assert load_config(write(tmp_path, text)).pool_refresh is False


def test_pool_refresh_must_be_bool(tmp_path):
    with pytest.raises(ConfigError, match="refresh_on_build"):
        load_config(
            write(tmp_path, rss() + PUBLISHER + '[pool]\nrefresh_on_build = "no"\n')
        )


def test_categories_reach_the_rss_source(tmp_path):
    extra = (
        '[sources.categories]\n"Rio Grande do Sul" = "RS"\n"Política" = "Política"\n'
    )
    [source] = load_config(write(tmp_path, rss(extra=extra) + PUBLISHER)).sources
    assert list(source.categories.items()) == [
        ("Rio Grande do Sul", "RS"),
        ("Política", "Política"),
    ]


@pytest.mark.parametrize("value", ['["Política"]', "{}", '{ "Política" = "" }'])
def test_invalid_categories_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="categories"):
        load_config(write(tmp_path, rss(extra=f"categories = {value}\n") + PUBLISHER))


def test_section_chosen_by_the_source_wins():
    from dataclasses import replace

    from fakes import article

    from journal.app import Sectioned

    class Fixed:
        def fetch(self):
            return [replace(article("https://a.com/1"), section="Política"), article()]

    got = Sectioned(Fixed(), "RS").fetch()
    assert [a.section for a in got] == ["Política", "RS"]
