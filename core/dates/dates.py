import calendar
import datetime as dt
import locale
import re
from collections.abc import Callable

from talon import Context, Module, actions, app, settings

from ..numbers.numbers import get_spoken_form_under_one_hundred, parse_number
from ..numbers.ordinals import ordinal_days

mod = Module()

# Date format using standard (1989 C standard) format codes, e.g. "%Y-%m-%d" for ISO,
# "%m/%d/%Y" for US or "%d/%m/%Y" for UK. "%x" is replaced on startup with the
# date format of the operating system's locale, see `_on_ready`.
# https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes
mod.setting(
    "dates_format",
    type=str,
    default="%x",
    desc="Format for inserted numeric dates (strftime format codes)",
)
mod.list("dates_month", desc="Month names, mapped to month numbers (1-12)")
mod.list(
    "dates_day_ordinal", desc="Days of the month spoken as ordinal numbers (1st-31st)"
)
mod.list("dates_day", desc="Days of the month spoken as cardinal numbers (1-31)")
mod.list(
    "dates_relative",
    desc='Dates relative to today, mapped to "days months years" offsets or a named relative date',
)
mod.list(
    "dates_relative_weekday",
    desc="Directions for a weekday relative to today, mapped to a named relative weekday",
)
mod.list("dates_weekday", desc="Weekday names, mapped to weekday numbers (Monday is 0)")

ctx = Context()
ctx.lists["user.dates_day_ordinal"] = ordinal_days
ctx.lists["user.dates_day"] = get_spoken_form_under_one_hundred(
    1,
    31,
    include_default_variant_for_single_digits=True,
)


def _date_from_capture(m) -> dt.date:
    """Builds a date from a capture containing <user.dates_month_day> [<user.dates_year>]"""
    month, day = m.dates_month_day
    year = m.dates_year if hasattr(m, "dates_year") else dt.date.today().year
    try:
        return dt.date(year, month, day)
    except ValueError:
        actions.app.notify("Invalid date spoken")
        raise


def _spoken_number_rule(
    start: int,
    end: int,
    include_oh_variant_for_single_digits: bool = False,
    include_default_variant_for_single_digits: bool = False,
) -> str:
    """A rule matching the spoken forms of the numbers in [start, end]"""
    spoken_forms = get_spoken_form_under_one_hundred(
        start,
        end,
        include_oh_variant_for_single_digits=include_oh_variant_for_single_digits,
        include_default_variant_for_single_digits=include_default_variant_for_single_digits,
    )
    return f"({' | '.join(spoken_forms)})"


# A year spoken as two pairs of digits ("nineteen ninety two", "twenty oh five",
# "nineteen hundred") or with thousands ("two thousand [and] five").
# The words are converted to a number by the numbers module's `parse_number`.
_year_digit = _spoken_number_rule(1, 9, include_default_variant_for_single_digits=True)
_year_two_digits = _spoken_number_rule(1, 99, include_oh_variant_for_single_digits=True)
_year_century = _spoken_number_rule(10, 99)


@mod.capture(
    rule=" | ".join(
        [
            f"{_year_century} ({_year_two_digits} | hundred)",
            f"{_year_digit} thousand [[and] ({_year_two_digits} | {_year_digit})]",
        ]
    )
)
def dates_year(m) -> int:
    """A year as commonly spoken; must be in the range [1000-9999]"""
    return int(parse_number(list(m)))


@mod.capture(rule="{user.dates_month} {user.dates_day_ordinal}")
def dates_month_day(m) -> tuple[int, int]:
    """A month and day of the month, as python calendar numbers"""
    return int(m.dates_month), int(m.dates_day_ordinal)


@mod.capture(rule="{user.dates_month} <user.dates_year>")
def dates_month_year(m) -> str:
    """A month and year written out, e.g. January 2026"""
    return f"{calendar.month_name[int(m.dates_month)]} {m.dates_year}"


@mod.capture(rule="date <user.dates_month_day> [<user.dates_year>]")
def date(m) -> str:
    """A date formatted with the user.dates_format setting, e.g. 11/5/2026"""
    return actions.user.dates_format(_date_from_capture(m))


def _offset_date(today: dt.date, days: int, months: int, years: int) -> dt.date:
    """Today moved by years, months and days. If the target month is shorter, the
    day is clamped to the end of that month."""
    year, month_index = divmod(today.month - 1 + months, 12)
    month = month_index + 1
    day = min(today.day, calendar.monthrange(year, month)[1])
    return dt.date(year, month, day) + dt.timedelta(days=days)


def _next_weekday(today: dt.date, weekday: int) -> dt.date:
    """The next occurrence of a weekday (Monday is 0) after today"""
    return today + dt.timedelta(days=(weekday - today.weekday() - 1) % 7 + 1)


def _previous_weekday(today: dt.date, weekday: int) -> dt.date:
    """The most recent occurrence of a weekday (Monday is 0) before today"""
    return today - dt.timedelta(days=(today.weekday() - weekday - 1) % 7 + 1)


