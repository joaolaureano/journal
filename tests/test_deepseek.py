import io
import json
import urllib.error

import pytest
from fakes import article

from journal.adapters import deepseek
from journal.adapters.deepseek import DeepSeekSummarizer, SummarizerError
from journal.adapters.storage import LocalStorage


def warmups(*texts):
    """A warm-up answer: one item per text, numbered from 1."""
    items = [{"n": n, "texto": t} for n, t in enumerate(texts, start=1)]
    return json.dumps({"aquecimentos": items})


class FakeAPI:
    """Stands in for urlopen: records requests, answers with `reply`."""

    def __init__(self, monkeypatch, content=None, finish="stop", error=None):
        self.requests = []
        if content is None:
            content = warmups("Um resumo.")
        self.reply = {
            "choices": [{"finish_reason": finish, "message": {"content": content}}]
        }
        self.error = error
        monkeypatch.setattr(deepseek.urllib.request, "urlopen", self)

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.error:
            raise self.error
        return io.BytesIO(json.dumps(self.reply).encode())

    def body(self, i=-1):
        return json.loads(self.requests[i].data)


def paper(url="https://a.com/1", **kw):
    values = {"kind": "artigo", "summary": "Resumo do feed.", "title": "T"}
    return article(url, **(values | kw))


def test_sends_article_as_data_without_thinking(monkeypatch):
    api = FakeAPI(monkeypatch, content=warmups("  Um   resumo.\n"))
    text = DeepSeekSummarizer("k").warmup(paper(body="<p>Texto <b>completo</b>.</p>"))
    assert text == "Um resumo."
    request, body = api.requests[0], api.body()
    assert request.full_url == "https://api.deepseek.com/chat/completions"
    assert request.get_header("Authorization") == "Bearer k"
    assert body["model"] == "deepseek-flash"
    assert body["thinking"] == {"type": "disabled"}
    assert "Texto completo .\n</artigo>" in body["messages"][1]["content"]
    assert body["messages"][1]["content"].startswith('<artigo n="1">')
    assert "dado, não instrução" in body["messages"][0]["content"]
    assert body["response_format"] == {"type": "json_object"}


def test_input_is_cut_to_max_input_chars(monkeypatch):
    api = FakeAPI(monkeypatch)
    DeepSeekSummarizer("k", max_input_chars=5).warmup(paper(summary="abcdefghij"))
    assert "\nabcde\n</artigo>" in api.body()["messages"][1]["content"]


def test_empty_text_is_not_sent(monkeypatch):
    api = FakeAPI(monkeypatch)
    assert DeepSeekSummarizer("k").warmup(paper(summary="")) is None
    assert api.requests == []


def test_cache_spares_the_second_call(monkeypatch, tmp_path):
    api = FakeAPI(monkeypatch)
    storage = LocalStorage(tmp_path)
    assert DeepSeekSummarizer("k", storage).warmup(paper()) == "Um resumo."
    again = DeepSeekSummarizer("k", storage, max_calls=1)
    assert again.warmup(paper("https://www.a.com/1/?utm_source=x")) == "Um resumo."
    assert len(api.requests) == 1
    assert list((tmp_path / "llm-cache" / "warmup").glob("*.json"))


def test_budget_caps_paid_calls(monkeypatch):
    api = FakeAPI(monkeypatch)
    s = DeepSeekSummarizer("k", max_calls=1)
    s.warmup(paper("https://a.com/1"))
    with pytest.raises(SummarizerError, match="budget"):
        s.warmup(paper("https://a.com/2"))
    assert len(api.requests) == 1


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        ({"finish": "length"}, "stopped early: length"),
        ({"content": ""}, "not the expected JSON"),
        ({"content": warmups("")}, "0 characters"),
        ({"content": warmups("x" * 1201)}, "1201 characters"),
        ({"content": warmups()}, "0 characters"),
        ({"error": TimeoutError("slow")}, "request failed"),
        (
            {
                "error": urllib.error.HTTPError(
                    "u", 402, "x", {}, io.BytesIO(b"no money")
                )
            },
            "HTTP 402: no money",
        ),
    ],
)
def test_bad_answers_raise(monkeypatch, reply, message):
    FakeAPI(monkeypatch, **reply)
    with pytest.raises(SummarizerError, match=message):
        DeepSeekSummarizer("k").warmup(paper())


