"""Office hours and holidays: is the office open, and when will it next open?"""
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    from backports.zoneinfo import ZoneInfo  # type: ignore

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _parse(hhmm: str) -> Tuple[int, int]:
    h, m = hhmm.split(":")
    return int(h), int(m)


def _tz(name: str):
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("UTC")


def _holiday_dates(holidays: List[Dict]) -> Dict[date, str]:
    return {h["date"]: h.get("name", "") for h in holidays}


def local_now(tz_name: str, now: Optional[datetime] = None) -> datetime:
    tz = _tz(tz_name)
    if now is None:
        return datetime.now(tz)
    if now.tzinfo is None:
        now = now.replace(tzinfo=ZoneInfo("UTC"))
    return now.astimezone(tz)


def is_office_open(tz_name: str, office_hours: Dict, holidays: List[Dict], now: Optional[datetime] = None) -> bool:
    local = local_now(tz_name, now)
    if local.date() in _holiday_dates(holidays):
        return False
    for start, end in office_hours.get(DAY_KEYS[local.weekday()], []):
        sh, sm = _parse(start)
        eh, em = _parse(end)
        start_dt = local.replace(hour=sh, minute=sm, second=0, microsecond=0)
        end_dt = local.replace(hour=eh, minute=em, second=0, microsecond=0)
        if start_dt <= local < end_dt:
            return True
    return False


def next_opening(tz_name: str, office_hours: Dict, holidays: List[Dict], now: Optional[datetime] = None) -> Optional[datetime]:
    local = local_now(tz_name, now)
    holiday_set = _holiday_dates(holidays)
    for offset in range(0, 30):
        day = (local + timedelta(days=offset)).date()
        if day in holiday_set:
            continue
        slots = sorted(office_hours.get(DAY_KEYS[day.weekday()], []), key=lambda s: s[0])
        for start, _end in slots:
            sh, sm = _parse(start)
            candidate = datetime(day.year, day.month, day.day, sh, sm, tzinfo=local.tzinfo)
            if candidate > local:
                return candidate
    return None


def describe_opening(opening: Optional[datetime], now: Optional[datetime] = None) -> str:
    """Human text like 'today at 8:00 AM', 'tomorrow at 8:00 AM', 'Monday 12 Dec at 8:00 AM'."""
    if opening is None:
        return "as soon as possible"
    ref = now.astimezone(opening.tzinfo) if now else datetime.now(opening.tzinfo)
    time_txt = opening.strftime("%I:%M %p").lstrip("0")
    delta_days = (opening.date() - ref.date()).days
    if delta_days == 0:
        return f"today at {time_txt}"
    if delta_days == 1:
        return f"tomorrow at {time_txt}"
    return f"{opening.strftime('%A')} {opening.day} {opening.strftime('%b')} at {time_txt}"
