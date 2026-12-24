"""Helpers for the help keys window"""

from dataclasses import dataclass

import egui
from talon import actions, settings

from ...core.gui.gui import (
    MultiTableRenderer,
    SubTableFactory,
    compute_key_value_pair_list_from_talon_list,
    compute_table_height,
    create_bold_text,
    create_italic_text,
    create_scroll_area,
    does_scroll_area_need_scrollbar,
    make_scrollbar_always_visible,
    scroll_scroll_area,
)


def _format_key_example_text(ui_wrapper, spoken_form, key):
    """This formats the text for an example of what to say to press a key"""
    return ui_wrapper.concatenate_formatted_text(
        ("Say ", create_italic_text(spoken_form), " to press: ", key)
    )


@dataclass
class MissingList:
    """Used to indicate that a list is missing or has no contents"""

    name: str


@dataclass
class KeystrokeExample:
    """Represents an example of a keystroke with a key and optional modifier. An example key is represented as a (spoken form, key) pair or a MissingList object if the source key list is not available"""

    key_example: tuple[str, str] | MissingList
    modifier_example: tuple[str, str] | None | MissingList = None
    spoken_form_prefix: str = ""

    def get_missing_list_names(self):
        return [
            e.name
            for e in (self.key_example, self.modifier_example)
            if isinstance(e, MissingList)
        ]

    def has_required_information(self):
        return len(self.get_missing_list_names()) == 0


class TalonList:
    __slots__ = ("list_name", "pairs")

    def __init__(self, list_name: str):
        self.pairs = compute_key_value_pair_list_from_talon_list(list_name)
        self.list_name = list_name


def create_talon_lists(names):
    return [TalonList(name) for name in names]


def _get_example_from_list(talon_list, preferred_value=""):
    source_list = talon_list.pairs
    if preferred_value:
        for key, value in source_list:
            if preferred_value == value:
                return key, value
    if source_list:
        return source_list[0]
    return MissingList(talon_list.list_name)


class KeyPressingExplanationRenderer:
    SPACING_FACTOR = 0.5

    __slots__ = (
        "_modifier_example",
        "_special_example",
        "needed_scrollbar",
        "_arrow_example",
        "_ui",
        "_ui_wrapper",
        "_letter_example",
    )

    def __init__(
        self, ui: egui.Ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys
    ):
        self._ui = ui
        self._ui_wrapper = ui_wrapper
        self._letter_example = _get_example_from_list(alphabet)
        self._modifier_example = _get_example_from_list(modifiers, "ctrl")
        self._special_example = _get_example_from_list(special_keys, "escape")
        self._arrow_example = _get_example_from_list(arrow_keys)
        self.needed_scrollbar = False

    async def _render_missing_list_names(self, examples):
        missing_names = set()
        for e in examples:
            if not e.has_required_information():
                missing_names.update(e.get_missing_list_names())

        if missing_names:
            prefix = "Could not show some examples: could not find list"
            if len(missing_names) > 1:
                prefix += "s"
            missing_list_warning_text = f"{prefix} {','.join(missing_names)}"
            await self._ui_wrapper.warning_text(missing_list_warning_text)

    def _render_example(self, example: KeystrokeExample):
        """Render an example of what to say to press a key"""
        if missing_lists := example.get_missing_list_names():
            raise ValueError(
                f"Tried to render key example with missing lists: {', '.join(missing_lists)}"
            )
        if example.modifier_example:
            examples = (example.modifier_example, example.key_example)
        else:
            examples = (example.key_example,)
        spoken_forms = [example[0] for example in examples]
        keys = [example[1] for example in examples]
        spoken_form = " ".join(spoken_forms)
        if example.spoken_form_prefix:
            spoken_form = f"{example.spoken_form_prefix} {spoken_form}"
        keystroke = "-".join(keys)
        text = _format_key_example_text(self._ui_wrapper, spoken_form, keystroke)
        self._ui.label(text)

    async def _render_examples_section(self, title, hash, examples):
        self._ui_wrapper.label_padded_with_spacing(title, self.SPACING_FACTOR)
        await self._render_missing_list_names(examples)
        if all(not e.has_required_information() for e in examples):
            return
        self._ui.label("Examples:")
        async with self._ui.indent(hash):
            for example in examples:
                if not example.has_required_information():
                    continue
                self._render_example(example)

    async def _render_command_mode_key_pressing_explanation(self):
        self._ui.strong("Command Mode")
        await self._render_examples_section(
            "You press keys by saying their spoken forms",
            "simple_examples",
            (
                KeystrokeExample(self._letter_example),
                KeystrokeExample(self._special_example),
            ),
        )
        await self._render_examples_section(
            "You do a keystroke by saying the names of modifier keys and then a non-modifier key",
            "keystroke_examples",
            (
                KeystrokeExample(self._letter_example, self._modifier_example),
                KeystrokeExample(self._special_example, self._modifier_example),
            ),
        )
        text_size = self._ui_wrapper.get_text_size()
        big_star = create_bold_text("*").size(text_size * 1.3)
        star_explanation = ' Key groups with a * must be used in a keystroke or proceeded by the word "press"'
        star_text = self._ui_wrapper.concatenate_formatted_text(
            (big_star, star_explanation)
        )
        await self._render_examples_section(
            star_text,
            "keystroke_only_examples",
            (
                KeystrokeExample(self._modifier_example, spoken_form_prefix="press"),
                KeystrokeExample(self._arrow_example, self._modifier_example),
            ),
        )

    async def _render_dictation_mode_key_pressing_explanation(self):
        self._ui.strong("Dictation Mode")
        await self._render_examples_section(
            "You press keys in dictation mode by saying press and then the key stroke",
            "dictation_examples",
            (
                KeystrokeExample(self._letter_example, spoken_form_prefix="press"),
                KeystrokeExample(
                    self._letter_example,
                    self._modifier_example,
                    spoken_form_prefix="press",
                ),
            ),
        )

    def _render_key_pressing_wiki_key_page_section(self):
        self._ui.strong("See the Wiki for More Information")
        self._ui_wrapper.spacing(self.SPACING_FACTOR)
        if self._ui_wrapper.command_button("open Talon Wiki Pressing Keys"):
            actions.user.open_url(
                "https://talon.wiki/Basic%20Usage/basic_usage#pressing-keys"
            )

    def _render_press_command_explanation(self):
        self._ui.strong("Press Command")
        press_command_explanation = self._ui_wrapper.concatenate_formatted_text(
            (
                "In command mode, you can open this window by saying only the word ",
                create_italic_text("press"),
                " and then pausing.\nYou can then dictate any key without having to say the word press again, and the next key command closes this window.",
            )
        )
        self._ui.label(press_command_explanation)

    async def _render_key_pressing_explanation_sections(self):
        self._ui_wrapper.title("How to Press Keys")
        self._ui_wrapper.spacing()
        await self._render_command_mode_key_pressing_explanation()
        self._ui_wrapper.spacing()
        await self._render_dictation_mode_key_pressing_explanation()
        self._ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)
        self._render_key_pressing_wiki_key_page_section()
        self._ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)
        self._render_press_command_explanation()
        self._ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)

    async def render(self, page_scroller):
        row_size = self._ui_wrapper.get_label_row_size()
        page_size = settings.get("user.help_max_command_lines_per_page")
        maximum_height = compute_table_height(
            row_size, self._ui_wrapper.get_item_spacing(), page_size + 5
        )

        async with self._ui.scope() as scope, scope.style_mut() as style:
            make_scrollbar_always_visible(style)
            async with create_scroll_area(maximum_height).show() as scroll_ui:
                scroll_delta = page_scroller.consume_delta()
                scroll_scroll_area(scroll_ui, scroll_delta)
                await self._render_key_pressing_explanation_sections()
                self.needed_scrollbar = does_scroll_area_need_scrollbar(scroll_ui)