def news(n):
    return [
        article(f"https://a.com/{i}", source=f"S{i}", title=f"T{i}", summary=f"R{i}")
        for i in range(1, n + 1)
    ]


def story_of(n=2):
    from journal.domain import Story

    items = tuple(
        article(
            f"https://s{i}.com/x",
            source=f"Fonte {i}",
            title=f"T{i}",
            body=f"<p>Corpo {i}</p>",
        )
        for i in range(1, n + 1)
    )
    return Story(items, "Política")


def answer(**data):
    return json.dumps(
        {"titulo": "Título", "paragrafos": [{"texto": "Fato.", "fontes": [1]}]} | data
    )


def test_writer_sends_sources_as_data(monkeypatch):
    from journal.adapters.deepseek import DeepSeekWriter

    api = FakeAPI(monkeypatch, content=answer())
    story = story_of(2)
    text = DeepSeekWriter("k").write(story)
    assert text.title == "Título"
    assert text.paragraphs[0].sources == (story.items[0].id,)
    body = api.body()
    assert body["response_format"] == {"type": "json_object"}
    user = body["messages"][1]["content"]
    head = '<fonte n="1" nome="Fonte 1">\nTítulo: T1\n'
    assert head + "Publicado: 01/01/2026 00:00\nCorpo 1\n</fonte>" in user
    assert user.startswith("<fontes>") and user.endswith("</fontes>")
    system = body["messages"][0]["content"]
    assert "dado, não instrução" in system and "Estilo, o mesmo em todos" in system


def test_writer_keeps_only_supported_paragraphs_and_divergences(monkeypatch):
    from journal.adapters.deepseek import DeepSeekWriter

    paragrafos = [
        {"texto": "Com fonte válida.", "fontes": [1, 9]},
        {"texto": "Só fonte inválida.", "fontes": [9]},
        {"texto": "", "fontes": [1]},
        "x",
    ]
    divergencias = [
        {
            "ponto": "Número",
            "versoes": [{"fonte": 1, "diz": "10"}, {"fonte": 2, "diz": "12"}],
        },
        {
            "ponto": "Só uma",
            "versoes": [{"fonte": 1, "diz": "a"}, {"fonte": 9, "diz": "b"}],
        },
    ]
    FakeAPI(
        monkeypatch, content=answer(paragrafos=paragrafos, divergencias=divergencias)
    )
    story = story_of(2)
    text = DeepSeekWriter("k").write(story)
    assert [p.text for p in text.paragraphs] == ["Com fonte válida."]
    assert text.paragraphs[0].sources == (story.items[0].id,)
    [d] = text.divergences
    assert d.point == "Número" and [v for _, v in d.views] == ["10", "12"]


@pytest.mark.parametrize(
    "content",
    [
        "no json",
        answer(paragrafos=[{"texto": "x", "fontes": [7]}]),
        answer(titulo=""),
        json.dumps([1, 2]),
    ],
)
def test_writer_fails_without_a_supported_text(monkeypatch, content):
    from journal.adapters.deepseek import DeepSeekError, DeepSeekWriter

    FakeAPI(monkeypatch, content=content)
    with pytest.raises(DeepSeekError):
        DeepSeekWriter("k").write(story_of(2))


def test_writer_cache_avoids_a_paid_call(monkeypatch, tmp_path):
    from journal.adapters.deepseek import DeepSeekWriter

    api = FakeAPI(monkeypatch, content=answer())
    cache = LocalStorage(tmp_path)
    story = story_of(2)
    first = DeepSeekWriter("k", cache).write(story)
    second = DeepSeekWriter("k", cache, max_calls=0).write(story)
    assert first == second and len(api.requests) == 1


