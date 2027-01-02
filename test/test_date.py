import talon

if hasattr(talon, "test_mode"):
    # Only include this when we're running tests

    import datetime as dt
    from types import SimpleNamespace

    import pytest
    from talon import actions

    from core.date import date as date_module
    from core.date import date_day_first

    PartialDate = date_module.PartialDate

    class FakeDate(dt.date):
        """A date whose today() is fixed by the `today` fixture"""

        fixed_today = None

        @classmethod
        def today(cls):
            return cls.fixed_today

    @pytest.fixture
    def today(monkeypatch):
        """Fix today's date and format dates as ISO strings"""

        def set_today(year, month, day):
            FakeDate.fixed_today = FakeDate(year, month, day)

        monkeypatch.setattr(
            date_module,
            "dt",
            SimpleNamespace(date=FakeDate, timedelta=dt.timedelta),
        )
        monkeypatch.setattr(
            date_module,
            "settings",
            SimpleNamespace(get=lambda name: {"user.date_format": "%Y-%m-%d"}[name]),
        )
        return set_today

    @pytest.fixture
    def notifications():
        notified = []
        actions.register_test_action("app", "notify", notified.append)
        return notified

    def setup_function():
        actions.reset_test_actions()

    class Capture(list):
        """Something like a Talon capture: a list of words with attributes"""

        def __init__(self, words=(), **attributes):
            super().__init__(words)
            self.__dict__.update(attributes)

    # Years

    @pytest.mark.parametrize(
        "spoken, year",
        [
            ("nineteen ninety two", 1992),
            ("twenty twenty two", 2022),
            ("twenty oh five", 2005),
            ("nineteen hundred", 1900),
            ("twenty one hundred", 2100),
            ("ten sixty six", 1066),
            ("two thousand", 2000),
            ("two thousand five", 2005),
            ("two thousand oh five", 2005),
            ("two thousand and twelve", 2012),
            ("one thousand sixty six", 1066),
        ],
    )
    def test_year(spoken, year):
        assert date_module.year(spoken.split()) == year

    # Month and day

    def test_month_day_month_first():
        assert date_module.date_month_day(
            Capture(month="11", day_ordinal="5")
        ) == PartialDate(month=11, day=5)

    def test_month_day_day_first_cardinal():
        assert date_day_first.date_month_day(
            Capture(month="1", day="31")
        ) == PartialDate(month=1, day=31)

    def test_partial_date_is_frozen():
        with pytest.raises(AttributeError):
            PartialDate(month=1, day=1).day = 2

    def testdate_from_capture_with_year():
        m = Capture(date_month_day=PartialDate(2, 29), year=2028)
        assert date_module.date_from_capture(m) == dt.date(2028, 2, 29)

    def testdate_from_capture_defaults_to_this_year(today):
        today(2025, 12, 19)
        assert date_module.date_from_capture(
            Capture(date_month_day=PartialDate(1, 5))
        ) == dt.date(2025, 1, 5)

    @pytest.mark.parametrize(
        "month_day, year, message",
        [
            ((2, 31), 2026, "Invalid date spoken: 2026-02-31"),
            ((2, 29), 2027, "Invalid date spoken: 2027-02-29"),
            ((2, 29), 1900, "Invalid date spoken: 1900-02-29"),
            ((11, 31), 2026, "Invalid date spoken: 2026-11-31"),
        ],
    )
    def test_invalid_date_notifies_and_raises(month_day, year, message, notifications):
        with pytest.raises(ValueError):
            date_module.date_from_capture(
                Capture(date_month_day=PartialDate(*month_day), year=year)
            )
        assert notifications == [message]

    # Numeric and written dates

    def test_numeric_date(today):
        today(2026, 12, 19)
        m = Capture(date_month_day=PartialDate(11, 5), year=2022)
        assert date_module.date_numeric(m) == "2022-11-05"

    @pytest.mark.parametrize(
        "month_day, year, expected",
        [
            ((11, 5), None, "November 5th"),
            ((11, 5), 2026, "November 5th, 2026"),
            ((1, 1), 2000, "January 1st, 2000"),
            ((3, 22), None, "March 22nd"),
            ((5, 23), None, "May 23rd"),
            ((7, 11), None, "July 11th"),
            ((8, 12), None, "August 12th"),
            ((9, 13), None, "September 13th"),
            ((12, 31), None, "December 31st"),
        ],
    )
    def test_written_month_first(month_day, year, expected, today):
        today(2026, 12, 19)
        attributes = {"date_month_day": PartialDate(*month_day)}
        if year is not None:
            attributes["year"] = year
        assert date_module.date_written(Capture(**attributes)) == expected

    @pytest.mark.parametrize(
        "month_day, year, expected",
        [((11, 5), None, "5 November"), ((11, 5), 2026, "5 November 2026")],
    )
    def test_written_day_first(month_day, year, expected, today):
        today(2026, 12, 19)
        attributes = {"date_month_day": PartialDate(*month_day)}
        if year is not None:
            attributes["year"] = year
        assert date_day_first.date_written(Capture(**attributes)) == expected

    @pytest.mark.parametrize(
        "month, year, expected",
        [
            ("1", 2026, "January 2026"),
            ("8", 1992, "August 1992"),
            ("12", 2005, "December 2005"),
        ],
    )
    def test_month_year_written(month, year, expected):
        assert (
            date_module.date_month_year_written(Capture(month=month, year=year))
            == expected
        )

    # Relative dates (today is Saturday 2026-12-19 unless stated otherwise)

    @pytest.mark.parametrize(
        "today_date, relative, expected",
        [
            ((2026, 12, 19), "0 0 0", "2026-12-19"),
            ((2026, 12, 19), "1 0 0", "2026-12-20"),
            ((2026, 12, 19), "-7 0 0", "2026-12-12"),
            ((2026, 12, 19), "0 1 0", "2027-01-19"),
            ((2026, 12, 19), "0 -13 0", "2025-11-19"),
            ((2026, 1, 31), "0 1 0", "2026-02-28"),  # clamped to month end
            ((2024, 2, 29), "0 0 1", "2025-02-28"),  # leap day
            ((2024, 2, 29), "0 0 -4", "2020-02-29"),
        ],
    )
    def test_relative_resolve_offsets(today_date, relative, expected, today):
        today(*today_date)
        assert date_module._resolve_date_relative(relative).isoformat() == expected

    @pytest.mark.parametrize(
        "relative, offsets",
        [
            ("7 0 0", (7, 0, 0)),
            ("-1 -2 -3", (-1, -2, -3)),
            ("+1 +2 +3", (1, 2, 3)),
            ("  1 0 0", (1, 0, 0)),  # leading spaces
            ("1 0 0  ", (1, 0, 0)),  # trailing spaces
            ("1   0    0", (1, 0, 0)),  # several spaces between
            ("1\t0\n0", (1, 0, 0)),  # tabs and newlines
            ("10 12 100", (10, 12, 100)),  # multiple digits
            ("007 0 0", (7, 0, 0)),  # leading zeros
            ("\u0663 0 0", (3, 0, 0)),  # non-ASCII decimal digit (Arabic-Indic three)
        ],
    )
    def test_date_offset_pattern_matches(relative, offsets):
        match = date_module._date_offset_pattern.fullmatch(relative)
        assert match is not None
        assert tuple(map(int, match.groups())) == offsets

    @pytest.mark.parametrize(
        "relative",
        [
            "",
            "   ",
            "1 0",  # too few numbers
            "1 0 0 0",  # too many numbers
            "100",  # no separators
            "1,0,0",
            "1 0 0x",
            "- 1 0 0",  # sign separated from its number
            "+-1 0 0",
            "1.5 0 0",
            "\u00b2 0 0",  # superscript two is not a decimal digit
            "firstOfMonth",
        ],
    )
    def test_date_offset_pattern_rejects(relative):
        assert date_module._date_offset_pattern.fullmatch(relative) is None

    def test_relative_resolve_offsets_with_extra_whitespace(today):
        today(2026, 12, 19)
        resolve = date_module._resolve_date_relative
        assert resolve("  1   0  0 ").isoformat() == "2026-12-20"
        assert resolve("+7\t0\t0").isoformat() == "2026-12-26"

    def test_relative_formatted_action(today):
        start = dt.date(2026, 1, 31)
        relative = date_module.Actions.date_relative_formatted
        assert relative(start, 1, 1, 1) == "2027-03-01"
        assert relative(start, 0, 0, 0) == "2026-01-31"
        assert relative(start, -1, 0, 0) == "2026-01-30"
        assert relative(dt.date(2024, 2, 29), 0, 0, 1) == "2025-02-28"  # leap day

    @pytest.mark.parametrize(
        "today_date, first, last",
        [
            ((2024, 2, 10), "2024-02-01", "2024-02-29"),  # leap February
            ((2026, 2, 10), "2026-02-01", "2026-02-28"),
            ((2026, 4, 30), "2026-04-01", "2026-04-30"),  # 30-day month, last day
            ((2026, 12, 1), "2026-12-01", "2026-12-31"),  # first day
        ],
    )
    def test_relative_resolve_month_boundaries(today_date, first, last, today):
        today(*today_date)
        resolve = date_module._resolve_date_relative
        assert resolve("firstOfMonth").isoformat() == first
        assert resolve("lastOfMonth").isoformat() == last

    @pytest.mark.parametrize(
        "relative", ["firstOfTheMonth", "nextWeekday", "1 0", "1 0 0 0", ""]
    )
    def test_relative_resolve_unknown(relative, today, notifications):
        today(2026, 12, 19)
        with pytest.raises(ValueError):
            date_module._resolve_date_relative(relative)
        assert notifications == [f"Unknown relative date: {relative!r}"]

    @pytest.mark.parametrize(
        "today_date, weekday, expected",
        [
            ((2026, 12, 19), 0, "2026-12-21"),  # Monday
            ((2026, 12, 19), 1, "2026-12-22"),
            ((2026, 12, 19), 2, "2026-12-23"),
            ((2026, 12, 19), 3, "2026-12-24"),
            ((2026, 12, 19), 4, "2026-12-25"),
            ((2026, 12, 19), 5, "2026-12-26"),  # Saturday is never today
            ((2026, 12, 19), 6, "2026-12-20"),  # Sunday
            ((2026, 12, 31), 4, "2027-01-01"),  # into next year
            ((2024, 2, 27), 3, "2024-02-29"),  # leap day
        ],
    )
    def test_next_weekday(today_date, weekday, expected, today):
        today(*today_date)
        result = date_module._resolve_date_relative_weekday("nextWeekday", weekday)
        assert result.isoformat() == expected

    @pytest.mark.parametrize(
        "today_date, weekday, expected",
        [
            ((2026, 12, 19), 0, "2026-12-14"),  # Monday
            ((2026, 12, 19), 1, "2026-12-15"),
            ((2026, 12, 19), 2, "2026-12-16"),
            ((2026, 12, 19), 3, "2026-12-17"),
            ((2026, 12, 19), 4, "2026-12-18"),
            ((2026, 12, 19), 5, "2026-12-12"),  # Saturday is never today
            ((2026, 12, 19), 6, "2026-12-13"),  # Sunday
            ((2027, 1, 1), 3, "2026-12-31"),  # into last year
            ((2024, 3, 1), 3, "2024-02-29"),  # leap day
        ],
    )
    def test_previous_weekday(today_date, weekday, expected, today):
        today(*today_date)
        result = date_module._resolve_date_relative_weekday("previousWeekday", weekday)
        assert result.isoformat() == expected

    def test_relative_weekdays_every_day():
        """For every day of a year and every weekday, the result is that weekday,
        1-7 days away"""
        start = dt.date(2026, 1, 1)
        for offset in range(366):
            current = start + dt.timedelta(days=offset)
            for weekday in range(7):
                next_date = date_module._next_weekday(current, weekday)
                previous_date = date_module._previous_weekday(current, weekday)
                assert next_date.weekday() == weekday
                assert previous_date.weekday() == weekday
                assert 1 <= (next_date - current).days <= 7
                assert 1 <= (current - previous_date).days <= 7

    @pytest.mark.parametrize("relative_weekday", ["next", "firstOfMonth"])
    def test_relative_weekday_resolve_unknown(relative_weekday, today, notifications):
        today(2026, 12, 19)
        with pytest.raises(ValueError):
            date_module._resolve_date_relative_weekday(relative_weekday, 0)
        assert notifications == [f"Unknown relative weekday: {relative_weekday!r}"]

    def test_relative_capture(today):
        today(2026, 12, 19)
        assert (
            date_module.date_relative_numeric(Capture(date_relative="7 0 0"))
            == "2026-12-26"
        )
        assert (
            date_module.date_relative_numeric(Capture(date_relative="lastOfMonth"))
            == "2026-12-31"
        )
        assert (
            date_module.date_relative_numeric(
                Capture(date_relative_weekday="nextWeekday", weekday="0")
            )
            == "2026-12-21"
        )
        assert (
            date_module.date_relative_numeric(
                Capture(date_relative_weekday="previousWeekday", weekday="0")
            )
            == "2026-12-14"
        )

    def test_date_passes_through_its_alternative():
        # The alternatives already produce the formatted string; date returns it unchanged
        for formatted in [
            "11/05/2026",
            "2026-12-26",
            "November 5th, 2026",
            "March 2025",
        ]:
            assert date_module.date(Capture([formatted])) == formatted

    @pytest.mark.parametrize("module", [date_module, date_day_first])
    def test_written_month_year_passes_through(module):
        m = Capture(date_month_year_written="March 2025")
        assert module.date_written(m) == "March 2025"
