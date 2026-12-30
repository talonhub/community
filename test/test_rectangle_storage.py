import talon

if hasattr(talon, "test_mode"):
    from dataclasses import dataclass
    from unittest.mock import MagicMock, mock_open, patch

    import pytest
    from skia import Rect

    import core.stored_state_management.stored_state  # noqa: F401
    from core.gui.rectangle_storage import (
        RelativeRectangle,
        compute_clamped_rectangle_coordinates,
        get_relative_rectangle,
        store_relative_rectangle,
    )
    from core.stored_state_management.stored_state import stored_state_directory

    SCREEN_RECT = Rect(1, 2, 2000, 1000)
    VERSION_ONE_RECTANGLE = RelativeRectangle(0.1, 0.2, 0.3, 0.4, version=1)
    VERSION_ONE_RECTANGLE_TEXT = (
        '{"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4, "version": 1}'
    )
    RECTANGLE_DIRECTORY_NAME = "gui_rectangles"
    NAME_RECTANGLE_PATH = stored_state_directory / RECTANGLE_DIRECTORY_NAME / "name"
    RECTANGLE_FILE_NAME = "name"
    INVALID_RECTANGLE_TEXT = '{"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4, "version": 1, "chicken": "super"}'

    def mock_stored_state_does_file_exist(directory, name):
        return name == RECTANGLE_FILE_NAME and directory == RECTANGLE_DIRECTORY_NAME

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

    CLAMPING_TEST_CASES = [
        ClampingTestcase(
            original_x=2100,
            original_y=20,
            width=200,
            height=100,
            clamped_x=1801,
            clamped_y=20,
        ),
        ClampingTestcase(
            original_x=-2,
            original_y=20,
            width=200,
            height=100,
            clamped_x=1,
            clamped_y=20,
        ),
        ClampingTestcase(
            original_x=10,
            original_y=0,
            width=200,
            height=100,
            clamped_x=10,
            clamped_y=2,
        ),
        ClampingTestcase(
            original_x=10,
            original_y=1020,
            width=200,
            height=100,
            clamped_x=10,
            clamped_y=902,
        ),
        ClampingTestcase(
            original_x=200,
            original_y=20,
            width=1900,
            height=100,
            clamped_x=1 + 2000 - 1900,
            clamped_y=20,
        ),
        ClampingTestcase(
            original_x=10,
            original_y=900,
            width=200,
            height=300,
            clamped_x=10,
            clamped_y=702,
        ),
        ClampingTestcase(
            original_x=100,
            original_y=20,
            width=4000,
            height=100,
            clamped_x=1,
            clamped_y=20,
        ),
        ClampingTestcase(
            original_x=10,
            original_y=20,
            width=200,
            height=2000,
            clamped_x=10,
            clamped_y=2,
        ),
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

    @pytest.mark.parametrize("test_case", CLAMPING_TEST_CASES)
    def test_clamping(test_case):
        _assert_clamped_matches_expected(
            test_case.original_rect, test_case.clamped_point
        )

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

    @pytest.mark.parametrize("test_case", CLAMPING_TEST_CASES)
    def test_computing_from_rectangle_with_clamping(test_case):
        actual = RelativeRectangle.from_rectangle(test_case.original_rect, SCREEN_RECT)
        expected = RelativeRectangle.from_rectangle(test_case.clamped_rect, SCREEN_RECT)
        assert actual == expected

    def test_compute_absolute_rectangle_clamps():
        rect = RelativeRectangle(0.9, 0.5, 0.2, 0.2)
        expected = Rect(0.8, 0.5, 0.2, 0.2)
        unit_screen_rect = Rect(0, 0, 1, 1)
        actual = rect.compute_absolute_rectangle(unit_screen_rect)
        assert actual == expected

    def test_saving_version_one_rectangle():
        mock = mock_open()
        rect = VERSION_ONE_RECTANGLE
        with patch("builtins.open", mock):
            store_relative_rectangle(RECTANGLE_FILE_NAME, rect)
        mock.assert_called_once_with(NAME_RECTANGLE_PATH, "w")
        handle = mock()
        expected_text = VERSION_ONE_RECTANGLE_TEXT

        handle.write.assert_called_once_with(expected_text)

    def _assert_saving_rectangle_raises_exception(name, rectangle):
        with pytest.raises(ValueError):
            store_relative_rectangle(name, rectangle)

    def test_saving_relative_rectangle_without_name_raises_exception():
        _assert_saving_rectangle_raises_exception("", VERSION_ONE_RECTANGLE)

    def test_saving_relative_rectangle_without_rectangle_raises_exception():
        _assert_saving_rectangle_raises_exception(RECTANGLE_FILE_NAME, None)

    def test_loading_version_one_rectangle():
        talon.actions.register_test_action(
            "user", "stored_state_does_file_exist", mock_stored_state_does_file_exist
        )
        text = VERSION_ONE_RECTANGLE_TEXT
        with patch("builtins.open", mock_open(read_data=text)) as mock:
            rect = get_relative_rectangle(RECTANGLE_FILE_NAME)
        mock.assert_called_once_with(NAME_RECTANGLE_PATH)
        assert rect == VERSION_ONE_RECTANGLE

    def test_loading_nonexistent_rectangle_gives_none():
        talon.actions.register_test_action(
            "user", "stored_state_does_file_exist", mock_stored_state_does_file_exist
        )
        text = VERSION_ONE_RECTANGLE_TEXT
        with patch("builtins.open", mock_open(read_data=text)) as mock:
            rect = get_relative_rectangle("does_not_exist")
        assert rect is None
        mock.assert_not_called()

    def test_loading_invalid_rectangle_text_gives_none():
        talon.actions.register_test_action(
            "user", "stored_state_does_file_exist", mock_stored_state_does_file_exist
        )
        talon.actions.register_test_action("app", "notify", MagicMock())
        text = INVALID_RECTANGLE_TEXT
        with patch("builtins.open", mock_open(read_data=text)) as mock:
            rect = get_relative_rectangle(RECTANGLE_FILE_NAME)
        assert rect is None
        mock.assert_called_once_with(NAME_RECTANGLE_PATH)

    def test_loading_invalid_rectangle_reports_error():
        talon.actions.register_test_action(
            "user", "stored_state_does_file_exist", mock_stored_state_does_file_exist
        )
        mock_app_notify = MagicMock()
        talon.actions.register_test_action("app", "notify", mock_app_notify)
        mock_logging_exception = MagicMock()

        text = INVALID_RECTANGLE_TEXT
        with (
            patch("logging.exception", mock_logging_exception),
            patch("builtins.open", mock_open(read_data=text)) as mock_file_open,
        ):
            get_relative_rectangle(RECTANGLE_FILE_NAME)
        mock_file_open.assert_called_once_with(NAME_RECTANGLE_PATH)
        for m in (mock_app_notify, mock_logging_exception):
            m.assert_called_once()
            assert "Something went wrong" in m.call_args.args[0]