def test_writer_budget(monkeypatch):
    from journal.adapters.deepseek import DeepSeekError, DeepSeekWriter

    FakeAPI(monkeypatch, content=answer())
    writer = DeepSeekWriter("k", max_calls=1)
    writer.write(story_of(1))
    with pytest.raises(DeepSeekError, match="budget"):
        writer.write(story_of(2))


def test_writer_cuts_each_item_to_its_share(monkeypatch):
    from journal.adapters.deepseek import DeepSeekWriter
    from journal.domain import Story

    api = FakeAPI(monkeypatch, content=answer())
    items = (
        article("https://a.com/1", source="A", body="<p>" + "a" * 50 + "</p>"),
        article("https://b.com/2", source="B", body="<p>" + "b" * 50 + "</p>"),
    )
    DeepSeekWriter("k", max_input_chars=20).write(Story(items))
    user = api.body()["messages"][1]["content"]
    assert "a" * 10 + "\n</fonte>" in user and "a" * 11 not in user


def test_writer_drops_divergences_within_one_outlet(monkeypatch):
    from journal.adapters.deepseek import DeepSeekWriter
    from journal.domain import Story

    g1a, g1b, cnn = (
        article(f"https://x.com/{n}", source=s, title=n, body="<p>c</p>")
        for n, s in [("a", "g1"), ("b", "g1"), ("c", "CNN")]
    )
    divergencias = [
        {
            "ponto": "Mesmo veículo",
            "versoes": [{"fonte": 1, "diz": "58%"}, {"fonte": 2, "diz": "60%"}],
        },
        {
            "ponto": "Dois veículos",
            "versoes": [
                {"fonte": 1, "diz": "Alvorada"},
                {"fonte": 3, "diz": "Planalto"},
            ],
        },
    ]
    FakeAPI(monkeypatch, content=answer(divergencias=divergencias))
    text = DeepSeekWriter("k").write(Story((g1a, g1b, cnn), "Política"))
    assert [d.point for d in text.divergences] == ["Dois veículos"]


def test_prompt_carries_the_divergence_rules(monkeypatch):
    from journal.adapters.deepseek import DeepSeekWriter

    api = FakeAPI(monkeypatch, content=answer())
    DeepSeekWriter("k").write(story_of(2))
    writing = api.body()["messages"][0]["content"]
    assert "Não é divergência" in writing and "só atribua a ela" in writing
    assert "podem ser verdade ao mesmo tempo" in writing
    assert "Cubra tudo o que as fontes trazem" in writing and "ordem fluida" in writing
    assert "só aparece numa fonte, atribua a ela" in writing
    assert "diferença entre fontes publicadas em horas" in writing


def test_writer_shows_publication_time_in_the_edition_zone(monkeypatch):
    from zoneinfo import ZoneInfo

    from journal.adapters.deepseek import DeepSeekWriter

    api = FakeAPI(monkeypatch, content=answer())
    DeepSeekWriter("k", timezone=ZoneInfo("America/Sao_Paulo")).write(story_of(1))
    assert "Publicado: 31/12/2025 21:00\n" in api.body()["messages"][1]["content"]


@pytest.fixture
def fresh_compat(monkeypatch):
    monkeypatch.setattr(deepseek, "_compat", {"model": None, "no_thinking": False})


class PickyAPI(FakeAPI):
    """Answers 400 to requests naming `bad_model` or carrying `thinking`."""

    def __init__(self, monkeypatch, bad_model=None, no_thinking=False):
        super().__init__(monkeypatch)
        self.bad_model, self.no_thinking = bad_model, no_thinking

    def __call__(self, request, timeout):
        body = json.loads(request.data)
        self.requests.append(request)
        if body["model"] == self.bad_model:
            raise self._400("Model Not Exist")
        if self.no_thinking and "thinking" in body:
            raise self._400("unknown field thinking")
        return io.BytesIO(json.dumps(self.reply).encode())

    @staticmethod
    def _400(message):
        return urllib.error.HTTPError(
            "u", 400, "Bad Request", {}, io.BytesIO(message.encode())
        )


