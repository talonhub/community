from collections.abc import Callable
from dataclasses import dataclass

from talon.egui import Window
from talon.screen import Screen

from .rectangle_storage import RelativeRectangle


def _compute_absolute_coordinate(
    relative_coordinate,
    relative_rect_extent,
    absolute_screen_extent=1,
    absolute_screen_center=0.5,
):
    """Position the coordinate on the screen.
    relative_coordinate: the relevant prop coordinate
    relative_rect_extent: the relevant extent of the rectangle
    absolute_screen_extent: the relevant extent of the screen
    absolute_screen_center: the center coordinate of the screen along the relevant dimension
    """
    # if no coordinate, center the rectangle along the relevant dimension
    if relative_coordinate is None:
        result = absolute_screen_center - relative_rect_extent / 2
    # otherwise scale the coordinate by the relevant screen extent and add the start of the screen
    else:
        screen_start = absolute_screen_center - absolute_screen_extent / 2
        result = absolute_screen_extent * relative_coordinate + screen_start
    return result


@dataclass
class Props:
    """Contains information on how to render the ui"""

    render: Callable
    screen: Screen | None
    x: float | None
    y: float | None
    _width: float | None
    _height: float | None
    always_on_top: bool
    decorated: bool
    name: str
    title: str

    @property
    def width(self):
        return 1.0 if self._width is None else self._width

    @property
    def height(self):
        return 1.0 if self._height is None else self._height

    def will_auto_size(self):
        return self._width is None or self._height is None

    def create_window(self, callback):
        """Create a window for rendering the callback on a ui. This allows wrapping the render callable."""
        window = Window()
        if self.title:
            window.title = self.title
        window.draggable = True
        window.autosize = self.will_auto_size()
        window.decorated = self.decorated
        window.toplevel = self.always_on_top
        window.focusable = not self.always_on_top
        window.set_content(callback)
        return window

    def compute_absolute_x(self, screen_rect, width):
        return _compute_absolute_coordinate(
            self.x, width, screen_rect.width, screen_rect.center.x
        )

    def compute_absolute_y(self, screen_rect, height):
        return _compute_absolute_coordinate(
            self.y, height, screen_rect.height, screen_rect.center.y
        )

    def create_rectangle(self, screen_rect):
        """Create a rectangle on the screen based on the prop coordinates and extents"""
        width = self.width
        height = self.height

        x = _compute_absolute_coordinate(self.x, width)
        y = _compute_absolute_coordinate(self.y, height)

        relative_rectangle = RelativeRectangle(x, y, width, height)
        return relative_rectangle.compute_absolute_rectangle(screen_rect)
