# NOTE: This code is not part of the stable API. It may undergo significant revision as we adopt egui. It is fine to use this code within the project but using it outside the project is not recommended unless you are fine with making significant updates later.

# This file has code taken from
# https://github.com/AndreasArvidsson/andreas-talon/tree/main?tab=MIT-1-ov-file
# distributed under an MIT license Copyright (c) 2021 Andreas Arvidsson
# You can see the full text of an MIT license in the LICENSE file at the top level directory of this repo.

import math
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from textwrap import wrap

import egui
from skia import Rect
from talon import Context, Module, actions, cron, settings, ui
from talon.egui import Window
from talon.screen import Screen

from .rectangle_storage import (
    RelativeRectangle,
    compute_clamped_rectangle_coordinates,
    get_relative_rectangle,
    store_relative_rectangle,
)

mod = Module()

mod.setting(
    "community_ui_table_borders",
    type=bool,
    default=True,
    desc="Community UI tables have lines in between the entries",
)

TEXT_COLOR_DARK_MODE = "#D0D0D0"
OUTLINE_COLOR_DARK_MODE = "#" + "88" * 3
BUTTON_PADDING = egui.Vec2(5.0, 2.5)
VERTICAL_ITEM_SPACING = 1.0
INNER_MARGIN = 16.0
# large x value for making a window go offscreen
OFFSCREEN_X = 10000000

DEFAULT_TEXT_SIZE = 12.0 / 1.3
TABLE_HEADER_HEIGHT = 20


def wrap_with_subsequent_indent(text, width):
    return wrap(text, width=width, subsequent_indent=" ")


def compute_text_size():
    return DEFAULT_TEXT_SIZE * settings.get("imgui.scale")


async def render_row_ui(row, contents, num_columns):
    """Render every column of the row using its ui method"""
    index = row.index()
    row_contents = contents[index]
    for column_index in range(row_contents.get_num_columns()):
        async with row.col() as cell_ui:
            await row_contents.render(cell_ui, column_index)
    if row_contents.get_num_columns() < num_columns:
        for _ in range(num_columns - row_contents.get_num_columns()):
            async with row.col() as cell_ui:
                cell_ui.label(" ")


def compute_table_height(row_size, item_spacing, rows_per_page):
    """Compute how big the table needs to be to hold the given number of rows"""
    return (row_size + item_spacing) * rows_per_page + item_spacing


async def let_user_use_page_keys_to_scroll_scroll_area(scroll_ui: egui.Ui):
    """Let the user use page up and down keys to scroll in the scroll area"""
    async with scroll_ui.input() as input_state:
        events = input_state.events()
        scrolling_delta = None
        for event in events:
            if key := event.key():
                match key.name():
                    case "PageDown":
                        scrolling_delta = -1
                    case "PageUp":
                        scrolling_delta = 1
        if scrolling_delta is not None:
            clip_rect = scroll_ui.clip_rect()
            scroll_ui.scroll_with_delta(
                egui.Vec2(0, scrolling_delta * abs(clip_rect.height()))
            )


class PageScroller:
    """Helps with programmatic scrolling by tracking pagination, determining how far to scroll to reach a target page, and determining when the target page has been reached.
    There should be 2 clients for this class: (1) the part of the code responsible for initiating programmatic scrolling and (2) the part of the code providing the target scroll area.
    Client 1: set page_size first, then call increase_page, decrease_page to trigger scrolling
    Client 2: call is_scrolling to decide if programmatic scrolling should be triggered. call update_start_page on every loop with the current scrolling position and maximum. when scrolling, call compute_target to compute where to scroll to.
    """

    __slots__ = ("page_delta", "page_size", "scroll", "start", "start_page")

    def __init__(self):
        self.page_size = 0
        self.page_delta = 0
        self.start_page = None
        self.start = None
        self.scroll = False

    def page_down(self):
        self.page_delta += 1
        self.scroll = True

    def page_up(self):
        self.page_delta -= 1
        self.scroll = True

    def update_start_page(self, current, maximum_target):
        page = current // self.page_size
        if not self.is_scrolling() or self.start_page is None:
            self.start = current
            self.start_page = page
        target = self.compute_target(maximum_target)
        if (
            self.is_scrolling()
            and page == target // self.page_size
            or (current + self.page_size > target)
        ):
            self.scroll = False
            self.page_delta = 0

    def compute_target(self, maximum):
        target_page = self.start_page + self.page_delta
        # if going back and not at the page start, then the first move back moves to the start of the current page
        if self.page_delta < 0 and self.start % self.page_size != 0:
            target_page += 1
        target = target_page * self.page_size
        target = min(target, maximum)
        if target + self.page_size > maximum:
            target = maximum - self.page_size + 1
        return max(target, 0)

    def is_scrolling(self):
        return self.scroll


