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


def test_noise_keeps_events():
    for title in ["Better Energy Play: NextEra vs. Constellation Energy",
                  "Is Constellation Energy Stock Underperforming the Dow?",
                  "Bernstein Adjusts Price Target on Constellation Energy to $293 From $296",
                  "What Moved Constellation Energy Stock?",
                  "Nasdaq-100 Inside the Index: Constellation Energy (CEG)",
                  "Earnings Preview: What To Expect From Constellation Energy's Report",
                  "How Investors May Respond To Constellation Energy Stock After Upgrades",
                  "History Suggests a $5,000 Investment Now Will Be Worth This Much by 2028."]:
        assert timeline.is_noise(title), title
    for title in ["Constellation Energy Stock Jumps on 20-Year Power Deal With Google",
                  "Constellation Energy Corporation Declares Dividend",
                  "Shell and Constellation Energy Strike a $715 Million Power Deal",
                  "Endesa sufre un ciberataque"]:
        assert not timeline.is_noise(title), title


def test_merge_needs_shared_name():
    def event(day, title, vector):
        d = date(2026, 1, day)
        return {"seed": np.array(vector), "last": d,
                "items": [{"date": d, "title": title, "source": title, "score": 2}]}
    events = [event(1, "Acme signs deal with Google", [1.0, 0.0]),
              event(2, "Acme firma un acuerdo con Google", [0.6, 0.8]),
              event(2, "Acme nombra director", [0.6, 0.8])]
    merged = timeline.merge(events, ["Acme"])
    assert [len(e["items"]) for e in merged] == [2, 1]


def test_report_has_highlights():
    def item(source):
        return {"date": date(2026, 1, 5), "title": "Acme buys Beta", "source": source,
                "url": "u", "text": "", "score": 2}
    items = [item("a"), item("b"), item("c")]
    text = timeline.report("Acme", date(2026, 1, 1), date(2026, 1, 31), items,
                           [{"items": items}], "Acme")
    assert "## Hitos del periodo\n\n- **2026-01-05** · Acme buys Beta (3 medios)" in text
