"""Cuando pudo conocerse cada noticia y que cortes aplican. Todo en UTC."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
MARGIN = timedelta(minutes=30)
LIVE = timedelta(hours=24)


def precision(published):
    if published is None:
        return "unknown"
    midnight = (published.astimezone(timezone.utc).time() == time(0)
                or published.astimezone(MADRID).time() == time(0))
    return "day" if midnight else "minute"


def availability(published, kind, first_seen):
    """(available_at, calidad). available_at es None si la fecha no es fiable."""
    if published is None or published - first_seen > timedelta(hours=1):
        return None, "unusable"
    if kind == "minute" and first_seen - published < LIVE:
        return first_seen.astimezone(timezone.utc), "live"
    if kind == "minute":
        return (published + MARGIN).astimezone(timezone.utc), "recovered"
    if kind == "day":
        end = datetime.combine(published.astimezone(MADRID).date(), time(23, 59, 59), MADRID)
        return end.astimezone(timezone.utc), "date_only"
    return None, "unusable"


def cutoff(market, day: date):
    """Bolsa: 08:30 del dia de sesion. Electricidad: 11:30 del dia previo a la entrega."""
    if market == "equity":
        local = datetime.combine(day, time(8, 30), MADRID)
    else:
        local = datetime.combine(day - timedelta(days=1), time(11, 30), MADRID)
    return local.astimezone(timezone.utc)
