import calendar

from talon import Context, Module

from .date import _date_from_capture

mod = Module()
mod.tag(
    "date_day_first",
    desc='Enables day first dictation of dates (e.g. "five November") and write formal dates with the day first ("5 November 2026")',
)

ctx = Context()
ctx.matches = r"""
tag: user.date_day_first
"""


@ctx.capture(
    "user.date_month_day",
    rule=" | ".join(
        [
            "{user.day} {user.month}",
        ]
    ),
)
def date_month_day(m) -> tuple[int, int]:
    day = m.day
    return int(m.month), int(day)


@ctx.capture(
    "user.date_written",
    rule="<user.date_month_day> [<user.year>] | <user.date_month_year_written>",
)
def date_written(m) -> str:
    if hasattr(m, "date_month_year_written"):
        return m.date_month_year_written
    date_parsed = _date_from_capture(m)
    result = f"{date_parsed.day} {calendar.month_name[date_parsed.month]}"
    if hasattr(m, "year"):
        result += f" {date_parsed.year}"
    return result