def create_bold_text(text):
    return egui.RichText(text).strong()


def create_italic_text(text):
    return egui.RichText(text).italics()


class Row(ABC):
    """Represents the row of a table"""

    @abstractmethod
    async def render(self, ui, column_number):
        """Render the column on the ui"""

    @abstractmethod
    def wrap(self, max_column_length) -> list:
        """Returns a list of Rows after wrapping with the given maximum length"""

    @abstractmethod
    def split_lines(self) -> list:
        """Returns a list of Rows after putting each line into a separate row"""

    @abstractmethod
    def should_render_overline(self) -> bool:
        """Decides if there should be an overline above the row"""

    @abstractmethod
    def get_num_columns(self) -> int:
        """Returns the number of columns"""

    @abstractmethod
    def get_column_width(self, column_number, ui_wrapper) -> float:
        """Returns the width of the column in pixels"""


class TextRow(Row):
    def __init__(self, columns, render_overline=True, rich_text_functions=None):
        """A row consisting of strings"""
        self.columns = columns
        self.render_overline = render_overline
        if rich_text_functions:
            self.rich_text_functions = rich_text_functions
        else:
            self.rich_text_functions = []

    async def render(self, ui, column_number):
        text = self.columns[column_number]
        if self.rich_text_functions and (
            create_rich_text := self.rich_text_functions[column_number]
        ):
            text = create_rich_text(text)
        ui.label(text)

    def should_render_overline(self):
        return self.render_overline

    def get_num_columns(self):
        return len(self.columns)

    def get_column_width(self, column_number, ui_wrapper) -> float:
        column = self.columns[column_number]
        return ui_wrapper.compute_text_width(column)

    @classmethod
    def _split_across_rows(
        cls,
        splits: Sequence[Sequence[str]],
        render_overline: bool,
        rich_text_functions=None,
    ):
        result = []
        num_lines = max(len(c) for c in splits)
        for i in range(num_lines):
            line = [c[i] if i < len(c) else "" for c in splits]
            row = TextRow(line, render_overline and i == 0, rich_text_functions)
            result.append(row)
        return result

    def wrap(self, max_column_length):
        wrapped_lines = [
            wrap_with_subsequent_indent(c, width=max_column_length)
            for c in self.columns
        ]
        return self._split_across_rows(
            wrapped_lines, self.render_overline, self.rich_text_functions
        )

    def split_lines(self) -> list:
        column_lines = [c.splitlines() for c in self.columns]
        return TextRow._split_across_rows(column_lines, True, self.rich_text_functions)


class Table:
    """Helps manage row creation and normalization"""

    def __init__(self, column_titles: list[str], max_column_length: int | None):
        """column_titles: titles for the columns. There should be one title for every column of the table.
        max_column_length: the maximum character length of the columns"""
        self.rows: list[Row] = []
        self.max_column_length = max_column_length
        self.column_titles = column_titles

    def add_row(self, row: Row):
        rows = row.split_lines()
        if self.max_column_length is not None:
            for r in rows:
                self.rows.extend(r.wrap(self.max_column_length))
        else:
            self.rows.extend(rows)

    def add_text_rows(self, rows: Sequence[Sequence[str]], rich_text_functions=None):
        text_rows = [
            TextRow(columns, rich_text_functions=rich_text_functions)
            for columns in rows
        ]
        for r in text_rows:
            self.add_row(r)

    def has_rows(self) -> bool:
        return len(self.rows) > 0

    def __len__(self) -> int:
        return len(self.rows)

    def get_max_column_width(self, column_number, ui_wrapper) -> float:
        """Compute the max width of any row in this column"""
        # compute the width of the column title
        title = self.column_titles[column_number]
        width = ui_wrapper.compute_text_width(title)
        if self.rows:
            # compute the max width of any row. If a row is empty in this column, treat its width as 0
            max_ordinary_column_width = max(
                0
                if r.get_num_columns() <= column_number
                else r.get_column_width(column_number, ui_wrapper)
                for r in self.rows
            )
            width = max(width, max_ordinary_column_width)
        return width

    def get_max_column_widths(self, ui_wrapper) -> list[float]:
        """Returns a list with the biggest row width for each column"""
        num_columns = len(self.column_titles)
        return [self.get_max_column_width(i, ui_wrapper) for i in range(num_columns)]


