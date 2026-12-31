import talon

if hasattr(talon, "test_mode"):
    import itertools
    from dataclasses import dataclass

    import pytest
    from skia import Rect

    from core.gui.props import Props, _compute_absolute_coordinate
    from core.gui.rectangle_storage import compute_clamped_rectangle_coordinates

    def _create_props(x=None, y=None, width=None, height=None):
        return Props(
            lambda _: None,
            None,
            x,
            y,
            width,
            height,
            False,
            False,
            "George",
            "The George",
        )

    NONE = _create_props()
    SCREEN_RECT = Rect(10, 30, 2000, 1000)
    RECTANGLE_WIDTH = 0.2
    RECTANGLE_HEIGHT = 0.3
    RECTANGLE_X = 0.1
    RECTANGLE_Y = 0.15
    RECTANGLE_PROPS = _create_props(
        RECTANGLE_X, RECTANGLE_Y, RECTANGLE_WIDTH, RECTANGLE_HEIGHT
    )

    def test_absolute_coordinate_from_no_relative_coordinate_and_zero_extant():
        assert _compute_absolute_coordinate(None, 0) == 0.5

    def test_absolute_coordinate_from_screen_and_zero_extant():
        center = SCREEN_RECT.width * 3 / 2
        assert (
            _compute_absolute_coordinate(None, 0, SCREEN_RECT.width, center) == center
        )

    def test_absolute_coordinate_from_coordinate_and_zero_extant():
        assert _compute_absolute_coordinate(RECTANGLE_X, 0) == RECTANGLE_X

    def test_absolute_coordinate_from_extent_only():
        assert (
            _compute_absolute_coordinate(None, RECTANGLE_WIDTH)
            == 0.5 - RECTANGLE_WIDTH / 2
        )

    def test_absolute_coordinate_relative_coordinate_takes_priority_over_extant():
        relative_coordinate = 0.75
        screen_extant = 1000
        assert (
            _compute_absolute_coordinate(relative_coordinate, 999.0, screen_extant, 500)
            == relative_coordinate * screen_extant
        )

    def test_absolute_coordinate_centering_with_screen_information():
        relative_extant = 0.1
        screen_center = 0.5
        result = _compute_absolute_coordinate(None, relative_extant, 1, screen_center)
        assert result == screen_center - relative_extant / 2

    def test_absolute_coordinate_placed_with_screen_information():
        relative_coordinate = 0.2
        screen_extent = 200
        screen_center = 2000000
        assert (
            _compute_absolute_coordinate(
                relative_coordinate, 0, screen_extent, screen_center
            )
            == relative_coordinate * screen_extent + screen_center - screen_extent / 2
        )

    def test_none_props_absolute_coordinates():
        width = 400
        height = 500
        actual_x = NONE.compute_absolute_x(SCREEN_RECT, width)
        actual_y = NONE.compute_absolute_y(SCREEN_RECT, height)
        screen_center = SCREEN_RECT.center
        expected_x = screen_center.x - width / 2
        expected_y = screen_center.y - height / 2
        assert (actual_x, actual_y) == (expected_x, expected_y)

    def test_rectangle_props_absolute_coordinates():
        actual_x = RECTANGLE_PROPS.compute_absolute_x(SCREEN_RECT, 200)
        actual_y = RECTANGLE_PROPS.compute_absolute_y(SCREEN_RECT, 300)
        expected_x = SCREEN_RECT.width * RECTANGLE_PROPS.x + SCREEN_RECT.x
        expected_y = SCREEN_RECT.height * RECTANGLE_PROPS.y + SCREEN_RECT.y
        assert (actual_x, actual_y) == (expected_x, expected_y)

    # cases for rectangle creation:
    # width is something and is none
    # height is something and is none
    # x is something and is none
    # y is something and is none
    # clamping

    def enumerate_boolean_values(n):
        """Return an iterator over every possible combination of n boolean values"""
        return itertools.product((True, False), repeat=n)

    @dataclass
    class RectangleCreationTestCase:
        include_x: bool
        include_y: bool
        include_width: bool
        include_height: bool

    rectangle_creation_test_cases = [
        RectangleCreationTestCase(*values) for values in enumerate_boolean_values(4)
    ]

    @pytest.mark.parametrize("test_case", rectangle_creation_test_cases)
    def test_rectangle_creation_coordinates(test_case):
        inclusions = [
            test_case.include_x,
            test_case.include_y,
            test_case.include_width,
            test_case.include_height,
        ]
        values = [RECTANGLE_X, RECTANGLE_Y, RECTANGLE_WIDTH, RECTANGLE_HEIGHT]
        zipping = zip(values, inclusions, strict=True)
        arguments = [value if include else None for value, include in zipping]
        props = _create_props(*arguments)
        actual = props.create_rectangle(SCREEN_RECT)

        width = props.width * SCREEN_RECT.width
        height = props.height * SCREEN_RECT.height
        expected_x = props.compute_absolute_x(
            SCREEN_RECT, props.width * SCREEN_RECT.width
        )
        expected_y = props.compute_absolute_y(
            SCREEN_RECT, props.height * SCREEN_RECT.height
        )
        expected_x, expected_y = compute_clamped_rectangle_coordinates(
            Rect(expected_x, expected_y, width, height), SCREEN_RECT
        )
        assert actual.x == expected_x
        assert actual.y == expected_y

    def test_no_auto_sizing_with_height_and_width():
        assert not RECTANGLE_PROPS.will_auto_size()

    @pytest.mark.parametrize("test_case", ((0.5, None), (None, 0.2), (None, None)))
    def test_auto_sizing_with_missing_width_or_height(test_case):
        props = _create_props(*test_case)
        assert props.will_auto_size()

    def test_width_property_returns_given_width():
        assert RECTANGLE_WIDTH == RECTANGLE_PROPS.width

    def test_width_property_returns_given_height():
        assert RECTANGLE_HEIGHT == RECTANGLE_PROPS.height

    def test_width_property_gives_one_given_no_width():
        assert 1.0 == NONE.width

    def test_height_property_gives_one_given_no_height():
        assert 1.0 == NONE.height

