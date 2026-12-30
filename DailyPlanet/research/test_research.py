from datetime import date

import numpy as np

from research import collect, timeline


def test_whole_word_and_case():
    rx = collect.pattern(["Meta"])
    assert collect.relevance("Meta compra una startup", "", rx) == 2
    assert collect.relevance("La meta del Gobierno", "", rx) == 0
    assert collect.relevance("Metaverso en auge", "", rx) == 0


def test_passing_mention_is_discarded():
    rx = collect.pattern(["Endesa"])
    assert collect.relevance("Sector", "Endesa y otras.", rx) == 0
    assert collect.relevance("Sector", "Endesa sube. Endesa invierte.", rx) == 1


def test_month_windows_cross_year():
    got = list(collect.month_windows(date(2025, 12, 15), date(2026, 1, 10)))
    assert got == [(date(2025, 12, 15), date(2025, 12, 31)), (date(2026, 1, 1), date(2026, 1, 10))]


def test_cluster_needs_similarity_and_time():
    def item(day):
        return {"date": date(2026, 1, day), "source": str(day), "score": 2}
    v = np.array([1.0, 0.0])
    events = timeline.cluster([item(1), item(2), item(20), item(3)],
                              [v, v, v, np.array([0.0, 1.0])])
    assert sorted(len(e["items"]) for e in events) == [1, 1, 2]
