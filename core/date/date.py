import calendar
import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass

from talon import Context, Module, actions, settings

from ..numbers.numbers import get_spoken_form_under_one_hundred, parse_number
from ..numbers.ordinals import ordinal_days

mod = Module()

# Date format using standard (1989 C standard) format codes, e.g. "%m/%d/%Y" for US,
# "%Y-%m-%d" for ISO or "%d/%m/%Y" for UK.
# https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes
mod.setting(
    "date_format",
    type=str,
    default="%m/%d/%Y",
    desc="Format for inserted numeric dates (strftime format codes)",
)

mod.list("day", desc="Days of the month spoken as cardinal numbers (1-31)")
mod.list("day_ordinal", desc="Days of the month spoken as ordinal numbers (1st-31st)")
mod.list("month", desc="Month names, mapped to month numbers (1-12)")

mod.list(
    "weekday",
    desc="Weekday names, mapped to python's weekday numbers (Monday is 0)",
)
mod.list(
    "date_relative",
    desc='Dates relative to today, e.g. "tomorrow" or "next week"',
)
mod.list(
    "date_relative_weekday",
    desc='Words such as "next" or "last" that pick a weekday after or before today, e.g. "date next monday"',
)

ctx = Context()
ctx.lists["user.day_ordinal"] = ordinal_days
ctx.lists["user.day"] = get_spoken_form_under_one_hundred(
    1,
    31,
    include_default_variant_for_single_digits=True,
)


@dataclass(frozen=True)
class PartialDate:
    # python calendar month index, 1-12 (January is 1)
    month: int
    # day of the month, 1-31. Unvalidated.
    day: int


# "days months years" offsets, e.g. "7 0 0", tolerating extra whitespace and +/- signs
_date_offset_pattern = re.compile(r"\s*([+-]?\d+)\s+([+-]?\d+)\s+([+-]?\d+)\s*")


def date_from_capture(m) -> dt.date:
    """Builds a date from a capture containing <user.date_month_day> [<user.year>]"""
    partial_date: PartialDate = m.date_month_day
    month, day = partial_date.month, partial_date.day
    year_parsed = m.year if hasattr(m, "year") else dt.date.today().year
    try:
        return dt.date(year_parsed, month, day)
    except ValueError:
        actions.app.notify(f"Invalid date spoken: {year_parsed}-{month:02}-{day:02}")
        raise


def _next_weekday(today: dt.date, weekday: int) -> dt.date:
    """The next occurrence of a weekday (Monday is 0) after today"""
    return today + dt.timedelta(days=(weekday - today.weekday() - 1) % 7 + 1)


def _previous_weekday(today: dt.date, weekday: int) -> dt.date:
    """The most recent occurrence of a weekday (Monday is 0) before today"""
    return today - dt.timedelta(days=(today.weekday() - weekday - 1) % 7 + 1)


def _offset_date(start_date: dt.date, days: int, months: int, years: int) -> dt.date:
    """start_date moved by years, months and days. If the target month is shorter, the
    day is clamped to the end of that month."""
    new_year, month_index = divmod(start_date.month - 1 + months, 12)
    new_year += start_date.year + years
    month = month_index + 1
    day = min(start_date.day, calendar.monthrange(new_year, month)[1])
    return dt.date(new_year, month, day) + dt.timedelta(days=days)


def _resolve_date_relative(relative: str) -> dt.date:
    """The date for a user.date_relative value: either "days months years"
    offsets from today, or the name of a relative date such as firstOfMonth"""
    today = dt.date.today()
    if match := _date_offset_pattern.fullmatch(relative):
        days, months, years = map(int, match.groups())
        return _offset_date(today, days, months, years)
    if relative not in relative_dates:
        message = f"Unknown relative date: {relative!r}"
        actions.app.notify(message)
        raise ValueError(message)
    return relative_dates[relative](today)


def _resolve_date_relative_weekday(relative_weekday: str, weekday: int) -> dt.date:
    """The date for a user.date_relative_weekday value, such as nextWeekday,
    and a weekday (Monday is 0)"""
    if relative_weekday not in relative_weekdays:
        message = f"Unknown relative weekday: {relative_weekday!r}"
        actions.app.notify(message)
        raise ValueError(message)
    return relative_weekdays[relative_weekday](dt.date.today(), weekday)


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