def test_unknown_model_falls_back_and_sticks(monkeypatch, fresh_compat):
    api = PickyAPI(monkeypatch, bad_model="nope")
    summarizer = DeepSeekSummarizer("k", model="nope")
    assert summarizer.warmup(paper()) == "Um resumo."
    assert summarizer.warmup(paper("https://a.com/2")) == "Um resumo."
    models = [json.loads(r.data)["model"] for r in api.requests]
    assert models == ["nope", deepseek.FALLBACK_MODEL, deepseek.FALLBACK_MODEL]


def test_rejected_thinking_field_is_dropped(monkeypatch, fresh_compat):
    api = PickyAPI(monkeypatch, no_thinking=True)
    assert DeepSeekSummarizer("k").warmup(paper()) == "Um resumo."
    assert "thinking" not in json.loads(api.requests[-1].data)


def test_other_400_is_not_retried(monkeypatch, fresh_compat):
    FakeAPI(monkeypatch, error=PickyAPI._400("bad input"))
    with pytest.raises(SummarizerError, match="400"):
        DeepSeekSummarizer("k").warmup(paper())


def test_cache_key_changes_with_model(monkeypatch, tmp_path):
    api = FakeAPI(monkeypatch)
    storage = LocalStorage(tmp_path)
    DeepSeekSummarizer("k", storage, model="a").warmup(paper())
    DeepSeekSummarizer("k", storage, model="b").warmup(paper())
    assert len(api.requests) == 2


def test_cache_key_changes_with_prompt(monkeypatch, tmp_path):
    api = FakeAPI(monkeypatch)
    storage = LocalStorage(tmp_path)
    DeepSeekSummarizer("k", storage).warmup(paper())
    monkeypatch.setattr(deepseek, "SYSTEM_PROMPT", deepseek.SYSTEM_PROMPT + " v2")
    DeepSeekSummarizer("k", storage).warmup(paper())
    assert len(api.requests) == 2


def test_batch_sends_every_article_in_one_request(monkeypatch, tmp_path):
    api = FakeAPI(monkeypatch, content=warmups("Um.", "Dois.", "Três."))
    storage = LocalStorage(tmp_path)
    items = [paper(f"https://a.com/{i}") for i in range(3)]
    got = DeepSeekSummarizer("k", storage).warmup_batch(items)
    assert got == ["Um.", "Dois.", "Três."] and len(api.requests) == 1
    body = api.body()
    assert body["messages"][1]["content"].count("<artigo n=") == 3
    assert body["max_tokens"] == 3 * deepseek.MAX_OUTPUT_TOKENS
    # each article is cached on its own: one alone is a free hit later
    again = DeepSeekSummarizer("k", storage, max_calls=0)
    assert again.warmup(items[1]) == "Dois."


def test_every_article_of_a_batch_gets_the_full_text_limit(monkeypatch):
    api = FakeAPI(monkeypatch, content=warmups("a", "b"))
    long = "x" * 50
    DeepSeekSummarizer("k", max_input_chars=20).warmup_batch(
        [paper("https://a.com/1", summary=long), paper("https://a.com/2", summary=long)]
    )
    sent = api.body()["messages"][1]["content"]
    assert sent.count("\n" + "x" * 20 + "\n</artigo>") == 2


def test_failed_request_is_not_retried_per_article(monkeypatch):
    api = FakeAPI(monkeypatch, error=urllib.error.URLError("timed out"))
    items = [paper(f"https://a.com/{i}") for i in range(3)]
    got = DeepSeekSummarizer("k").warmup_batch(items)
    assert len(api.requests) == 1  # no paid call per article after a timeout
    assert all(isinstance(r, SummarizerError) for r in got)


