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

    @dataclass
    class ClampingTestcase:
        original_x: float
        original_y: float
        width: float
        height: float
        clamped_x: float
        clamped_y: float
    
        @property
        def clamped_rect(self):
            return Rect(self.clamped_x, self.clamped_y, self.width, self.height)

        @property
        def original_rect(self):
            return Rect(self.original_x, self.original_y, self.width, self.height)
        
        @property
        def clamped_point(self):
            return self.clamped_x, self.clamped_y

    too_far_to_the_right_test_case = ClampingTestcase(
        original_x=2100, 
        original_y=20, 
        width=200, 
        height=100, 
        clamped_x=1801, 
        clamped_y=20
    )
    too_far_to_the_left_test_case = ClampingTestcase(
        original_x=-2, 
        original_y=20, 
        width=200, 
        height=100, 
        clamped_x=1, 
        clamped_y=20
    )
    too_far_above_test_case = ClampingTestcase(
        original_x=10, 
        original_y=0, 
        width=200, 
        height=100, 
        clamped_x=10, 
        clamped_y=2
    )
    too_far_below_test_case = ClampingTestcase(
        original_x=10, 
        original_y=1020, 
        width=200, 
        height=100, 
        clamped_x=10, 
        clamped_y=902
    )
    right_offscreen_test_case = ClampingTestcase(
        original_x=200, 
        original_y=20, 
        width=1900, 
        height=100, 
        clamped_x=1 + 2000 - 1900, 
        clamped_y=20
    )
    bottom_offscreen_test_case = ClampingTestcase(
        original_x=10, 
        original_y=900, 
        width=200, 
        height=300, 
        clamped_x=10, 
        clamped_y=702
    )
    too_wide_test_case = ClampingTestcase(
        original_x=100, 
        original_y=20, 
        width=4000, 
        height=100, 
        clamped_x=1, 
        clamped_y=20
    )
    too_tall_test_case = ClampingTestcase(
        original_x=10, 
        original_y=20, 
        width=200, 
        height=2000, 
        clamped_x=10, 
        clamped_y=2
    )

    CLAMPING_TEST_CASES: list[ClampingTestcase] = [
        too_far_to_the_right_test_case,
        too_far_to_the_left_test_case,
        too_far_above_test_case,
        too_far_below_test_case,
        right_offscreen_test_case,
        bottom_offscreen_test_case,
        too_wide_test_case,
        too_tall_test_case,
    ]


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

    def _assert_clamping_test_case_passes(test_case: ClampingTestcase):
        _assert_clamped_matches_expected(test_case.original_rect, test_case.clamped_point)

    def test_clamping_when_too_far_to_the_right():
        _assert_clamping_test_case_passes(too_far_to_the_right_test_case)

    def test_clamping_when_too_far_to_the_left():
        _assert_clamping_test_case_passes(too_far_to_the_left_test_case)

    def test_clamping_when_too_far_above():
        _assert_clamping_test_case_passes(too_far_above_test_case)

    def test_clamping_when_too_far_below():
        _assert_clamping_test_case_passes(too_far_below_test_case)

    def test_clamping_when_right_offscreen():
        _assert_clamping_test_case_passes(right_offscreen_test_case)

    def test_clamping_when_bottom_offscreen():
        _assert_clamping_test_case_passes(bottom_offscreen_test_case)

    def test_clamping_when_too_wide():
        _assert_clamping_test_case_passes(too_wide_test_case)

    def test_clamping_when_too_tall():
        _assert_clamping_test_case_passes(too_tall_test_case)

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

    def test_computing_from_rectangle_with_clamping():
        for test_case in CLAMPING_TEST_CASES:
            actual = RelativeRectangle.from_rectangle(test_case.original_rect, SCREEN_RECT)
            expected = RelativeRectangle.from_rectangle(test_case.clamped_rect, SCREEN_RECT)
            assert actual == expected