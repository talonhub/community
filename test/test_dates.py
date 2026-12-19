import talon

if hasattr(talon, "test_mode"):
    # Only include this when we're running tests

    import calendar
    import datetime as dt
    import locale
    from pathlib import Path
    from types import SimpleNamespace

    import pytest
    from talon import actions

    from core.dates import dates, dates_day_first
    from core.numbers.ordinals import ordinal_days

    DATES_DIR = Path(__file__).parent.parent / "core" / "dates"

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
            dates,
            "dt",
            SimpleNamespace(date=FakeDate, timedelta=dt.timedelta),
        )
        actions.register_test_action("user", "dates_format", lambda d: d.isoformat())
        return set_today

    @pytest.fixture
    def notifications():
        notified = []
        actions.register_test_action("app", "notify", notified.append)
        return notified

    def setup_function():
        actions.reset_test_actions()

    def read_talon_list(name: str) -> dict[str, str]:
        lines = (DATES_DIR / name).read_text(encoding="utf-8").splitlines()
        body = lines[lines.index("-") + 1 :]
        entries = {}
        for line in body:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            spoken, value = line.split(":", 1)
            entries[spoken.strip()] = value.strip()
        return entries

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
        assert dates.dates_year(spoken.split()) == year

    # Month and day

    def test_month_day_month_first():
        assert dates.dates_month_day(
            Capture(dates_month="11", dates_day_ordinal="5")
        ) == (11, 5)

    def test_month_day_day_first_ordinal():
        assert dates_day_first.dates_month_day(
            Capture(dates_month="11", dates_day_ordinal="5")
        ) == (11, 5)

    def test_month_day_day_first_cardinal():
        assert dates_day_first.dates_month_day(
            Capture(dates_month="1", dates_day="31")
        ) == (1, 31)

    def test_date_from_capture_with_year():
        m = Capture(dates_month_day=(2, 29), dates_year=2028)
        assert dates._date_from_capture(m) == dt.date(2028, 2, 29)

    def test_date_from_capture_defaults_to_this_year(today):
        today(2025, 12, 19)
        assert dates._date_from_capture(Capture(dates_month_day=(1, 5))) == dt.date(
            2025, 1, 5
        )

    @pytest.mark.parametrize(
        "month_day, year",
        [((2, 31), 2026), ((2, 29), 2027), ((2, 29), 1900), ((11, 31), 2026)],
    )
    def test_invalid_date_notifies_and_raises(month_day, year, notifications):
        with pytest.raises(ValueError):
            dates._date_from_capture(
                Capture(dates_month_day=month_day, dates_year=year)
            )
        assert notifications == ["Invalid date spoken"]

    # Numeric and written dates

    def test_numeric_date(today):
        today(2026, 12, 19)
        m = Capture(dates_month_day=(11, 5), dates_year=2022)
        assert dates.date(m) == "2022-11-05"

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
        attributes = {"dates_month_day": month_day}
        if year is not None:
            attributes["dates_year"] = year
        assert dates.dates_written(Capture(**attributes)) == expected

    @pytest.mark.parametrize(
        "month_day, year, expected",
        [((11, 5), None, "5 November"), ((11, 5), 2026, "5 November 2026")],
    )
    def test_written_day_first(month_day, year, expected, today):
        today(2026, 12, 19)
        attributes = {"dates_month_day": month_day}
        if year is not None:
            attributes["dates_year"] = year
        assert dates_day_first.dates_written(Capture(**attributes)) == expected

    @pytest.mark.parametrize(
        "month, year, expected",
        [
            ("1", 2026, "January 2026"),
            ("8", 1992, "August 1992"),
            ("12", 2005, "December 2005"),
        ],
    )
    def test_month_year(month, year, expected):
        assert (
            dates.dates_month_year(Capture(dates_month=month, dates_year=year))
            == expected
        )

    # Relative dates (today is Saturday 2026-12-19 unless stated otherwise)

    @pytest.mark.parametrize(
        "today_date, offsets, expected",
        [
            ((2026, 12, 19), (0, 0, 0), "2026-12-19"),
            ((2026, 12, 19), (1, 0, 0), "2026-12-20"),
            ((2026, 12, 19), (-7, 0, 0), "2026-12-12"),
            ((2026, 12, 19), (0, 1, 0), "2027-01-19"),
            ((2026, 12, 19), (0, -13, 0), "2025-11-19"),
            ((2026, 1, 31), (0, 1, 0), "2026-02-28"),  # clamped to month end
            ((2024, 2, 29), (0, 0, 1), "2025-02-28"),  # leap day
            ((2024, 2, 29), (0, 0, -4), "2020-02-29"),
        ],
    )
    def test_relative_action(today_date, offsets, expected, today):
        today(*today_date)
        assert dates.Actions.dates_relative(*offsets) == expected

    @pytest.mark.parametrize(
        "weekday, direction, expected",
        [
            (0, 1, "2026-12-21"),  # next Monday
            (6, 1, "2026-12-20"),  # next Sunday
            (5, 1, "2026-12-26"),  # next Saturday is never today
            (5, -1, "2026-12-12"),  # last Saturday is never today
            (6, -1, "2026-12-13"),  # last Sunday
        ],
    )
    def test_weekday_relative_action(weekday, direction, expected, today):
        today(2026, 12, 19)
        assert dates.Actions.dates_weekday_relative(weekday, direction) == expected

    def test_month_boundary_actions(today):
        today(2024, 2, 10)
        assert dates.Actions.dates_first_of_month() == "2024-02-01"
        assert dates.Actions.dates_last_of_month() == "2024-02-29"

    def test_relative_capture_dispatch(today):
        today(2026, 12, 19)
        for name in [
            "dates_relative",
            "dates_weekday_relative",
            "dates_first_of_month",
            "dates_last_of_month",
        ]:
            actions.register_test_action("user", name, getattr(dates.Actions, name))
        assert (
            dates.dates_relative(Capture(["date", "next week"], dates_relative="7 0 0"))
            == "2026-12-26"
        )
        assert (
            dates.dates_relative(Capture(["date", "next", "monday"], dates_weekday="0"))
            == "2026-12-21"
        )
        assert (
            dates.dates_relative(Capture(["date", "last", "monday"], dates_weekday="0"))
            == "2026-12-14"
        )
        assert (
            dates.dates_relative(Capture(["date", "first", "of", "the", "month"]))
            == "2026-12-01"
        )
        assert (
            dates.dates_relative(Capture(["date", "last", "day", "of", "the", "month"]))
            == "2026-12-31"
        )

    # Locale date format

    @pytest.mark.parametrize(
        "sample, expected",
        [
            ("2/3/1999", "%#m/%#d/%Y"),  # en-US
            ("03/02/1999", "%d/%m/%Y"),  # en-GB
            ("03.02.1999", "%d.%m.%Y"),  # de-DE
            ("1999/02/03", "%Y/%m/%d"),  # ja-JP
            ("3.2.1999 г.", "%#d.%#m.%Y г."),  # bg-BG
            ("03.02.99 ý.", "%d.%m.%y ý."),  # tk-TM
            ("3/2/1999 %", "%#d/%#m/%Y %%"),  # literal % is escaped
        ],
    )
    def test_format_from_sample(sample, expected):
        assert dates._format_from_sample(sample) == expected