def _create_table(ui: egui.Ui, id_salt, maximum_height):
    """Create an egui extras table. This still needs a header and rows added to it"""
    if maximum_height is None:
        maximum_height = ui.available_height()
    return (
        egui.TableBuilder(ui)
        .cell_layout(egui.Layout.left_to_right(egui.Align.Center).with_main_wrap(False))
        .min_scrolled_height(0.0)
        .max_scroll_height(maximum_height)
        .animate_scrolling(False)
        .id_salt(id_salt)
    )


async def _add_header_to_table(table, column_titles, has_a_column_title):
    """Add a header to the table containing the column titles"""
    header_height = TABLE_HEADER_HEIGHT if has_a_column_title else 0
    async with table.header(header_height) as header:
        for title in column_titles:
            async with header.col() as column_ui:
                column_ui.strong(title)
    return header


async def _render_table_rows(
    header, row_height, table_info, render_header_line
) -> int | None:
    """Renders the table rows and returns the index of the first visible row"""
    rows = table_info.rows
    current_row_index = None
    async with header.table().body() as body:
        # track the top of the rectangle to help determine the first visible row
        # this still gets called for some rows that are not visible, but those can be filtered out because they are considered above the scroll area
        body_rect = body.max_rect()
        # .top() and .bottom() could be swapped according to the egui rectangle API, so taking the minimum is necessary
        body_top = min(body_rect.top(), body_rect.bottom())
        async for row in body.rows(row_height, len(rows)):
            # render a line above the row when this condition is True
            should_render_overline = (
                rows[row.index()].should_render_overline()
                and settings.get("user.community_ui_table_borders")
                and (render_header_line or row.index() > 0)
            )
            row.set_overline(should_render_overline)
            await render_row_ui(row, rows, len(table_info.column_titles))
            # if this is the first visible row, update current_row_index
            response = row.response()
            rect = response.rect
            top = min(rect.top(), rect.bottom()) - body_top
            if current_row_index is None and top >= 0:
                current_row_index = row.index()
    return current_row_index


