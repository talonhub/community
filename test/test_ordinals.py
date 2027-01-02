import talon

if hasattr(talon, "test_mode"):
    # Only include this when we're running tests

    import pytest

    from core.numbers import ordinals

    @pytest.mark.parametrize(
        "number, expected",
        [
            (1, "1st"),
            (2, "2nd"),
            (3, "3rd"),
            (4, "4th"),
            (11, "11th"),
            (12, "12th"),
            (13, "13th"),
            (21, "21st"),
            (22, "22nd"),
            (23, "23rd"),
            (31, "31st"),
            (100, "100th"),
            (101, "101st"),
            (111, "111th"),
            (112, "112th"),
        ],
    )
    def test_ordinals_from_number(number, expected):
        assert ordinals.Actions.ordinals_from_number(number) == expected
