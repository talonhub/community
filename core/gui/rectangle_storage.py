import json
import logging
from dataclasses import asdict, dataclass

from skia import Rect
from talon import actions, screen

DIRECTORY_NAME = "gui_rectangles"


def compute_clamped_rectangle_coordinates(rect: Rect, input_screen_rect: Rect):
    rect_x = rect.x
    rect_y = rect.y

    # clamp rectangle coordinates to the screen
    rect_x = min(input_screen_rect.x + input_screen_rect.width - rect.width, rect_x)
    rect_x = max(input_screen_rect.x, rect_x)
    rect_y = min(input_screen_rect.y + input_screen_rect.height - rect.height, rect_y)
    rect_y = max(input_screen_rect.y, rect_y)

    return rect_x, rect_y


@dataclass
class RelativeRectangle:
    """The x and y are relative to an absolute rectangle's x and y. The coordinates and extents are fractions of the absolute rectangle's relevant extents.`"""

    LATEST_VERSION = 1

    # Because objects of this class are serialized by converting them to and from dictionaries with asdict, do not change the existing attribute names without updating the serialization and deserialization logic. Consider adding defaults for any additional attributes so that the existing deserialization logic successfully loads older rectangles.
    x: float
    y: float
    width: float
    height: float
    version: int = LATEST_VERSION

    @staticmethod
    def from_rectangle(rect: Rect, input_screen_rect: Rect | None = None):
        if not input_screen_rect:
            input_screen_rect = screen.nearest(*rect.center).rect
        width = rect.width / input_screen_rect.width
        height = rect.height / input_screen_rect.height

        rect_x = rect.x
        rect_y = rect.y

        rect_x, rect_y = compute_clamped_rectangle_coordinates(rect, input_screen_rect)

        x = (rect_x - input_screen_rect.x) / input_screen_rect.width
        y = (rect_y - input_screen_rect.y) / input_screen_rect.height

        return RelativeRectangle(x, y, width, height, RelativeRectangle.LATEST_VERSION)

    def compute_absolute_rectangle(self, screen_rect: Rect) -> Rect:
        """Create an absolute rectangle by putting it on the screen and scaling it by the screen's extents"""
        x = screen_rect.x + screen_rect.width * self.x
        y = screen_rect.y + screen_rect.height * self.y
        width = screen_rect.width * self.width
        height = screen_rect.height * self.height
        rectangle = Rect(x, y, width, height)
        clamped_x, clamped_y = compute_clamped_rectangle_coordinates(
            rectangle, screen_rect
        )
        rectangle.x = clamped_x
        rectangle.y = clamped_y
        return rectangle


def report_error(context: str):
    """Give a simple notification to the user and a more detailed message in the log. Use this in an exception handling block so that logging.exception works correctly"""
    message_prefix = f"Something went wrong {context}."
    actions.app.notify(message_prefix + " See the log for details.")
    logging.exception(message_prefix)


def get_relative_rectangle(name: str) -> RelativeRectangle | None:
    """Get the relative rectangle with the name from disk if possible. Otherwise return None"""
    if not name or not actions.user.stored_state_does_file_exist(DIRECTORY_NAME, name):
        return None
    try:
        text = actions.user.stored_state_get_text(DIRECTORY_NAME, name)
        dictionary = json.loads(text)
        return RelativeRectangle(**dictionary)
    except Exception:
        report_error(f"trying to load the relative rectangle for {name}")
        return None


def store_relative_rectangle(name: str, rectangle: RelativeRectangle):
    """Save the relative rectangle with the given name on disk so it can be retrieved with the name"""
    if not name:
        raise ValueError("You cannot store a relative rectangle without a name!")
    if not rectangle:
        raise ValueError("Tried to store a relative rectangle that was None!")
    dictionary = asdict(rectangle)
    text = json.dumps(dictionary)
    try:
        actions.user.stored_state_set_value(DIRECTORY_NAME, name, text)
    except OSError:
        report_error(f"trying to store the relative rectangle for {name}")