class UIWrapper:
    """Provides helper methods for rendering widgets on a ui. These methods use the wrapped ui by default, but you can use the ui parameter to provide another one"""

    __slots__ = ("ui",)

    def __init__(self, ui):
        self.ui = ui

    def _ui(self, ui):
        if ui is not None:
            return ui
        return self.ui

    def get_text_size(self, ui=None) -> float:
        """Compute the text size of the ui"""
        ui = self._ui(ui)
        return egui.TextStyle.Body.resolve(ui.style()).size

    def get_label_row_size(self, ui=None) -> float:
        """Compute the size of a row consisting of a text label"""
        ui = self._ui(ui)
        return ui.spacing().item_spacing.y + math.ceil(
            egui.TextStyle.Body.resolve(ui.style()).size
        )

    def get_item_spacing(self, ui=None) -> float:
        """Get the vertical item spacing"""
        ui = self._ui(ui)
        return ui.spacing().item_spacing.y

    def concatenate_formatted_text(
        self, texts: list[str | egui.RichText], ui=None
    ) -> egui.WidgetText:
        """Combine text with different formats into a single WidgetText object using the ui's style"""
        ui = self._ui(ui)

        layout_job = egui.LayoutJob.default()
        style = ui.style()
        visuals = style.visuals()
        text_color = visuals.text_color()

        for text in texts:
            if isinstance(text, str):
                text = egui.RichText(text)
            text.color(text_color).append_to(
                layout_job, style, egui.FontSelection.Default, egui.Align.Center
            )

        return egui.WidgetText.LayoutJob(layout_job)

    def title(
        self, text, subtitle: str | egui.RichText | egui.WidgetText = "", ui=None
    ):
        """Render a title.
        text: the main title
        subtitle: an optional subtitle rendered in smaller font
        """
        ui = self._ui(ui)
        title = egui.RichText(text).size(compute_text_size() * 1.5).strong()
        ui.label(title)
        if subtitle:
            if isinstance(subtitle, str):
                subtitle = create_bold_text(subtitle)
            ui.label(subtitle)
        ui.separator()

    async def render_inside_rectangle(
        self,
        draw_function,
        size: egui.Vec2,
        corner_radius: egui.CornerRadius,
        color: egui.Color32,
        stroke: egui.Stroke | None = None,
        stroke_kind: egui.StrokeKind = egui.StrokeKind.Outside,
        shadow_rectangle_translation: egui.Vec2 | None = None,
        ui=None,
    ):
        ui = self._ui(ui)
        if stroke is None:
            stroke = egui.Stroke.none()

        # allocate space for the background rectangle
        size_including_outline = egui.Vec2(
            size.x + stroke.width * 2, size.y + stroke.width * 2
        )
        background_id, background_rectangle = ui.allocate_space(size_including_outline)

        # the optional shadow rectangle is for making the outline thicker for part of the rectangle
        if shadow_rectangle_translation is not None:
            shadow_rectangle = background_rectangle.translate(
                shadow_rectangle_translation
            )
            ui.painter().rect(
                shadow_rectangle,
                corner_radius,
                stroke.color,
                stroke,
                stroke_kind,
            )

        # draw the background rectangle
        ui.painter().rect(
            background_rectangle,
            corner_radius,
            color,
            stroke,
            stroke_kind,
        )

        # call the draw function to draw inside the rectangle
        async with ui.scope_builder(egui.UiBuilder().max_rect(background_rectangle)):
            await draw_function(ui, background_rectangle)

        # return response object for handling interaction
        return ui.interact(background_rectangle, background_id, egui.Sense.click())

    def compute_text_dimensions(
        self, text: str, ui=None, font_id=None, wrapping_width=None
    ) -> egui.Vec2:
        """Return the width and height of the text on the ui"""
        ui = self._ui(ui)
        if font_id is None:
            font_id = egui.FontId.proportional(self.get_text_size(ui))
        # the specific value does not matter
        text_color = egui.Color32.black()
        if wrapping_width is None:
            galley = ui.painter().layout_no_wrap(text, font_id, text_color)
        else:
            galley = ui.painter().layout(text, font_id, text_color, wrapping_width)
        return galley.size()

    def compute_text_width(self, text: str, ui=None, font_id=None) -> float:
        return self.compute_text_dimensions(text, ui, font_id).x

    async def render_key(self, text, full_key_name="", description="", ui=None):
        ui = self._ui(ui)

        # pick colors
        if ui.visuals().dark_mode:
            outline_color = egui.Color32.from_gray(119)
            background_color = egui.Color32.black()
            text_color = egui.Color32.from_hex(TEXT_COLOR_DARK_MODE)
        else:
            outline_color = egui.Color32.from_gray(178)
            background_color = egui.Color32.from_gray(230)
            text_color = egui.Color32.black()

        # define rectangle properties and text
        label_text = egui.RichText(text).strong().color(text_color)
        outline_thickness = 2.0
        text_dimensions = self.compute_text_dimensions(text, ui)
        background_rectangle_dimensions = egui.Vec2(
            text_dimensions.x + outline_thickness * 2, text_dimensions.y
        )
        corner_radius = 4

        async def draw_label(ui, background_rectangle):
            async with ui.horizontal():
                # add padding so the label is not right up against the outline
                ui.add_space(outline_thickness * 2)
                async with ui.vertical():
                    ui.label(label_text)

        response = await self.render_inside_rectangle(
            draw_label,
            background_rectangle_dimensions,
            egui.CornerRadius.same(corner_radius),
            background_color,
            egui.Stroke(outline_thickness, outline_color),
            egui.StrokeKind.Inside,
            shadow_rectangle_translation=egui.Vec2(0, 2),
            ui=ui,
        )
        if full_key_name and description:
            response.on_hover_text(
                f"You can press the {full_key_name} key to {description}"
            )

    def header(self, text, ui=None):
        """Render a header"""
        ui = self._ui(ui)
        header = egui.RichText(text).size(compute_text_size() * 1.5).strong()
        ui.label(header)

    def button(self, text, ui=None) -> bool:
        """Render a button and return True if the button was clicked this frame"""
        ui = self._ui(ui)
        return ui.button(text).clicked()

    def command_button(self, text, ui=None) -> bool:
        """Renders a button with text corresponding to the spoken form of a command"""
        italic_text = create_italic_text(text)
        return self.button(italic_text, ui)

    def spacing(self, ui=None):
        """Add space based on the default text size"""
        ui = self._ui(ui)
        ui.add_space(compute_text_size())

    async def warning_text(self, text, ui=None):
        """Formats the text for a warning message"""
        ui = self._ui(ui)

        label_color = egui.Color32.black()
        label_size = self.get_text_size() * 1.3
        label_text = egui.RichText(text).strong().color(label_color).size(label_size)

        async def draw_label(ui, background_rectangle):
            # the layout makes wrapping work properly
            async with ui.with_layout(
                egui.Layout.top_down(egui.Align.TOP).with_main_wrap(True)
            ):
                ui.label(label_text)
            ui.take_available_space()

        wrapping_width = ui.available_width() - INNER_MARGIN
        size = self.compute_text_dimensions(
            text, ui, egui.FontId.proportional(label_size), wrapping_width
        )
        background_color = egui.Color32.from_rgb(255, 255, 0)  # yellow
        outline_color = background_color
        await self.render_inside_rectangle(
            draw_label,
            size,
            egui.CornerRadius.same(0),
            background_color,
            egui.Stroke(1.0, outline_color),
            ui=ui,
        )

    def get_remaining_width_excluding_margin(self, ui=None):
        """Compute the amount of width remaining excluding the padding margin"""
        ui = self._ui(ui)
        return max(ui.available_width() - INNER_MARGIN, 0)

    def get_scrollbar_width(self, ui=None):
        """Compute the amount of width in pixels needed to render a scrollbar"""
        ui = self._ui(ui)
        scroll_style = ui.spacing().scroll
        return (
            scroll_style.bar_width
            + scroll_style.bar_inner_margin
            + scroll_style.bar_outer_margin
            + scroll_style.content_margin.right
        )

    def _size_table_columns(
        self, minimum_width, minimum_column_sizes, column_titles, table, ui=None
    ):
        ui = self._ui(ui)

        if minimum_width:
            # the width needs to be reduced by the width of the scroll bar to make room for it
            minimum_width -= self.get_scrollbar_width(ui)

        # if minimum column sizes are available and the sum is less than the minimum width
        # scale them to fill the width
        if minimum_column_sizes and minimum_width:
            total_width = sum(minimum_column_sizes)
            if total_width < minimum_width:
                minimum_column_sizes = [
                    (s / total_width) * minimum_width for s in minimum_column_sizes
                ]
        # size the columns
        if minimum_column_sizes:
            if len(minimum_column_sizes) != len(column_titles):
                raise ValueError(
                    f"minimum_column_sizes had length {len(minimum_column_sizes)} != {len(column_titles)}, the number of columns"
                )
            for size in minimum_column_sizes:
                table = table.column(egui.Column.exact(size).clip(True))
        else:
            # divide the available width equally among the columns
            available_width = ui.available_width()
            if minimum_width:
                available_width = max(available_width, minimum_width)
            for _ in range(len(column_titles)):
                table = table.column(
                    egui.Column.exact(available_width / len(column_titles)).clip(True)
                )

        return table

    async def _pad_enough_width_for_columns(self, ui: egui.Ui, minimum_column_sizes):
        """Add enough horizontal space to render the columns. This workarounds the fact that egui extras tables do not always claim enough width for proper auto sizing."""
        padding_size = sum(minimum_column_sizes) + self.get_scrollbar_width()
        async with ui.horizontal():
            ui.add_space(padding_size)

    async def render_table(
        self,
        table_info,
        row_height=None,
        minimum_column_sizes: list[float] | None = None,
        maximum_height=None,
        id_salt=None,
        scroller=None,
        ui=None,
        minimum_width=None,
    ):
        """Render a table with consistent row height. Assumes each row is at most the given row height. Uses the interact_size of the ui for the default row height, which may be excessive for your application. This assumes that each row has a single line.
        table_info: provides the rows and column titles to render in the table.
        row_height: each row should be at most this big.
        minimum_column_sizes: optional minimum sizes for the columns in pixels. If not provided, the columns evenly divide the ui.
        maximum_height: the maximum height of the scroll area for the table. Setting this is recommended if you need to leave room for widgets after the table.
        id_salt: used to distinguish between this table and other tables in the ui. The default used by this function is str(rows), which may be expensive.
        scroller: handles programmatic scrolling.
        minimum_width: make the table at least this wide
        """
        ui = self._ui(ui)

        rows = table_info.rows
        column_titles = table_info.column_titles

        # use defaults when needed
        if id_salt is None:
            id_salt = str(rows)
        if row_height is None:
            row_height = ui.spacing().interact_size.y

        async with ui.scope() as scope, scope.style_mut() as style:
            # make scrollbar always visible when a scroll area is needed
            spacing = style.spacing
            spacing.scroll = egui.ScrollStyle.solid()
            style.spacing = spacing

            if minimum_column_sizes:
                await self._pad_enough_width_for_columns(ui, minimum_column_sizes)

            table = _create_table(ui, id_salt, maximum_height)
            table = self._size_table_columns(
                minimum_width, minimum_column_sizes, column_titles, table, ui
            )

            # scroll programmatically if needed
            if scroller and scroller.is_scrolling():
                target_row = scroller.compute_target(len(rows) - 1)
                table = table.scroll_to_row(target_row, egui.Align.TOP)

            has_a_column_title = any(column_titles)
            header = await _add_header_to_table(
                table, column_titles, has_a_column_title
            )
            current_row_index = await _render_table_rows(
                header, row_height, table_info, has_a_column_title
            )

            # update the scroller's understanding of the scroll area location
            if (
                scroller
                and scroller.page_size is not None
                and current_row_index is not None
            ):
                scroller.update_start_page(current_row_index, len(rows) - 1)


