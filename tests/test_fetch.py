import threading

from fakes import FakeSource, article

from journal.app.fetch import fetch_all
from journal.ports import SourceError


class Buggy:
    name = "buggy"

    def fetch(self):
        raise ValueError("boom")


class Down:
    name = "down"

    def fetch(self):
        raise SourceError("feed down")


def test_results_keep_source_order_and_isolate_failures():
    ok = FakeSource([article("https://a.com/1")])
    got = fetch_all([ok, Buggy(), Down()])
    assert [a.url for a in got[0]] == ["https://a.com/1"]
    assert isinstance(got[1], SourceError) and "buggy" in str(got[1])
    assert isinstance(got[2], SourceError) and "feed down" in str(got[2])


def test_sources_are_read_in_parallel():
    barrier = threading.Barrier(3, timeout=5)

    class Waiting:
        name = "w"

        def fetch(self):
            barrier.wait()  # deadlocks (BrokenBarrierError) if run one by one
            return []

    assert fetch_all([Waiting(), Waiting(), Waiting()]) == [[], [], []]


def test_no_sources():
    assert fetch_all([]) == []