@dataclass
class KeyList:
    list_name: str
    pairs: list | None = None
    use_asterisk_for_title: bool = False

    def compute_sub_table_properties(self):
        base_name = self.list_name.removeprefix("user.").removesuffix("_key")
        title_postfix = "*" if self.use_asterisk_for_title else ""
        title = f"{base_name.capitalize()} Keys{title_postfix}"
        return (self.list_name, base_name, title, self.pairs)


async def render_key_lists(
    ui,
    ui_wrapper,
    secondary_scrollers,
    height,
    alphabet,
    modifiers,
    special_keys,
    arrow_keys,
):
    page_size = settings.get("user.help_max_command_lines_per_page")

    sub_table_factory = SubTableFactory(
        ["Spoken Form", "Key"],
        ui,
        ui_wrapper,
        max_column_length=20,
    )

    def _create_sub_table(list_name, pairs=None, use_asterisk_for_title=False):
        base_name = list_name.removeprefix("user.").removesuffix("_key")
        title_postfix = "*" if use_asterisk_for_title else ""
        title = f"{base_name.capitalize()} Keys{title_postfix}"
        return sub_table_factory.create(list_name, base_name, title, pairs)

    def _create_sub_table_from_talon_list(talon_list, use_asterisk_for_title=False):
        return _create_sub_table(
            talon_list.list_name, talon_list.pairs, use_asterisk_for_title
        )

    table_renderer = MultiTableRenderer(
        ui,
        ui_wrapper,
        secondary_scrollers,
        page_size,
        max_column_length=20,
    )

    # split across columns so that every list is completely visible with default values and default page size
    columns = [
        # put every list with an asterisk in the same column
        [
            _create_sub_table_from_talon_list(modifiers, use_asterisk_for_title=True),
            _create_sub_table_from_talon_list(arrow_keys, use_asterisk_for_title=True),
            _create_sub_table("user.number_key", use_asterisk_for_title=True),
        ],
        # the default function key spoken forms are just f number.
        # most users will probably figure that out from glancing at the first few items,
        # so that is a good list to put on the bottom of a column (where it is more likely to have its page size reduced)
        # because reducing the number of items will hide less information than with the other lists
        [
            _create_sub_table_from_talon_list(special_keys),
            _create_sub_table("user.function_key"),
        ],
        [_create_sub_table("user.keypad_key")],
        [_create_sub_table_from_talon_list(alphabet)],
        [_create_sub_table("user.symbol_key")],
    ]
    await table_renderer.render_columns(columns, height)