def open_gui(
    *,
    screen: Screen | None = None,
    x: float | None = None,
    y: float | None = None,
    width: float | None = None,
    height: float | None = None,
    refresh_period: str | None = None,
    always_on_top: bool = True,
    decorated: bool = False,
    name: str = "",
    title: str = "",
    tag: str = "",
    on_close: Callable | None = None,
):
    """Decorator for for an egui callback rendering function.
    screen: the screen to render the gui on.
    x, y, width, height: location and dimensions of the gui window relative to the screen. The width and height are fractions of the screen width/height.
    refresh_period: an optional string giving a cron time period for how often to refresh the gui. egui only updates a ui when the user interacts with it, so setting this causes a periodic refresh. If you only need to update the ui under specific conditions, call .refresh() on the GUI instead.
    always_on_top: decides if the ui should be rendered as the top level.
    decorated: decides if the gui should be rendered with window borders.
    name: identifies the window. Can be used as the spoken form for referring to the window.
    title: the window title
    tag: an optional tag to activate when the window is rendered and deactivate when it is closed
    on_close: a call back to call when the window is closed
    """

    def open_inner(render):
        return GUI(
            render,
            screen=screen,
            x=x,
            y=y,
            width=width,
            height=height,
            refresh_period=refresh_period,
            always_on_top=always_on_top,
            decorated=decorated,
            name=name,
            title=title,
            tag=tag,
            on_close=on_close,
        )

    return open_inner


