import json
from datetime import date, datetime, timedelta, timezone

import httpx
import numpy as np
import pytest

from senti import clock, config, ingest
from senti.domain import NewsDoc, ScoreResult
from senti.features import sets
from senti.scoring import llm, queue
from senti.sources.news import to_array
from senti.store import db

UTC = timezone.utc
TARGETS = config.targets()
IBE = next(t for t in TARGETS if t.id == "IBE")


class FakeSource:
    def __init__(self, docs):
        self.docs = docs

    def iter_with_vectors(self, since):
        yield from self.docs


def doc(i, when, title="Iberdrola gana mas", vector=None):
    return (NewsDoc(doc_id=str(i), source="x", title=title, body="", lang="es", published_at=when,
                    published_precision="minute", first_seen_at=datetime(2026, 12, 1, tzinfo=UTC),
                    content_hash="h"), vector)


class Fixed:
    scorer_id, tasks, langs = "fixed", ("company",), ("es",)
    info = {"model": "m", "revision": "", "quant": "", "prompt_hash": ""}

    def __init__(self, status="ok", stop_after=None):
        self.status, self.stop_after, self.calls = status, stop_after, 0

    def score(self, items):
        self.calls += 1
        if self.stop_after and self.calls > self.stop_after:
            raise KeyboardInterrupt
        return [ScoreResult(doc_id=i.doc_id, target_id=i.target_id, status=self.status,
                            direction=1 if self.status == "ok" else None) for i in items]


@pytest.fixture
def conn(tmp_path):
    return db.connect(tmp_path / "s.db")


def load(conn, docs):
    ingest.ingest_news(conn, FakeSource(docs), TARGETS, None)


def test_later_news_do_not_change_features(conn):
    cut = clock.cutoff("equity", date(2026, 3, 10))
    load(conn, [doc(1, cut - timedelta(hours=3))])
    before = sets.Features(conn, "L", "fixed").build(IBE, cut)
    load(conn, [doc(1, cut - timedelta(hours=3)), doc(2, cut - timedelta(minutes=10))])  # +30 min
    queue.run(conn, Fixed(), TARGETS)
    after = sets.Features(conn, "M", "fixed").build(IBE, cut)
    assert after == {k: before[k] for k in after}
    assert after["total_24h"] == pytest.approx(np.log(2))


def test_repeated_news_count_once_as_unique(conn):
    cut = clock.cutoff("equity", date(2026, 3, 10))
    v = np.ones(3, dtype=np.float32)
    load(conn, [doc(1, cut - timedelta(hours=5), vector=v), doc(2, cut - timedelta(hours=4), vector=v)])
    got = sets.Features(conn, "M").build(IBE, cut)
    assert (got["unique_24h"], got["total_24h"]) == pytest.approx((np.log(2), np.log(3)))


def test_queue_resumes_without_duplicates(conn):
    load(conn, [doc(i, datetime(2026, 3, 1, 10, i, tzinfo=UTC)) for i in range(6)])
    with pytest.raises(KeyboardInterrupt):
        queue.run(conn, Fixed(stop_after=1), TARGETS, batch=2)
    assert queue.run(conn, Fixed(), TARGETS, batch=2) == (4, 0)
    assert conn.execute("SELECT count(*), count(DISTINCT doc_id) FROM score").fetchone() == (6, 6)


def test_two_failures_stay_failed_and_are_counted(conn):
    cut = clock.cutoff("equity", date(2026, 3, 10))
    load(conn, [doc(1, cut - timedelta(hours=3))])
    for _ in range(3):
        queue.run(conn, Fixed("failed"), TARGETS)
    assert conn.execute("SELECT status, attempts, direction FROM score").fetchone() == ("failed", 2, None)
    assert sets.Features(conn, "L", "fixed").build(IBE, cut)["failed_24h"] > 0


def test_llm_bad_answer_fails_and_dead_server_stops():
    item = queue.ScoreRequest(doc_id="1", target_id="IBE", target_name="Iberdrola", task="company", text="x")

    def answer(content):
        return httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": [{"message": {
            "content": content}}]}))

    good = llm.LLMScorer("http://x", "m", transport=answer(json.dumps(
        {"direction": -1, "relevance": 2, "event": "regulacion"}))).score([item])[0]
    assert (good.status, good.direction) == ("ok", -1)
    assert llm.LLMScorer("http://x", "m", transport=answer("no json")).score([item])[0].status == "failed"

    def down(request):
        raise httpx.ConnectError("caido")

    with pytest.raises(httpx.ConnectError):
        llm.LLMScorer("http://x", "m", transport=httpx.MockTransport(down)).score([item])


def test_backup_can_be_restored(conn, tmp_path):
    load(conn, [doc(1, datetime(2026, 3, 1, 10, tzinfo=UTC))])
    db.backup(tmp_path / "s.db", tmp_path / "copy" / "s.db")
    assert db.connect(tmp_path / "copy" / "s.db").execute("SELECT count(*) FROM doc").fetchone()[0] == 1


def test_pgvector_values_become_arrays():
    from pgvector import Vector

    assert to_array(Vector([1.0, 2.0])).tolist() == [1.0, 2.0]
    assert to_array(np.ones(2)).dtype == np.float32
