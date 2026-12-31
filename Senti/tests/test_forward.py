import random
from datetime import datetime, timedelta, timezone

import pytest

from senti.events import forward

NOW = datetime(2027, 1, 5, 7, tzinfo=timezone.utc)
ACME = {"ticker": "AC", "name": "Acme", "sector": "x"}


def item(title, hours=2):
    return {"title": title, "source": "s", "published": (NOW - timedelta(hours=hours)).isoformat()}


def test_pick_skips_old_and_repeated_headlines():
    rng = random.Random(0)
    assert forward.pick(ACME, [item("Acme CEO steps down", 80)], [], NOW, rng) is None
    assert forward.pick(ACME, [item("Acme CEO steps down")], ["Acme CEO to step down"], NOW, rng) is None
    assert forward.pick(ACME, [item("Acme CEO steps down")], [], NOW, rng)["ticker"] == "AC"


def test_merge_requires_complete_and_valid_scores():
    events = [{"id": "a"}, {"id": "b"}]
    good = {"about": True, "direction": -1, "importance": 2, "surprise": 1}
    with pytest.raises(ValueError):
        forward.merge(events, [good | {"id": "a"}], set(), "m", "t")
    with pytest.raises(ValueError):
        forward.merge(events[:1], [good | {"id": "a", "importance": 7}], set(), "m", "t")
    assert [e["id"] for e in forward.merge(events, [good | {"id": "b"}], {"a"}, "m", "t")] == ["b"]
