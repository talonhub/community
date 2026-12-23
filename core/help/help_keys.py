"""Helpers for the help keys window"""

from dataclasses import dataclass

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
    return ui_wrapper.concatenate_formatted_text(
        ("Say ", create_italic_text(spoken_form), " to press: ", key)
    )


def _render_key_example(
    ui, ui_wrapper, key_example, modifier_example=None, spoken_form_prefix=""
):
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
class KeyStrokeExample:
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


async def render_examples_section(
    ui, ui_wrapper, title, hash, examples, spacing_factor
):
    ui_wrapper.label_padded_with_spacing(title, spacing_factor)
    ui.label("Examples:")
    async with ui.indent(hash):
        for example in examples:
            example.render(ui, ui_wrapper)


def _get_example_from_list(source_list, preferred_value=""):
    if preferred_value:
        for key, value in source_list:
            if preferred_value == value:
                return key, value
    try:
        return source_list[0]
    except IndexError:
        return None


async def _render_command_mode_key_pressing_explanation(
    ui,
    ui_wrapper,
    letter_example,
    special_example,
    arrow_example,
    modifier_example,
    spacing_factor,
):
    ui.strong("Command Mode")
    await render_examples_section(
        ui,
        ui_wrapper,
        "You press keys by saying their spoken forms",
        "simple_examples",
        (SingleKeyExample(letter_example), SingleKeyExample(special_example)),
        spacing_factor,
    )
    await render_examples_section(
        ui,
        ui_wrapper,
        "You do a keystroke by saying the names of modifier keys and then a non-modifier key",
        "keystroke_examples",
        (
            KeyStrokeExample(letter_example, modifier_example),
            KeyStrokeExample(special_example, modifier_example),
        ),
        spacing_factor,
    )
    text_size = ui_wrapper.get_text_size()
    big_star = create_bold_text("*").size(text_size * 1.3)
    star_explanation = ' Key groups with a * must be used in a keystroke or proceeded by the word "press"'
    star_text = ui_wrapper.concatenate_formatted_text((big_star, star_explanation))
    await render_examples_section(
        ui,
        ui_wrapper,
        star_text,
        "keystroke_only_examples",
        (
            SingleKeyExample(modifier_example, spoken_form_prefix="press"),
            KeyStrokeExample(arrow_example, modifier_example),
        ),
        spacing_factor,
    )


async def _render_dictation_mode_key_pressing_explanation(
    ui, ui_wrapper, letter_example, modifier_example, spacing_factor
):
    ui.strong("Dictation Mode")
    await render_examples_section(
        ui,
        ui_wrapper,
        "You press keys in dictation mode by saying press and then the key stroke",
        "dictation_examples",
        (
            SingleKeyExample(letter_example, spoken_form_prefix="press"),
            KeyStrokeExample(
                letter_example, modifier_example, spoken_form_prefix="press"
            ),
        ),
        spacing_factor,
    )


def _render_key_pressing_wiki_key_page_section(ui, ui_wrapper, spacing_factor):
    ui.strong("See the Wiki for More Information")
    ui_wrapper.spacing(spacing_factor)
    if ui_wrapper.command_button("open Talon Wiki Pressing Keys"):
        actions.user.open_url(
            "https://talon.wiki/Basic%20Usage/basic_usage#pressing-keys"
        )


def _render_press_command_explanation(ui, ui_wrapper):
    ui.strong("Press Command")
    press_command_explanation = ui_wrapper.concatenate_formatted_text(
        (
            "In command mode, you can open this window by saying only the word ",
            create_italic_text("press"),
            " and then pausing.\nYou can then dictate any key without having to say the word press again, and the next key command closes this window.",
        )
    )
    ui.label(press_command_explanation)


async def _render_key_pressing_explanation_sections(
    ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys
):
    letter_example = _get_example_from_list(alphabet)
    modifier_example = _get_example_from_list(modifiers, "ctrl")
    special_example = _get_example_from_list(special_keys, "escape")
    arrow_example = _get_example_from_list(arrow_keys)

    spacing_factor = 0.5
    ui_wrapper.title("How to Press Keys")
    ui_wrapper.spacing()
    await _render_command_mode_key_pressing_explanation(
        ui,
        ui_wrapper,
        letter_example,
        special_example,
        arrow_example,
        modifier_example,
        spacing_factor,
    )
    ui_wrapper.spacing()
    await _render_dictation_mode_key_pressing_explanation(
        ui, ui_wrapper, letter_example, modifier_example, spacing_factor
    )
    ui_wrapper.separator_padded_with_spacing(spacing_factor)
    _render_key_pressing_wiki_key_page_section(ui, ui_wrapper, spacing_factor)
    ui_wrapper.separator_padded_with_spacing(spacing_factor)
    _render_press_command_explanation(ui, ui_wrapper)
    ui_wrapper.separator_padded_with_spacing(spacing_factor)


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
            await _render_key_pressing_explanation_sections(
                ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys
            )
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
