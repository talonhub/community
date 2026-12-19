import calendar

from talon import Context, Module

from ..numbers.numbers import get_spoken_form_under_one_hundred
from .dates import _date_from_capture

mod = Module()
mod.tag(
    "dates_day_first",
    desc='Also accept day-first dates ("fifth of November", "five November") and write dates day-first ("5 November 2026")',
)
mod.list("dates_day", desc="Days of the month as cardinal numbers (1-31)")

ctx = Context()
ctx.matches = r"""
tag: user.dates_day_first
"""
ctx.lists["user.dates_day"] = get_spoken_form_under_one_hundred(
    1,
    31,
    include_default_variant_for_single_digits=True,
)


@ctx.capture(
    "user.dates_month_day",
    rule=" | ".join(
        [
            "{user.dates_month} {user.dates_day_ordinal}",
            "({user.dates_day_ordinal} [of] | {user.dates_day}) {user.dates_month}",
        ]
    ),
)
def dates_month_day(m) -> tuple[int, int]:
    if hasattr(m, "dates_day_ordinal"):
        day = m.dates_day_ordinal
    else:
        day = m.dates_day
    return int(m.dates_month), int(day)


@ctx.capture("user.dates_written", rule="<user.dates_month_day> [<user.dates_year>]")
def dates_written(m) -> str:
    date = _date_from_capture(m)
    result = f"{date.day} {calendar.month_name[date.month]}"
    if hasattr(m, "dates_year"):
        result += f" {date.year}"
    return result