@dataclass
class Props:
    """Contains information on how to render the ui"""

    render: Callable
    screen: Screen | None
    x: float | None
    y: float | None
    width: float | None
    height: float | None
    always_on_top: bool
    decorated: bool
    name: str
    title: str

    def will_auto_size(self):
        return self.width is None or self.height is None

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

    def _compute_absolute_coordinate(
        self,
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
        # otherwise scale the coordinate by the relevant screen extent
        else:
            result = absolute_screen_extent * relative_coordinate
        return result

    def compute_absolute_x(self, screen_rect, width):
        return self._compute_absolute_coordinate(
            self.x, width, screen_rect.width, screen_rect.center.x
        )

    def compute_absolute_y(self, screen_rect, height):
        return self._compute_absolute_coordinate(
            self.y, height, screen_rect.height, screen_rect.center.y
        )

    def create_rectangle(self, screen_rect):
        """Create a rectangle on the screen based on the prop coordinates and dimensions"""
        width = 1.0 if self.width is None else self.width
        height = 1.0 if self.height is None else self.height

        x = self._compute_absolute_coordinate(self.x, width)
        y = self._compute_absolute_coordinate(self.y, height)

        relative_rectangle = RelativeRectangle(x, y, width, height)
        return relative_rectangle.compute_absolute_rectangle(screen_rect)


def _compute_translated_window_rectangle(window, x, y):
    return Rect(x, y, window.rect.width, window.rect.height)


class GUI:
    """Manages an egui window"""

    _props: Props
    _window: Window | None
    _stored_rect: RelativeRectangle | None
    _refresh_period: str | None
    _last_height_taken: float | None
    _previous_height_taken: float | None
    _offscreen_render_count: int | None

    def __init__(
        self,
        render: Callable,
        screen: Screen | None,
        x: float | None,
        y: float | None,
        width: float | None,
        height: float | None,
        refresh_period: str | None,
        always_on_top: bool,
        decorated: bool,
        name: str,
        title: str,
        tag: str,
        on_close: Callable | None,
    ):
        if not name:
            raise ValueError(
                "You created a GUI with no name! Give it a name so that the position and dimensions can be saved!"
            )

        self._props = Props(
            render=render,
            screen=screen,
            x=x,
            y=y,
            width=width,
            height=height,
            always_on_top=always_on_top,
            decorated=decorated,
            name=name,
            title=title,
        )
        self._window = None
        self._stored_rect = None
        self._refresh_period = refresh_period
        self._refresh_job = None
        self._offscreen_render_job = None
        self._last_height_taken = None
        self._previous_height_taken = None
        self._offscreen_render_count = None
        self.tag = tag
        if tag:
            self.context = Context()
        self._on_close = on_close
        self._is_creating_window = True

    @property
    def showing(self) -> bool:
        return self._window is not None

    def show(self):
        if self.showing:
            if not self._props.always_on_top:
                self._window.focus()
            return

        if self.tag:
            self.context.tags = [self.tag]

        self._cancel_refresh_job()

        self._is_creating_window = True

        self._window = self._props.create_window(self._render)
        self._window.register("on_close", self._on_hide_cleanup)

        if self._stored_rect is None:
            self._stored_rect = get_relative_rectangle(self._props.name)

        # Do auto sizing offscreen. A stored rectangle will be used for the position but not dimensions
        if self._props.will_auto_size():
            self._move_window_offscreen()
        # Otherwise, use the stored rectangle if present
        elif self._stored_rect:
            self._window.rect = self._compute_absolute_stored_rectangle()
        # Otherwise create the rectangle from props
        else:
            screen = self._get_screen()
            self._window.rect = self._props.create_rectangle(screen.rect)
        self._window.show()

        self._is_creating_window = False

        if self._refresh_period:
            self._refresh_job = cron.interval(
                self._refresh_period, self._refresh_unsafe
            )

    def _compute_absolute_stored_rectangle(self):
        """Convert the stored relative rectangle to an absolute rectangle on the current screen"""
        screen = self._get_screen()
        return self._stored_rect.compute_absolute_rectangle(screen.rect)

    def _move_window_offscreen(self):
        # because this is only called during setup, this code can assume that the window has not been closed
        self._offscreen_render_count = 0
        self._window.rect = Rect(
            OFFSCREEN_X,
            self._window.rect.y,
            self._window.rect.width,
            self._window.rect.height,
        )

    def _cancel_refresh_job(self):
        if self._refresh_job:
            cron.cancel(self._refresh_job)
            self._refresh_job = None

    def _cancel_offscreen_render(self):
        if self._offscreen_render_job:
            cron.cancel(self._offscreen_render_job)
        self._offscreen_render_count = None
        self._offscreen_render_job = None

    def hide(self):
        window = self._window
        if window:
            window.close()

    def hide_then_perform_callback(self, callback, block=False):
        """This makes sure the callback is called after the window is hidden. set block to True if you want to block the current thread until the window has closed. Do not do that inside a render thread because that blocks the window from from closing"""
        self.hide()

        def wrapped_callback():
            self.wait_for_hide_to_finish()
            callback()

        if block:
            wrapped_callback()
        else:
            cron.after("0s", wrapped_callback)

    def wait_for_hide_to_finish(self, time_limit=3):
        """Wait for the window to finish hiding. This will fail, raising an exception if called inside the render thread"""
        start_time = time.perf_counter()
        while self.showing:
            if time.perf_counter() - start_time > time_limit:
                title = self._props.title or "the egui window"
                raise RuntimeError(f"Closing {title} took too long")
            actions.sleep("1ms")

    def _on_hide_cleanup(self):
        if self.tag:
            self.context.tags = []

        self._cancel_offscreen_render()
        self._cancel_refresh_job()
        if self._on_close:
            self._on_close()
        self._window = None

    def _update_stored_rectangle(self, rectangle):
        if self._offscreen_render_count is None or self._is_creating_window:
            self._stored_rect = rectangle
        if self._props.name and self._stored_rect:
            store_relative_rectangle(self._props.name, self._stored_rect)

    async def _render(self, ui: egui.Ui) -> None:
        self._apply_theme(ui)

        available_height = ui.available_height()
        frame = egui.Frame().inner_margin(INNER_MARGIN)

        async with frame.show() as content_ui:
            await self._props.render(content_ui, UIWrapper(content_ui))
        # keep track of the amount of height actually taken
        self._last_height_taken = (
            available_height - ui.available_height() + INNER_MARGIN
        )
        if self._offscreen_render_count is not None:
            self._handle_offscreen_render()
        else:
            cron.after("0ms", self._handle_successful_onscreen_render)

    def _handle_successful_onscreen_render(self):
        window, rectangle = self._get_window_with_rectangle()
        if not window:
            return

        relative_rectangle = RelativeRectangle.from_rectangle(rectangle)
        if relative_rectangle != self._stored_rect:
            self._update_stored_rectangle(relative_rectangle)

    def _handle_offscreen_render(self):
        """The window might get moved offscreen so it can be sized correctly before the user sees it. Make sure the window gets refreshed enough frames for proper auto sizing and then move it onto the screen"""
        if self._offscreen_render_count < 3:
            self._offscreen_render_count += 1
            # do this in another thread to avoid freezing Talon
            self._offscreen_render_job = cron.after("0ms", self.refresh)
        elif self._offscreen_render_count == 3:
            self._offscreen_render_count += 1
            # do this in another thread to avoid freezing Talon
            self._offscreen_render_job = cron.after(
                "0ms", self._move_window_onto_screen
            )

    def _move_window_onto_screen(self):
        window, current_rectangle = self._get_window_with_rectangle()
        if not window:
            return
        current_width = current_rectangle.width
        current_height = current_rectangle.height

        screen_rect = self._get_screen().rect
        if self._stored_rect is not None:
            absolute_stored_rectangle = self._compute_absolute_stored_rectangle()
            x = absolute_stored_rectangle.x
            y = absolute_stored_rectangle.y
        else:
            x = self._props.compute_absolute_x(screen_rect, current_width)
            y = self._props.compute_absolute_y(screen_rect, current_height)
        x, y = compute_clamped_rectangle_coordinates(
            Rect(x, y, current_width, current_height), screen_rect
        )
        window.rect = Rect(x, y, current_width, current_height)
        self._offscreen_render_count = None
        self._offscreen_render_job = None
        self.refresh()

    def _get_window_with_rectangle(self):
        """Return the current verson of the window alongside its width and height to avoid dealing with a stale version of the window is closed while this is running or during the client function"""
        window = self._window
        if not window:
            return None, None
        try:
            rectangle = self._window.rect
        except RuntimeError:
            # the window was closed
            return None, None
        return window, rectangle

    def _apply_theme(self, ui: egui.Ui) -> None:
        style = ui.style()
        visuals = style.visuals()

        # Default dark mode text is too dark.
        if visuals.dark_mode:
            visuals.override_text_color = egui.Color32.from_hex(TEXT_COLOR_DARK_MODE)
            bg_stroke_width = visuals.widgets.noninteractive.bg_stroke.width
            bg_stroke_color = egui.Color32.from_hex(OUTLINE_COLOR_DARK_MODE)
            visuals.widgets.noninteractive.bg_stroke = egui.Stroke(
                bg_stroke_width, bg_stroke_color
            )
            style.set_visuals(visuals)

        style.set_text_style(
            egui.TextStyle.Body,
            egui.FontId(
                compute_text_size(),
                egui.FontFamily.Proportional,
            ),
        )

        # Default button padding (4, 1) is too little.
        spacing = style.spacing
        spacing.button_padding = BUTTON_PADDING
        spacing.item_spacing = egui.Vec2(spacing.item_spacing.x, VERTICAL_ITEM_SPACING)
        style.spacing = spacing

        ui.set_style(style)

    def _get_screen(self):
        if self._props.screen is not None:
            return self._props.screen
        try:
            return ui.active_window().screen
        except Exception as e:
            print(f"Error getting active screen, defaulting to main screen: {e}")
            return ui.main_screen()

    def focus(self):
        if self._window:
            self._window.focus()

    def _refresh_unsafe(self):
        """This can freeze Talon's egui windows if called inside a render thread"""
        # store the window object so this code does not crash if self._window is set to none during closing after the check
        window = self._window
        if not window:
            return

        # do our own auto sizing instead of the builtin for now
        # our own detection of the height is flawed unless we allow the auto sizing first
        # so when we detect a height change, temporarily re enable auto sizing
        if self._last_height_taken is not None and self._props.will_auto_size():
            try:
                current_height = window.rect.height
                current_width = window.rect.width
            except RuntimeError:
                # runtime error here means the window was closed while this was running
                return

            # the rest of this function is safe to run if the window was closed

            if (
                self._previous_height_taken is not None
                and self._last_height_taken != self._previous_height_taken
            ):
                window.autosize = True
            else:
                window.autosize = False
                # tolerate small differences to prevent fluctuation with small text size
                # the auto sizing only overestimates, so this is acceptable
                if abs(current_height - self._last_height_taken) > INNER_MARGIN:
                    window.resize(int(current_width), int(self._last_height_taken))
            self._previous_height_taken = self._last_height_taken
        window.refresh()

    def refresh(self):
        """Refreshes the window asynchronously"""
        cron.after("0s", self._refresh_unsafe)

    def auto_size_next_frame(self):
        self._last_height_taken = None
        self._previous_height_taken = None
        window = self._window
        if window:
            window.autosize = True
