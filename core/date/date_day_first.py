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
            "{user.date_day} {user.date_month}",
        ]
    ),
)
def date_month_day(m) -> tuple[int, int]:
    day = m.date_day
    return int(m.date_month), int(day)


@ctx.capture("user.date_written", rule="<user.date_month_day> [<user.date_year>]")
def date_written(m) -> str:
    date = _date_from_capture(m)
    result = f"{date.day} {calendar.month_name[date.month]}"
    if hasattr(m, "date_year"):
        result += f" {date.year}"
    return result
