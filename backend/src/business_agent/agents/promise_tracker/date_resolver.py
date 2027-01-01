"""Deterministic relative-date resolution using the user's configured timezone."""

import calendar
import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_WEEKDAYS: dict[str, int] = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

_MONTHS: dict[str, int] = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_IN_N_UNITS_RE = re.compile(r"\bin\s+(\d+)\s+(day|days|week|weeks)\b")
_WEEKDAY_RE = re.compile(r"\b(?:(this|next)\s+)?(" + "|".join(_WEEKDAYS.keys()) + r")\b")
_MONTH_DAY_RE = re.compile(r"\b(" + "|".join(_MONTHS.keys()) + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b")
_DAY_MONTH_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(_MONTHS.keys()) + r")\b")
_EXPLICIT_TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b")


def _resolve_time_of_day(text: str) -> time:
    explicit = _EXPLICIT_TIME_RE.search(text)
    if explicit:
        hour = int(explicit.group(1))
        minute = int(explicit.group(2) or 0)
        meridiem = explicit.group(3)
        if meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)

    if "morning" in text:
        return time(9, 0)
    if re.search(r"\b(noon|midday)\b", text):
        return time(12, 0)
    if "afternoon" in text:
        return time(14, 0)
    if "evening" in text or "tonight" in text:
        return time(18, 0)
    if "eod" in text or "end of day" in text or "end-of-day" in text:
        return time(17, 0)
    return time(17, 0)


def resolve_due_date(
    due_text: str | None,
    *,
    reference_time: datetime,
    user_timezone: str,
) -> datetime | None:
    """Resolve a raw due-date phrase into a timezone-aware datetime in user_timezone."""
    if not due_text or not due_text.strip():
        return None

    try:
        tz = ZoneInfo(user_timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {user_timezone}") from exc

    local_ref = (
        reference_time.replace(tzinfo=tz)
        if reference_time.tzinfo is None
        else reference_time.astimezone(tz)
    )
    cleaned = due_text.strip().lower()
    target_time = _resolve_time_of_day(cleaned)
    base_date = local_ref.date()

    # 1. Explicit ISO YYYY-MM-DD
    iso_match = _ISO_DATE_RE.search(cleaned)
    if iso_match:
        year, month, day = (
            int(iso_match.group(1)),
            int(iso_match.group(2)),
            int(iso_match.group(3)),
        )
        return datetime.combine(base_date.replace(year=year, month=month, day=day), target_time, tz)

    # 2. "in N days/weeks"
    in_match = _IN_N_UNITS_RE.search(cleaned)
    if in_match:
        qty = int(in_match.group(1))
        unit = in_match.group(2)
        delta_days = qty * 7 if unit.startswith("week") else qty
        return datetime.combine(base_date + timedelta(days=delta_days), target_time, tz)

    # 3. Relative day keywords
    if "today" in cleaned or "tonight" in cleaned or cleaned in {"eod", "end of day"}:
        return datetime.combine(base_date, target_time, tz)

    if "tomorrow" in cleaned:
        return datetime.combine(base_date + timedelta(days=1), target_time, tz)

    if "end of month" in cleaned or "end of the month" in cleaned:
        last_day = calendar.monthrange(base_date.year, base_date.month)[1]
        return datetime.combine(base_date.replace(day=last_day), target_time, tz)

    if "end of week" in cleaned or "end of the week" in cleaned:
        days_to_fri = (4 - base_date.weekday()) % 7
        return datetime.combine(base_date + timedelta(days=days_to_fri), target_time, tz)

    if "next week" in cleaned and not _WEEKDAY_RE.search(cleaned):
        days_to_next_mon = (7 - base_date.weekday()) or 7
        return datetime.combine(base_date + timedelta(days=days_to_next_mon), target_time, tz)

    # 4. Weekday ("Friday", "this Friday", "next Monday")
    wd_match = _WEEKDAY_RE.search(cleaned)
    if wd_match:
        modifier = wd_match.group(1)
        target_wd = _WEEKDAYS[wd_match.group(2)]
        days_ahead = (target_wd - base_date.weekday()) % 7
        if days_ahead == 0 and modifier != "this":
            days_ahead = 7
        return datetime.combine(base_date + timedelta(days=days_ahead), target_time, tz)

    # 5. Month + Day ("Jan 15", "15 January")
    md_match = _MONTH_DAY_RE.search(cleaned)
    dm_match = _DAY_MONTH_RE.search(cleaned)
    if md_match or dm_match:
        if md_match:
            month = _MONTHS[md_match.group(1)]
            day = int(md_match.group(2))
        else:
            assert dm_match is not None
            day = int(dm_match.group(1))
            month = _MONTHS[dm_match.group(2)]
        year = base_date.year
        candidate_date = base_date.replace(year=year, month=month, day=day)
        if candidate_date < base_date:
            candidate_date = candidate_date.replace(year=year + 1)
        return datetime.combine(candidate_date, target_time, tz)

    return None
