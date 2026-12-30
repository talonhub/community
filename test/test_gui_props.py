import talon

if hasattr(talon, "test_mode"):
    from skia import Rect

    from core.gui.gui import Props, _compute_absolute_coordinate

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

    def test_absolute_coordinate_from_nothing():
        assert _compute_absolute_coordinate(None, None) == 0.5

    def test_absolute_coordinate_from_screen_only():
        center = SCREEN_RECT.width * 3 / 2
        assert (
            _compute_absolute_coordinate(None, None, SCREEN_RECT.width, center)
            == center
        )

    def test_absolute_coordinate_from_coordinate_only():
        assert _compute_absolute_coordinate(RECTANGLE_X, None) == RECTANGLE_X

    def test_absolute_coordinate_from_extent_only():
        assert (
            _compute_absolute_coordinate(None, RECTANGLE_WIDTH)
            == 0.5 - RECTANGLE_WIDTH / 2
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
        expected_x = SCREEN_RECT.x * RECTANGLE_PROPS.x
        expected_y = SCREEN_RECT.y * RECTANGLE_PROPS.y
        assert (actual_x, actual_y) == (expected_x, expected_y)