# Named values for user.dates_relative and user.dates_relative_weekday
_relative_dates: dict[str, Callable[[dt.date], dt.date]] = {
    "firstOfMonth": lambda today: today.replace(day=1),
    "lastOfMonth": lambda today: today.replace(
        day=calendar.monthrange(today.year, today.month)[1]
    ),
}
_relative_weekdays: dict[str, Callable[[dt.date, int], dt.date]] = {
    "nextWeekday": _next_weekday,
    "previousWeekday": _previous_weekday,
}
_offset_pattern = re.compile(r"-?\d+ -?\d+ -?\d+")


def _resolve_relative(relative: str) -> dt.date:
    """The date for a user.dates_relative value: either "days months years"
    offsets from today, or the name of a relative date such as firstOfMonth"""
    today = dt.date.today()
    if _offset_pattern.fullmatch(relative):
        days, months, years = map(int, relative.split())
        return _offset_date(today, days, months, years)
    if relative not in _relative_dates:
        raise ValueError(f"Unknown relative date: {relative}")
    return _relative_dates[relative](today)


def _resolve_relative_weekday(relative_weekday: str, weekday: int) -> dt.date:
    """The date for a user.dates_relative_weekday value, such as nextWeekday,
    and a weekday (Monday is 0)"""
    if relative_weekday not in _relative_weekdays:
        raise ValueError(f"Unknown relative weekday: {relative_weekday}")
    return _relative_weekdays[relative_weekday](dt.date.today(), weekday)


@mod.capture(
    rule="date ({user.dates_relative} | {user.dates_relative_weekday} {user.dates_weekday})"
)
def dates_relative(m) -> str:
    """A date relative to today, formatted with the user.dates_format setting"""
    if hasattr(m, "dates_relative"):
        date = _resolve_relative(m.dates_relative)
    else:
        date = _resolve_relative_weekday(m.dates_relative_weekday, int(m.dates_weekday))
    return actions.user.dates_format(date)


@mod.capture(rule="<user.dates_month_day> [<user.dates_year>]")
def dates_written(m) -> str:
    """A date written out 'formally', e.g. November 5th, 2026"""
    date = _date_from_capture(m)
    suffix = actions.user.ordinals_suffix(date.day)
    result = f"{calendar.month_name[date.month]} {date.day}{suffix}"
    if hasattr(m, "dates_year"):
        result += f", {date.year}"
    return result


@mod.capture(rule="<user.date> | <user.dates_written> | <user.dates_month_year>")
def dates_prose(m) -> str:
    """A date for prose. Exclude relative date commands."""
    return m[0]


@mod.action_class
class Actions:
    def time_format(fmt: str = None) -> str:
        """Return the current time, formatted.
        fmt: strftime()-style format string, defaults to ISO format."""
        now = dt.datetime.now()
        if fmt is None:
            return now.isoformat()
        return now.strftime(fmt)

    def time_format_utc(fmt: str = None) -> str:
        """Return the current UTC time, formatted.
        fmt: strftime()-style format string, defaults to ISO format."""
        now = dt.datetime.utcnow()
        if fmt is None:
            return now.isoformat()
        return now.strftime(fmt)

    def dates_format(date: dt.date) -> str:
        """Format a date with the user.dates_format setting"""
        return date.strftime(settings.get("user.dates_format"))

    def dates_relative(days: int, months: int, years: int) -> str:
        """Today's date moved by the given number of days, months and years, formatted
        with the user.dates_format setting. If the target month is shorter, the day is
        clamped to the end of that month."""
        date = _offset_date(dt.date.today(), days, months, years)
        return actions.user.dates_format(date)


# Windows has no locale.nl_langinfo, so the locale's date format is recovered by
# formatting a sample date and mapping each number back to its format code.
_SAMPLE_CODES = {
    "1999": "%Y",
    "99": "%y",
    "02": "%m",
    "2": "%#m",
    "03": "%d",
    "3": "%#d",
}


def _format_from_sample(sample: str) -> str | None:
    result = []
    for token in re.split(r"(\d+)", sample):
        if token.isdigit():
            if token not in _SAMPLE_CODES:
                return None
            result.append(_SAMPLE_CODES[token])
        else:
            result.append(token.replace("%", "%%"))
    return "".join(result)


def _locale_date_format() -> str | None:
    """The date format of the operating system's locale, or None if unavailable"""
    previous = locale.setlocale(locale.LC_TIME)
    try:
        locale.setlocale(locale.LC_TIME, "")
        if hasattr(locale, "nl_langinfo"):
            return locale.nl_langinfo(locale.D_FMT)

        sample = dt.date(1999, 2, 3)
        return _format_from_sample(sample.strftime("%x"))
    except locale.Error:
        return None
    finally:
        locale.setlocale(locale.LC_TIME, previous)


def _on_ready():
    if settings.get("user.dates_format") != "%x":
        return

    date_format = _locale_date_format()
    if date_format:
        ctx.settings = {"user.dates_format": date_format}


app.register("ready", _on_ready)
