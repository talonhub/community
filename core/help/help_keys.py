"""Helpers for the help keys window"""

from dataclasses import dataclass

import egui
from talon import actions, settings

from ...core.gui.gui import (
    MultiTableRenderer,
    SubTableFactory,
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


def _render_key_example(
    ui, ui_wrapper, key_example, modifier_example=None, spoken_form_prefix=""
):
    """Render an example of what to say to press a key"""
    examples = [example for example in (modifier_example, key_example) if example]
    spoken_forms = [example[0] for example in examples]
    keys = [example[1] for example in examples]
    spoken_form = " ".join(spoken_forms)
    if spoken_form_prefix:
        spoken_form = f"{spoken_form_prefix} {spoken_form}"
    keystroke = "-".join(keys)
    text = _format_key_example_text(ui_wrapper, spoken_form, keystroke)
    ui.label(text)


@dataclass
class KeyCombinationExample:
    key_example: tuple[str, str] | None
    modifier_example: tuple[str, str] | None
    spoken_form_prefix: str = ""

    def render(self, ui, ui_wrapper):
        if not self.key_example or not self.modifier_example:
            return
        _render_key_example(
            ui,
            ui_wrapper,
            self.key_example,
            self.modifier_example,
            spoken_form_prefix=self.spoken_form_prefix,
        )


@dataclass
class SingleKeyExample:
    key_example: tuple[str, str] | None
    spoken_form_prefix: str = ""

    def render(self, ui, ui_wrapper):
        if not self.key_example:
            return
        _render_key_example(
            ui, ui_wrapper, self.key_example, spoken_form_prefix=self.spoken_form_prefix
        )


def _get_example_from_list(source_list, preferred_value=""):
    """Get an example from the list. Get the tuple with the preferred value if possible."""
    if preferred_value:
        for key, value in source_list:
            if preferred_value == value:
                return key, value
    try:
        return source_list[0]
    except IndexError:
        return None


class KeyPressingExplanationRenderer:
    SPACING_FACTOR = 0.5

    def __init__(
        self, ui: egui.Ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys
    ):
        self.ui = ui
        self.ui_wrapper = ui_wrapper
        self.letter_example = _get_example_from_list(alphabet)
        self.modifier_example = _get_example_from_list(modifiers, "ctrl")
        self.special_example = _get_example_from_list(special_keys, "escape")
        self.arrow_example = _get_example_from_list(arrow_keys)

    async def _render_command_mode_key_pressing_explanation(self):
        self.ui.strong("Command Mode")
        await self.render_examples_section(
            "You press keys by saying their spoken forms",
            "simple_examples",
            (
                SingleKeyExample(self.letter_example),
                SingleKeyExample(self.special_example),
            ),
        )
        await self.render_examples_section(
            "You do a keystroke by saying the names of modifier keys and then a non-modifier key",
            "keystroke_examples",
            (
                KeyCombinationExample(self.letter_example, self.modifier_example),
                KeyCombinationExample(self.special_example, self.modifier_example),
            ),
        )
        text_size = self.ui_wrapper.get_text_size()
        big_star = create_bold_text("*").size(text_size * 1.3)
        star_explanation = ' Key groups with a * must be used in a keystroke or proceeded by the word "press"'
        star_text = self.ui_wrapper.concatenate_formatted_text(
            (big_star, star_explanation)
        )
        await self.render_examples_section(
            star_text,
            "keystroke_only_examples",
            (
                SingleKeyExample(self.modifier_example, spoken_form_prefix="press"),
                KeyCombinationExample(self.arrow_example, self.modifier_example),
            ),
        )

    async def render_examples_section(self, title, hash, examples):
        self.ui_wrapper.label_padded_with_spacing(title, self.SPACING_FACTOR)
        self.ui.label("Examples:")
        async with self.ui.indent(hash):
            for example in examples:
                example.render(self.ui, self.ui_wrapper)

    async def _render_dictation_mode_key_pressing_explanation(self):
        self.ui.strong("Dictation Mode")
        await self.render_examples_section(
            "You press keys in dictation mode by saying press and then the key stroke",
            "dictation_examples",
            (
                SingleKeyExample(self.letter_example, spoken_form_prefix="press"),
                KeyCombinationExample(
                    self.letter_example,
                    self.modifier_example,
                    spoken_form_prefix="press",
                ),
            ),
        )

    def _render_key_pressing_wiki_key_page_section(self):
        self.ui.strong("See the Wiki for More Information")
        self.ui_wrapper.spacing(self.SPACING_FACTOR)
        if self.ui_wrapper.command_button("open Talon Wiki Pressing Keys"):
            actions.user.open_url(
                "https://talon.wiki/Basic%20Usage/basic_usage#pressing-keys"
            )

    def _render_press_command_explanation(self):
        self.ui.strong("Press Command")
        press_command_explanation = self.ui_wrapper.concatenate_formatted_text(
            (
                "In command mode, you can open this window by saying only the word ",
                create_italic_text("press"),
                " and then pausing.\nYou can then dictate any key without having to say the word press again, and the next key command closes this window.",
            )
        )
        self.ui.label(press_command_explanation)

    async def _render_key_pressing_explanation_sections(self):
        self.ui_wrapper.title("How to Press Keys")
        self.ui_wrapper.spacing()
        await self._render_command_mode_key_pressing_explanation()
        self.ui_wrapper.spacing()
        await self._render_dictation_mode_key_pressing_explanation()
        self.ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)
        self._render_key_pressing_wiki_key_page_section()
        self.ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)
        self._render_press_command_explanation()
        self.ui_wrapper.separator_padded_with_spacing(self.SPACING_FACTOR)

    async def render(self):
        await self._render_key_pressing_explanation_sections()


async def render_key_pressing_explanation(
    ui, ui_wrapper, page_scroller, alphabet, modifiers, special_keys, arrow_keys
):
    row_size = ui_wrapper.get_label_row_size()
    page_size = settings.get("user.help_max_command_lines_per_page")
    maximum_height = compute_table_height(
        row_size, ui_wrapper.get_item_spacing(), page_size + 5
    )

    async with ui.scope() as scope, scope.style_mut() as style:
        make_scrollbar_always_visible(style)
        async with create_scroll_area(maximum_height).show() as scroll_ui:
            scroll_delta = page_scroller.consume_delta()
            scroll_scroll_area(scroll_ui, scroll_delta)
            renderer = KeyPressingExplanationRenderer(
                ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys
            )
            await renderer.render()
            is_scrollbar_needed = does_scroll_area_need_scrollbar(scroll_ui)
    return is_scrollbar_needed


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
    table_renderer = MultiTableRenderer(
        ui,
        ui_wrapper,
        secondary_scrollers,
        page_size,
        max_column_length=20,
    )

    columns = [
        [
            sub_table_factory.create(
                "user.modifier_key", "modifier", "Modifier Keys*", modifiers
            ),
            sub_table_factory.create(
                "user.arrow_key", "arrow", "Arrow Keys*", arrow_keys
            ),
            sub_table_factory.create("user.number_key", "number", "Number Keys*"),
        ],
        [
            sub_table_factory.create(
                "user.special_key", "special", "Special Keys", special_keys
            ),
            sub_table_factory.create("user.function_key", "function", "Function Keys"),
        ],
        [sub_table_factory.create("user.keypad_key", "keypad", "Keypad Keys")],
        [sub_table_factory.create("user.letter", "letter", "Letter Keys", alphabet)],
        [sub_table_factory.create("user.symbol_key", "symbol", "Symbol Keys")],
    ]
    await table_renderer.render_columns(columns, height)
