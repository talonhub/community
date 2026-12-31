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

    @dataclass
    class AbsoluteCoordinateTestCase:
        expected: float
        relative_coordinate: float | None = None
        relative_rect_extent: float = 0
        absolute_screen_extent: float | None = None
        absolute_screen_center: float | None = None

    # values for the absolute coordinate test cases
    ARBITRARY_CENTER = SCREEN_RECT.width * 3 / 2
    ARBITRARY_RELATIVE_COORDINATE = 0.75
    ARBITRARY_SCREEN_EXTENT = 1000

    # values for testing putting a position on a screen with provided screen values
    PLACEMENT_ON_SCREEN_TEST_RELATIVE_COORDINATE = 0.2
    PLACEMENT_ON_SCREEN_TEST_SCREEN_EXTENT = 200
    PLACEMENT_ON_SCREEN_TEST_SCREEN_CENTER = 2000000
    PLACEMENT_ON_SCREEN_TEST_EXPECTED = (
        PLACEMENT_ON_SCREEN_TEST_RELATIVE_COORDINATE
        * PLACEMENT_ON_SCREEN_TEST_SCREEN_EXTENT
        + PLACEMENT_ON_SCREEN_TEST_SCREEN_CENTER
        - PLACEMENT_ON_SCREEN_TEST_SCREEN_EXTENT / 2
    )

    absolute_coordinate_test_cases = [
        AbsoluteCoordinateTestCase(0.5, None, 0),
        AbsoluteCoordinateTestCase(
            ARBITRARY_CENTER, None, 0, SCREEN_RECT.width, ARBITRARY_CENTER
        ),
        AbsoluteCoordinateTestCase(RECTANGLE_X, RECTANGLE_X, 0),
        AbsoluteCoordinateTestCase(0.5 - RECTANGLE_WIDTH / 2, None, RECTANGLE_WIDTH),
        AbsoluteCoordinateTestCase(
            ARBITRARY_SCREEN_EXTENT * ARBITRARY_RELATIVE_COORDINATE,
            ARBITRARY_RELATIVE_COORDINATE,
            999.0,
            ARBITRARY_SCREEN_EXTENT,
            500,
        ),
        AbsoluteCoordinateTestCase(0.5 - 0.1 / 2, None, 0.1, 1, 0.5),
        AbsoluteCoordinateTestCase(
            PLACEMENT_ON_SCREEN_TEST_EXPECTED,
            PLACEMENT_ON_SCREEN_TEST_RELATIVE_COORDINATE,
            0,
            PLACEMENT_ON_SCREEN_TEST_SCREEN_EXTENT,
            PLACEMENT_ON_SCREEN_TEST_SCREEN_CENTER,
        ),
    ]

    @pytest.mark.parametrize("test_case", absolute_coordinate_test_cases)
    def test_absolute_coordinate(test_case):
        arguments = {
            "relative_coordinate": test_case.relative_coordinate,
            "relative_rect_extent": test_case.relative_rect_extent,
        }
        if test_case.absolute_screen_extent is not None:
            arguments["absolute_screen_extent"] = test_case.absolute_screen_extent
        if test_case.absolute_screen_center is not None:
            arguments["absolute_screen_center"] = test_case.absolute_screen_center
        actual = _compute_absolute_coordinate(**arguments)
        assert actual == test_case.expected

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

    def _create_rectangle_creation_test_cases():
        result = []
        values = [RECTANGLE_X, RECTANGLE_Y, RECTANGLE_WIDTH, RECTANGLE_HEIGHT]
        # iterate over every possible tuple of 4 boolean values
        for case in itertools.product((True, False), repeat=4):
            # for each value, use it if the corresponding boolean is true and otherwise use None
            zipping = zip(values, case, strict=True)
            arguments = [value if include else None for value, include in zipping]
            
            props = _create_props(*arguments)
            result.append(props)
        return result

    rectangle_creation_test_cases = _create_rectangle_creation_test_cases()

    @pytest.mark.parametrize("props", rectangle_creation_test_cases)
    def test_rectangle_creation_coordinates(props):
        actual = props.create_rectangle(SCREEN_RECT)

        width = props.width * SCREEN_RECT.width
        height = props.height * SCREEN_RECT.height

        # compute the clamped absolute x and y using already tested code
        expected_x = props.compute_absolute_x(SCREEN_RECT, width)
        expected_y = props.compute_absolute_y(SCREEN_RECT, height)
        expected_x, expected_y = compute_clamped_rectangle_coordinates(
            Rect(expected_x, expected_y, width, height), SCREEN_RECT
        )

        assert (actual.x, actual.y) == (expected_x, expected_y)

    @pytest.mark.parametrize("props", rectangle_creation_test_cases)
    def test_rectangle_creation_extents(props):
        actual = props.create_rectangle(SCREEN_RECT)
        expected_width = props.width * SCREEN_RECT.width
        expected_height = props.height * SCREEN_RECT.height
        assert (actual.width, actual.height) == (expected_width, expected_height)

    def test_no_auto_sizing_with_height_and_width():
        assert not RECTANGLE_PROPS.will_auto_size()

    @pytest.mark.parametrize("test_case", ((0.5, None), (None, 0.2), (None, None)))
    def test_auto_sizing_with_missing_width_or_height(test_case):
        props = _create_props(*test_case)
        assert props.will_auto_size()

    def test_width_property_returns_given_width():
        assert RECTANGLE_PROPS.width == RECTANGLE_WIDTH

    def test_width_property_returns_given_height():
        assert RECTANGLE_PROPS.height == RECTANGLE_HEIGHT

    def test_width_property_gives_one_given_no_width():
        assert NONE.width == 1.0

    def test_height_property_gives_one_given_no_height():
        assert NONE.height == 1.0
