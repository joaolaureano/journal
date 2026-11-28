from pathlib import Path

import pytest
from test_s3_storage import FakeS3

from journal import aws_lambda
from journal.adapters.s3 import S3Storage

FIXTURES = Path(__file__).parent / "fixtures"


def test_handler_builds_into_given_storage(tmp_path, monkeypatch):
    config = tmp_path / "journal.toml"
    config.write_text(
        '[[sources]]\ntype = "rss"\nname = "F"\n'
        f'url = "{(FIXTURES / "feed.xml").as_uri()}"\n'
        '[publisher]\ntype = "static-site"\n'
    )
    monkeypatch.setenv("JOURNAL_CONFIG", str(config))
    s3 = FakeS3()
    result = aws_lambda.handler({}, None, storage=S3Storage("b", client=s3))
    assert result["published"] > 0 and result["source_errors"] == []
    assert ("b", "index.html") in s3.objects
    assert not (tmp_path / "dist").exists()


class FakeSSM:
    def __init__(self, value=None):
        self.value = value
        self.asked = []

    def get_parameter(self, Name, WithDecryption):
        self.asked.append((Name, WithDecryption))
        if self.value is None:
            raise RuntimeError("ParameterNotFound")
        return {"Parameter": {"Value": self.value}}


def test_key_read_from_ssm(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")  # restores the original at teardown
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    monkeypatch.setenv("JOURNAL_DEEPSEEK_KEY_PARAMETER", "/journal/deepseek-api-key")
    ssm = FakeSSM("secret")
    aws_lambda._load_deepseek_key(ssm)
    assert ssm.asked == [("/journal/deepseek-api-key", True)]
    assert aws_lambda.os.environ["DEEPSEEK_API_KEY"] == "secret"


def test_unreadable_key_only_logs(monkeypatch, caplog):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("JOURNAL_DEEPSEEK_KEY_PARAMETER", "/journal/deepseek-api-key")
    aws_lambda._load_deepseek_key(FakeSSM())
    assert "DEEPSEEK_API_KEY" not in aws_lambda.os.environ
    assert "ParameterNotFound" in caplog.text


class NoSSM:
    def get_parameter(self, **_):
        raise AssertionError("a collection must not read the DeepSeek key")


def test_collect_event_fills_the_pool_without_the_key(tmp_path, monkeypatch):
    from test_cli import write_feed

    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("JOURNAL_DEEPSEEK_KEY_PARAMETER", "/journal/deepseek-api-key")
    url = write_feed(tmp_path / "feed.xml", ("early", 2))
    config = tmp_path / "journal.toml"
    config.write_text(
        f'[[sources]]\ntype = "rss"\nname = "F"\nurl = "{url}"\n'
        '[publisher]\ntype = "static-site"\n[summarizer]\n[pool]\n'
    )
    monkeypatch.setenv("JOURNAL_CONFIG", str(config))
    s3 = FakeS3()
    storage = S3Storage("b", client=s3)
    result = aws_lambda.handler(
        {"action": "collect"}, None, storage=storage, ssm=NoSSM()
    )
    assert result == {"collected": 1, "sources": 1, "source_errors": []}
    keys = {key for _, key in s3.objects}
    assert len(keys) == 1 and next(iter(keys)).startswith("pool/")


def test_other_events_still_build(tmp_path, monkeypatch):
    config = tmp_path / "journal.toml"
    config.write_text(
        '[[sources]]\ntype = "rss"\nname = "F"\n'
        f'url = "{(FIXTURES / "feed.xml").as_uri()}"\n'
        '[publisher]\ntype = "static-site"\n'
    )
    monkeypatch.setenv("JOURNAL_CONFIG", str(config))
    s3 = FakeS3()
    result = aws_lambda.handler(
        {"action": "other"}, None, storage=S3Storage("b", client=s3)
    )
    assert result["published"] > 0 and ("b", "index.html") in s3.objects


def test_build_gets_the_lambda_clock(tmp_path, monkeypatch):
    seen = {}

    def fake_run(config, remaining=None):
        seen["left"] = remaining()
        raise RuntimeError("stop here")

    class Context:
        def get_remaining_time_in_millis(self):
            return 123_000

    monkeypatch.setattr(aws_lambda, "run", fake_run)
    monkeypatch.setattr(aws_lambda, "_load_deepseek_key", lambda ssm: None)
    config = tmp_path / "journal.toml"
    config.write_text(
        '[[sources]]\ntype = "rss"\nname = "F"\nurl = "https://a.com/f"\n'
        '[publisher]\ntype = "static-site"\n'
    )
    monkeypatch.setenv("JOURNAL_CONFIG", str(config))
    with pytest.raises(RuntimeError):
        aws_lambda.handler({}, Context(), storage=None)
    assert seen["left"] == 123.0