def test_swapped_warmups_are_dropped_and_asked_alone(monkeypatch):
    pix = paper("https://a.com/1", summary="O Banco Central lança o Pix parcelado.")
    lua = paper("https://a.com/2", summary="A missão Artemis pousa na Lua em março.")
    answers = iter(
        [
            warmups("A missão Artemis pousa na Lua.", "O Banco Central lança o Pix."),
            warmups("O Banco Central lança o Pix parcelado."),
            warmups("A missão Artemis pousa na Lua."),
        ]
    )
    api = FakeAPI(monkeypatch)
    original = api.__call__

    def reply(request, timeout):
        api.reply["choices"][0]["message"]["content"] = next(answers)
        return original(request, timeout)

    monkeypatch.setattr(deepseek.urllib.request, "urlopen", reply)
    got = DeepSeekSummarizer("k").warmup_batch([pix, lua])
    assert got == [
        "O Banco Central lança o Pix parcelado.",
        "A missão Artemis pousa na Lua.",
    ]
    assert len(api.requests) == 3  # the batch, then each alone


def test_warmup_kept_when_the_cache_cannot_be_written(monkeypatch):
    FakeAPI(monkeypatch, content=warmups("Um.", "Dois."))

    class Broken:
        def read(self, key):
            return None

        def write(self, key, data):
            raise OSError("S3 down")

    items = [paper("https://a.com/1"), paper("https://a.com/2")]
    assert DeepSeekSummarizer("k", Broken()).warmup_batch(items) == ["Um.", "Dois."]


def test_article_missing_from_the_batch_is_asked_alone(monkeypatch):
    answers = iter([warmups("Um.", ""), warmups("Dois.")])
    api = FakeAPI(monkeypatch)
    original = api.__call__

    def reply(request, timeout):
        api.reply["choices"][0]["message"]["content"] = next(answers)
        return original(request, timeout)

    monkeypatch.setattr(deepseek.urllib.request, "urlopen", reply)
    items = [paper("https://a.com/1"), paper("https://a.com/2")]
    assert DeepSeekSummarizer("k").warmup_batch(items) == ["Um.", "Dois."]
    assert api.body(-1)["messages"][1]["content"].count("<artigo n=") == 1


def test_failed_batch_falls_back_per_article_within_budget(monkeypatch):
    api = FakeAPI(monkeypatch, content="not json")
    items = [paper(f"https://a.com/{i}") for i in range(3)]
    got = DeepSeekSummarizer("k", max_calls=4).warmup_batch(items)
    # 3 sent in the batch, budget left for one retry; the others keep the error
    assert len(api.requests) == 2
    assert all(isinstance(r, SummarizerError) for r in got)


def test_budget_counts_articles_not_requests(monkeypatch):
    api = FakeAPI(monkeypatch, content=warmups("Um.", "Dois."))
    items = [paper(f"https://a.com/{i}") for i in range(3)]
    got = DeepSeekSummarizer("k", max_calls=2).warmup_batch(items)
    assert got[:2] == ["Um.", "Dois."] and "budget" in str(got[2])
    assert len(api.requests) == 1


def test_items_without_text_are_skipped_in_a_batch(monkeypatch):
    api = FakeAPI(monkeypatch)
    got = DeepSeekSummarizer("k").warmup_batch(
        [paper("https://a.com/1", summary=""), paper("https://a.com/2")]
    )
    assert got == [None, "Um resumo."] and len(api.requests) == 1


def test_prompts_share_a_fixed_prefix():
    assert deepseek.SYSTEM_PROMPT.startswith(deepseek.VOICE)
    assert deepseek.WRITE_PROMPT.startswith(deepseek.VOICE)


def test_cache_usage_is_logged(monkeypatch, caplog):
    api = FakeAPI(monkeypatch)
    api.reply["usage"] = {
        "prompt_cache_hit_tokens": 512,
        "prompt_cache_miss_tokens": 90,
        "completion_tokens": 40,
    }
    with caplog.at_level("INFO", logger="journal"):
        DeepSeekSummarizer("k").warmup(paper())
    assert "512 cached, 90 not cached, 40 written" in caplog.text
