from datetime import date, datetime, timedelta, timezone

from hypothesis import given
from hypothesis import strategies as st

from senti import clock

UTC = timezone.utc


def at(*a):
    return datetime(*a, tzinfo=UTC)


def test_rules():
    seen = at(2026, 1, 10, 12)
    assert clock.availability(at(2026, 1, 10, 9), "minute", seen) == (seen, "live")
    assert clock.availability(at(2025, 3, 1, 9), "minute", seen) == (at(2025, 3, 1, 9, 30), "recovered")
    assert clock.availability(at(2025, 3, 1), "day", seen) == (at(2025, 3, 1, 22, 59, 59), "date_only")
    assert clock.availability(None, "unknown", seen) == (None, "unusable")
    assert clock.availability(at(2027, 1, 1, 9), "minute", seen)[0] is None


def test_cutoffs_follow_dst():
    assert clock.cutoff("equity", date(2026, 3, 27)) == at(2026, 3, 27, 7, 30)
    assert clock.cutoff("equity", date(2026, 3, 30)) == at(2026, 3, 30, 6, 30)
    assert clock.cutoff("power", date(2026, 10, 26)) == at(2026, 10, 25, 10, 30)


@given(st.datetimes(datetime(2025, 1, 1), datetime(2026, 12, 1), timezones=st.just(UTC)),
       st.integers(0, 500))
def test_never_available_before_publication(published, delay):
    available, _ = clock.availability(published, clock.precision(published), published + timedelta(days=delay))
    assert available >= published
