import talon

if hasattr(talon, "test_mode"):
    from dataclasses import dataclass
    from unittest.mock import patch

    from skia import Rect

    from core.gui.rectangle_storage import (
        RelativeRectangle,
        compute_clamped_rectangle_coordinates,
    )

    SCREEN_RECT = Rect(1, 2, 2000, 1000)

    def test_can_load_version_one_rectangle_from_dictionary():
        dictionary = {"x": 0.5, "y": 0.4, "width": 0.3, "height": 0.2, "version": 1}
        rectangle = RelativeRectangle(**dictionary)
        for attribute in dictionary:
            assert dictionary[attribute] == getattr(rectangle, attribute)

    def _assert_clamped_matches_expected(rectangle, expected):
        actual = compute_clamped_rectangle_coordinates(rectangle, SCREEN_RECT)
        assert expected == actual

    def test_no_clamping_if_on_screen():
        x = 10
        y = 20
        rectangle = Rect(x, y, 200, 100)
        _assert_clamped_matches_expected(rectangle, (x, y))

    def test_clamping_when_too_far_to_the_right():
        y = 20
        rectangle = Rect(2100, y, 200, 100)
        expected = (1801, y)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_too_far_to_the_left():
        y = 20
        rectangle = Rect(-2, y, 200, 100)
        expected = (1, y)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_too_far_above():
        x = 10
        rectangle = Rect(x, 0, 200, 100)
        expected = (x, 2)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_too_far_below():
        x = 10
        rectangle = Rect(x, 1020, 200, 100)
        expected = (x, 902)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_right_offscreen():
        y = 20
        rectangle = Rect(200, y, 1900, 100)
        expected = (1 + 2000 - 1900, y)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_bottom_offscreen():
        x = 10
        rectangle = Rect(x, 900, 200, 300)
        expected = (x, 2 + 1000 - 300)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_too_wide():
        y = 20
        rectangle = Rect(100, y, 4000, 100)
        expected = (1, y)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_clamping_when_too_tall():
        x = 10
        rectangle = Rect(x, 20, 200, 2000)
        expected = (x, 2)
        _assert_clamped_matches_expected(rectangle, expected)

    def test_computing_absolute_rectangle():
        relative_rectangle = RelativeRectangle(10 / 2000, 20 / 1000, 0.1, 0.3)
        expected = Rect(11, 22, 200, 300)
        actual = relative_rectangle.compute_absolute_rectangle(SCREEN_RECT)
        assert actual == expected

    @dataclass
    class MockScreen:
        rect: Rect

    def mock_nearest(x, y, expected_center):
        assert (x, y) == expected_center
        return MockScreen(SCREEN_RECT)

    @patch(
        "talon.screen.nearest",
        create=True,
        new=lambda x, y: mock_nearest(x, y, (111, 172)),
    )
    def test_computing_from_rectangle_with_nearest_screen():
        absolute_rectangle = Rect(11, 22, 200, 300)
        expected = RelativeRectangle(10 / 2000, 20 / 1000, 0.1, 0.3)
        actual = RelativeRectangle.from_rectangle(absolute_rectangle)
        assert actual == expected

    def test_computing_from_rectangle():
        absolute_rectangle = Rect(11, 22, 200, 300)
        expected = RelativeRectangle(10 / 2000, 20 / 1000, 0.1, 0.3)
        actual = RelativeRectangle.from_rectangle(absolute_rectangle, SCREEN_RECT)
        assert actual == expected