# Named values for user.date_relative
relative_dates: dict[str, Callable[[dt.date], dt.date]] = {
    "firstOfMonth": lambda today: today.replace(day=1),
    "lastOfMonth": lambda today: today.replace(
        day=calendar.monthrange(today.year, today.month)[1]
    ),
}

# Named values for user.date_relative_weekday
relative_weekdays: dict[str, Callable[[dt.date, int], dt.date]] = {
    "nextWeekday": _next_weekday,
    "previousWeekday": _previous_weekday,
}

# A year spoken as two pairs of digits ("nineteen ninety two", "twenty oh five",
# "nineteen hundred") or with thousands ("two thousand [and] five").
# The words are converted to a number by the numbers module's `parse_number`.
year_digit = _spoken_number_rule(1, 9, include_default_variant_for_single_digits=True)
year_two_digits = _spoken_number_rule(1, 99, include_oh_variant_for_single_digits=True)
year_century = _spoken_number_rule(10, 99)


@mod.capture(
    rule=" | ".join(
        [
            f"{year_century} ({year_two_digits} | hundred)",
            f"{year_digit} thousand [[and] ({year_two_digits} | {year_digit})]",
        ]
    )
)
def year(m) -> int:
    """A year as commonly spoken, e.g. "nineteen ninety two" or "two thousand five" (1000-9999)"""
    return int(parse_number(list(m)))


@mod.capture(rule="{user.month} {user.day_ordinal}")
def date_month_day(m) -> PartialDate:
    """A month and day of the month, without a year"""
    return PartialDate(month=int(m.month), day=int(m.day_ordinal))


@mod.capture(rule="{user.month} <user.year>")
def date_month_year_written(m) -> str:
    """A month and year written out, e.g. January 2026"""
    return f"{calendar.month_name[int(m.month)]} {m.year}"


@mod.capture(rule="date <user.date_month_day> [<user.year>]")
def date_numeric(m) -> str:
    """A date formatted with the user.date_format setting, e.g. 11/05/2026"""
    return actions.user.date_formatted(date_from_capture(m))


@mod.capture(
    rule="date ({user.date_relative} | {user.date_relative_weekday} {user.weekday})"
)
def date_relative_numeric(m) -> str:
    """A date relative to today, formatted with the user.date_format setting"""
    if hasattr(m, "date_relative"):
        date_parsed = _resolve_date_relative(m.date_relative)
    else:
        date_parsed = _resolve_date_relative_weekday(
            m.date_relative_weekday, int(m.weekday)
        )
    return actions.user.date_formatted(date_parsed)


@mod.capture(
    rule="<user.date_month_day> [<user.year>] | <user.date_month_year_written>"
)
def date_written(m) -> str:
    """A date written out 'formally', e.g. November 5th, 2026 or January 2026"""
    if hasattr(m, "date_month_year_written"):
        return m.date_month_year_written

    date_parsed = date_from_capture(m)
    day = actions.user.ordinals_from_number(date_parsed.day)
    result = f"{calendar.month_name[date_parsed.month]} {day}"
    if hasattr(m, "year"):
        result += f", {date_parsed.year}"
    return result


@mod.capture(rule="<user.date_numeric> | <user.date_written>")
def date_prose(m) -> str:
    """Date capture for prose: numeric or written out. Relative dates are not included."""
    return m[0]


@mod.capture(
    rule="<user.date_numeric> | <user.date_relative_numeric> | <user.date_written>"
)
def date(m) -> str:
    """Any single date: numeric, relative to today, or written out"""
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
        now = dt.datetime.now(dt.UTC)
        if fmt is None:
            return now.isoformat()
        return now.strftime(fmt)

    def date_formatted(target_date: dt.date) -> str:
        """Format a date with the user.date_format setting"""
        return target_date.strftime(settings.get("user.date_format"))

    def date_relative_formatted(
        start_date: dt.date, days: int, months: int, years: int
    ) -> str:
        """Returns the start_date moved by the given number of days, months and years, formatted
        with the user.date_format setting. If the target month is shorter, the day is
        clamped to the end of that month."""
        new_date = _offset_date(start_date, days, months, years)
        return actions.user.date_formatted(new_date)
