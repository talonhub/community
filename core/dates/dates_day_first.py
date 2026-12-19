import calendar

from talon import Context, Module

from ..numbers.numbers import get_spoken_form_under_one_hundred
from .dates import _date_from_capture

mod = Module()
mod.tag(
    "dates_day_first",
    desc='Also accept day-first dates ("fifth of November", "five November") and write dates day-first ("5 November 2026")',
)

ctx = Context()
ctx.matches = r"""
tag: user.dates_day_first
"""

@ctx.capture(
    "user.dates_month_day",
    rule=" | ".join(
        [
            "{user.dates_day} {user.dates_month}",
        ]
    ),
)
def dates_month_day(m) -> tuple[int, int]:
    day = m.dates_day
    return int(m.dates_month), int(day)

@ctx.capture("user.dates_written", rule="<user.dates_month_day> [<user.dates_year>]")
def dates_written(m) -> str:
    date = _date_from_capture(m)
    result = f"{date.day} {calendar.month_name[date.month]}"
    if hasattr(m, "dates_year"):
        result += f" {date.year}"
    return result
