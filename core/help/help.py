import math
import re
from collections import defaultdict
from collections.abc import Iterable
from typing import Any, Optional
from dataclasses import dataclass, field

from talon import Context, Module, actions, imgui, registry, settings

import egui

from ...core.gui.gui import (
    PageScroller,
    SimpleScroller,
    Table,
    TextRow,
    UIWrapper,
    compute_table_height,
    create_bold_text,
    create_italic_text,
    does_scroll_area_need_scrollbar,
    open_gui,
    scroll_scroll_area,
    make_scrollbar_always_visible,
    create_max_height_scroll_area
)

mod = Module()
mod.list("help_contexts", desc="list of available contexts")
mod.list("help_key_list_name", desc="The name of a key list rendered by the help system")
mod.tag("help_open", "tag for commands that are available only when help is visible")
mod.tag("unprefixed_key_presses", desc="The user can dictate any keystroke without having to say a prefix first")
mod.setting(
    "help_max_contexts_per_page",
    type=int,
    default=20,
    desc="The maximum number of contexts to display per page in help",
)
mod.setting(
    "help_max_command_lines_per_page",
    type=int,
    default=50,
    desc="The maximum number of lines of commands to display per page in help",
)
mod.setting(
    "help_sort_contexts_by_specificity",
    type=bool,
    default=True,
    desc="Sort contexts by specificity before sorting alphabetically. Otherwise, contexts are just sorted alphabetically.",
)

ctx = Context()
key_help_ctx = Context()
# context name -> commands
context_command_map = {}

# rule word -> Set[(context name, rule)]
rule_word_map: dict[str, set[tuple[str, str]]] = defaultdict(set)
search_phrase = None

# context name -> actual context
context_map = {}

current_context_page = 1
# sorted list of diplay names
sorted_display_list = []
# display names -> context name
display_name_to_context_name_map = {}
selected_context = None
selected_context_page = 1

total_page_count = 1

cached_active_contexts = set()

live_update = True
show_enabled_contexts_only = False

selected_list = None
current_list_page = 1

# used for programmatic scrolling with egui
page_scroller: PageScroller | SimpleScroller | None = None
# this is being used for the egui migrated guis
current_gui = None
minimum_column_sizes = None
allow_unprefixed_keypress = False


def update_minimum_column_sizes(new_sizes: list[float]):
    global minimum_column_sizes
    old = minimum_column_sizes
    minimum_column_sizes = new_sizes
    # if the width changes, then auto size again
    # the last attempt at having the GUI internally auto size on encountering a width change failed
    if old != minimum_column_sizes and current_gui:
        current_gui.auto_size_next_frame()
    return minimum_column_sizes

def update_minimum_column_sizes_from_table(table: Table, ui_wrapper):
    new_sizes = table.get_max_column_widths(ui_wrapper)
    return update_minimum_column_sizes(new_sizes)

def update_title():
    global live_update
    global show_enabled_contexts_only

    if live_update:
        if gui_context_help.showing:
            if selected_context is None:
                refresh_context_command_map(show_enabled_contexts_only)
            else:
                update_active_contexts_cache(registry.last_active_contexts)
        if gui_operators.showing:
            update_operators_text()


@open_gui(y=0)
async def gui_formatters(ui, ui_wrapper):
    global formatters_words
    if formatters_reformat:
        ui_wrapper.title("re-formatters help")
    else:
        ui_wrapper.title("formatters help")

    row_size = ui_wrapper.get_label_row_size()
    column_titles = ["Spoken Form", "Example"]
    table = Table(column_titles, MAX_COLUMN_LENGTH_FOR_HELP_LIST)
    table.add_text_rows(list(formatters_words.items()))
    minimum_column_sizes = update_minimum_column_sizes_from_table(table, ui_wrapper)

    if table.has_rows():
        await ui_wrapper.render_table(
            table,
            row_height=row_size,
            id_salt="help_list",
            minimum_column_sizes=minimum_column_sizes,
            minimum_width=ui_wrapper.get_remaining_width_excluding_margin(),
        )

    ui_wrapper.spacing()
    ui.label("* prose formatter")
    ui_wrapper.spacing()
    add_help_close_button(ui_wrapper)


OPERATORS_MAX_COLUMN_LENGTH = 40


def _add_rows_for_operator(table, prefix, operator_name, description):
    postfix = "" if description else "*"
    operator_name_text = f"    {prefix} {operator_name}{postfix}"
    columns = [operator_name_text]
    rich_text_functions = [create_italic_text]
    if description:
        columns.append(description)
        rich_text_functions.append(None)
    table.add_row(TextRow(columns, rich_text_functions=rich_text_functions))


def _compute_operator_description(operator):
    # If the operator is implemented as text insertion,
    # display the operator text
    if isinstance(operator, str):
        return operator
    # If a documentation string is available, use that
    if doc_string := getattr(operator, "__doc__", None):
        return doc_string
    # Otherwise display the operator name from list
    return ""


def _add_rows_for_operator_category_header(table, name):
    row_text = f"{name} operators:"
    table.add_row(TextRow((row_text,), rich_text_functions=(create_bold_text,)))


def _add_missing_text_implementation_footnote(table):
    row_text = "* operator is implemented as a function call and cannot be displayed"
    table.add_row(TextRow((row_text,), rich_text_functions=(create_bold_text,)))


def _compute_operator_list_names_with_prefixes():
    # Associate the names of the operator lists with the corresponding prefix
    op_list_names = ["array", "assignment", "lambda", "math", "pointer"]
    names_with_prefix = [(name, "op") for name in op_list_names]
    names_with_prefix += [("math_comparison", "is"), ("bitwise", "(bit | bitwise)")]
    names_with_prefix.sort()
    return names_with_prefix


def update_operators_text():
    """For operators implemented for the active language, map spoken forms including operator prefix to
    the operator text for operators implemented as text insertion
    or an asterisk for operators implemented as a function call.
    """
    global operators_text
    try:
        operators = actions.user.code_get_operators()
        names_with_prefix = _compute_operator_list_names_with_prefixes()

        # Fill in the table by iterating over the operator lists
        table = Table([""] * 2, OPERATORS_MAX_COLUMN_LENGTH)
        has_operator_without_text_implementation = False
        for name, prefix in names_with_prefix:
            operators_list = actions.user.talon_get_active_registry_list(
                "user.code_operators_" + name
            )
            has_added_first_list_item = False
            for operator_name, operator_text in sorted(operators_list.items()):
                # Only display operators implemented for the active language
                if operator_text in operators:
                    # Only add the header if an item in the list is defined in operators
                    if not has_added_first_list_item:
                        _add_rows_for_operator_category_header(table, name)
                        has_added_first_list_item = True
                    operator = operators.get(operator_text)
                    description = _compute_operator_description(operator)
                    _add_rows_for_operator(table, prefix, operator_name, description)
                    if not description:
                        has_operator_without_text_implementation = True

        if has_operator_without_text_implementation:
            _add_missing_text_implementation_footnote(table)
        page_scroller.page_size = settings.get("user.help_max_command_lines_per_page")
        operators_text = table
    # This exception will get raised if there is no operators object defined in the active context
    except NotImplementedError:
        operators_text = None


def add_help_close_button(ui_wrapper):
    if ui_wrapper.command_button("Help close"):
        actions.user.help_hide()


def add_page_navigation_buttons(ui_wrapper, scroller):
    if not scroller:
        return

    if ui_wrapper.command_button("Help next"):
        scroller.page_down()

    if ui_wrapper.command_button("Help previous"):
        scroller.page_up()


@open_gui(y=0, refresh_period="500ms")
async def gui_operators(ui, ui_wrapper):
    global operators_text
    title = "Help: Operators"
    ui_wrapper.header(title)

    if operators_text is None or not operators_text.has_rows():
        ui.separator()
        ui.label(
            "There is no active programming language when you opened this menu\nor the language does not have operator support."
        )
    else:
        row_size = ui_wrapper.get_label_row_size()
        maximum_height = compute_table_height(
            row_size, ui_wrapper.get_item_spacing(), page_scroller.page_size
        )
        minimum_column_sizes = update_minimum_column_sizes_from_table(operators_text, ui_wrapper)

        await ui_wrapper.render_table(
            table_info=operators_text,
            maximum_height=maximum_height,
            row_height=row_size,
            id_salt="help_operators",
            scroller=page_scroller,
            minimum_column_sizes=minimum_column_sizes,
            minimum_width=ui_wrapper.get_remaining_width_excluding_margin(),
        )

    ui_wrapper.spacing()
    async with ui.horizontal_wrapped():
        add_help_close_button(ui_wrapper)
        if operators_text and len(operators_text) > page_scroller.page_size:
            add_page_navigation_buttons(ui_wrapper, page_scroller)


def format_context_title(context_name: str) -> str:
    global cached_active_contexts
    return "{} [{}]".format(
        context_name,
        (
            "ACTIVE"
            if context_map.get(context_name) in cached_active_contexts
            else "INACTIVE"
        ),
    )


def format_context_button(index: int, context_label: str, context_name: str) -> str:
    global cached_active_contexts
    global show_enabled_contexts_only
    should_show_asterisk: bool = (
        not show_enabled_contexts_only
        and context_map.get(context_name) in cached_active_contexts
    )
    postfix: str = "*" if should_show_asterisk else ""

    return f"help {index}. {context_label}{postfix}"


# translates 1-based index -> actual index in sorted_context_map_keys
def get_context_page(index: int) -> int:
    return math.ceil(index / settings.get("user.help_max_contexts_per_page"))


def get_total_context_pages() -> int:
    return math.ceil(
        len(sorted_display_list) / settings.get("user.help_max_contexts_per_page")
    )


def get_current_context_page_length() -> int:
    start_index = (current_context_page - 1) * settings.get(
        "user.help_max_contexts_per_page"
    )
    return len(
        sorted_display_list[
            start_index : start_index + settings.get("user.help_max_contexts_per_page")
        ]
    )


def get_command_line_count(command: tuple[str, str]) -> int:
    """This should be kept in sync with draw_commands"""
    _, body = command
    lines = len(body.split("\n"))
    if lines == 1:
        return 1
    return lines + 1


def get_pages(item_line_counts: list[int]) -> list[int]:
    """Given some set of indivisible items with given line counts,
    return the page number each item should appear on.

    If an item will cross a page boundary, it is moved to the next page,
    so that pages may be shorter than the maximum lenth, but not longer. The only
    exception is when an item is longer than the maximum page length, in which
    case that item will be placed on a longer page.
    """
    current_page_line_count = 0
    current_page = 1
    pages = []
    for line_count in item_line_counts:
        if line_count + current_page_line_count > settings.get(
            "user.help_max_command_lines_per_page"
        ):
            if current_page_line_count == 0:
                # Special case, render a larger page.
                page = current_page
                current_page_line_count = 0
            else:
                page = current_page + 1
                current_page_line_count = line_count
            current_page += 1
        else:
            current_page_line_count += line_count
            page = current_page
        pages.append(page)
    return pages


@imgui.open(y=0)
def gui_context_help(gui: imgui.GUI):
    global context_command_map
    global current_context_page
    global selected_context
    global selected_context_page
    global sorted_display_list
    global show_enabled_contexts_only
    global cached_active_contexts
    global total_page_count
    global search_phrase

    # if no selected context, draw the contexts
    if selected_context is None and search_phrase is None:
        total_page_count = get_total_context_pages()

        if not show_enabled_contexts_only:
            gui.text(
                f"Help: All ({current_context_page}/{total_page_count}) (* = active)"
            )
        else:
            gui.text(
                f"Help: Active Contexts Only ({current_context_page}/{total_page_count})"
            )

        gui.line()

        current_item_index = 1
        current_selection_index = 1
        current_group = ""
        for display_name, group, _ in sorted_display_list:
            target_page = get_context_page(current_item_index)
            context_name = display_name_to_context_name_map[display_name]
            if current_context_page == target_page:
                if current_group != group:
                    if current_group:
                        gui.line()
                    gui.text(f"{group}:")
                    current_group = group

                button_name = format_context_button(
                    current_selection_index,
                    display_name,
                    context_name,
                )

                if gui.button(button_name):
                    selected_context = context_name
                current_selection_index = current_selection_index + 1

            current_item_index += 1

        if total_page_count > 1:
            gui.spacer()
            if gui.button("Help next"):
                actions.user.help_next()

            if gui.button("Help previous"):
                actions.user.help_previous()

    # if there's a selected context, draw the commands for it
    else:
        if selected_context is not None:
            draw_context_commands(gui)
        elif search_phrase is not None:
            draw_search_commands(gui)

        gui.spacer()
        if total_page_count > 1:
            if gui.button("Help next"):
                actions.user.help_next()

            if gui.button("Help previous"):
                actions.user.help_previous()

        if gui.button("Help return"):
            actions.user.help_return()

    if gui.button("Help refresh"):
        actions.user.help_refresh()

    if gui.button("Help close"):
        actions.user.help_hide()


def draw_context_commands(gui: imgui.GUI):
    global selected_context
    global total_page_count
    global selected_context_page

    context_title = format_context_title(selected_context)
    title = f"Context: {context_title}"
    commands = context_command_map[selected_context].items()
    item_line_counts = [get_command_line_count(command) for command in commands]
    pages = get_pages(item_line_counts)
    total_page_count = max(pages, default=1)
    draw_commands_title(gui, title)

    filtered_commands = [
        command
        for command, page in zip(commands, pages, strict=False)
        if page == selected_context_page
    ]

    draw_commands(gui, filtered_commands)


def draw_search_commands(gui: imgui.GUI):
    global search_phrase
    global total_page_count
    global cached_active_contexts
    global selected_context_page

    title = f"Search: {search_phrase}"
    commands_grouped = get_search_commands(search_phrase)

    sorted_commands_grouped = sorted(
        commands_grouped.items(),
        key=lambda item: context_map[item[0]] not in cached_active_contexts,
    )

    # flatten to individual commands so get_pages applies the limit per-command, not per-context group
    flat_commands = []
    item_line_counts = []
    for context, commands in sorted_commands_grouped:
        for i, command in enumerate(commands):
            flat_commands.append((context, command))
            # add header overhead (title + separator + spacer) once per context group
            item_line_counts.append(
                get_command_line_count(command) + (3 if i == 0 else 0)
            )
    pages = get_pages(item_line_counts)
    total_page_count = max(pages, default=1)

    draw_commands_title(gui, title)

    current_context = None
    for (context, command), page in zip(flat_commands, pages, strict=True):
        if page != selected_context_page:
            continue
        if context != current_context:
            if current_context is not None:
                gui.spacer()
            gui.text(format_context_title(context))
            gui.line()
            current_context = context
        draw_command(gui, command)


def get_search_commands(phrase: str) -> dict[str, tuple[str, str]]:
    global rule_word_map
    tokens = search_phrase.split(" ")

    viable_commands = rule_word_map[tokens[0]]
    for token in tokens[1:]:
        viable_commands &= rule_word_map[token]

    # sets have no stable sort order, unlike dicts
    viable_commands = list(viable_commands)
    viable_commands.sort()

    commands_grouped = defaultdict(list)
    for context, rule in viable_commands:
        command = context_command_map[context][rule]
        commands_grouped[context].append((rule, command))

    return commands_grouped


def draw_commands_title(gui: imgui.GUI, title: str):
    global selected_context_page
    global total_page_count

    gui.text(f"{title} ({selected_context_page}/{total_page_count})")
    gui.line()


def draw_command(gui: imgui.GUI, command: tuple[str, str]):
    key, val = command
    val = val.split("\n")
    if len(val) > 1:
        gui.text(f"{key}:")
        for line in val:
            gui.text(f"    {line}")
    else:
        gui.text(f"{key}: {val[0]}")


def draw_commands(gui: imgui.GUI, commands: Iterable[tuple[str, str]]):
    for command in commands:
        draw_command(gui, command)


def reset():
    global current_context_page
    global sorted_display_list
    global selected_context
    global search_phrase
    global selected_context_page
    global show_enabled_contexts_only
    global display_name_to_context_name_map
    global selected_list
    global operators_text
    global current_list_page
    global page_scroller
    global current_gui
    global allow_unprefixed_keypress

    current_context_page = 1
    sorted_display_list = []
    selected_context = None
    search_phrase = None
    selected_context_page = 1
    show_enabled_contexts_only = False
    display_name_to_context_name_map = {}
    selected_list = None
    operators_text = None
    current_list_page = 1
    page_scroller = None
    current_gui = None
    allow_unprefixed_keypress = False


def update_active_contexts_cache(active_contexts):
    # print("update_active_contexts_cache")
    global cached_active_contexts
    cached_active_contexts = active_contexts


def refresh_context_command_map(enabled_only=False):
    """Update information on command contexts
    enabled_only: indicates if only active contexts should be considered"""
    active_contexts = registry.last_active_contexts
    active_context_cache = set()

    local_context_map = {}
    local_display_name_to_context_name_map = {}
    local_context_command_map = {}
    cached_context_names = {}

    for context_name, context in registry.contexts.items():
        splits = context_name.split(".")
        if splits[-1] != "talon" or (enabled_only and context not in active_contexts):
            continue
        current_context_map = {
            str(val.rule.rule): val.script.code
            for command_alias, val in context.commands.items()
            if not enabled_only or command_alias in registry.commands
        }
        if not current_context_map:
            continue
        if context in active_contexts and is_any_context_command_active(context):
            active_context_cache.add(context)

        local_context_command_map[context_name] = current_context_map

        display_name = splits[-2].replace("_", " ")
        update_spoken_forms(cached_context_names, display_name, context_name)

        # the last entry will contain no symbols
        local_display_name_to_context_name_map[display_name] = context_name
        local_context_map[context_name] = context

    # Update all the global state after we've performed our calculations
    global context_map
    global context_command_map
    global sorted_display_list
    global show_enabled_contexts_only
    global display_name_to_context_name_map
    global rule_word_map

    context_map = local_context_map
    context_command_map = local_context_command_map
    sorted_display_list = get_sorted_display_keys(
        local_context_map,
        local_display_name_to_context_name_map,
    )
    show_enabled_contexts_only = enabled_only
    display_name_to_context_name_map = local_display_name_to_context_name_map
    rule_word_map = refresh_rule_word_map(local_context_command_map)

    ctx.lists["user.help_contexts"] = cached_context_names
    update_active_contexts_cache(active_context_cache)


def update_spoken_forms(
    context_spoken_forms: dict[str, str], display_name: str, context_name: str
):
    """Compute spoken forms for a display name and then update context_spoken_forms
    to map those spoken forms to the context name"""
    spoken_forms = actions.user.create_spoken_forms(
        display_name,
        generate_subsequences=False,
    )

    for spoken_form in spoken_forms:
        context_spoken_forms[spoken_form] = context_name


def is_any_context_command_active(context) -> bool:
    """Returns if any command in the context is active"""
    return any(command_alias in registry.commands for command_alias in context.commands)


def get_sorted_display_keys(
    context_map: dict[str, Any],
    display_name_to_context_name_map: dict[str, str],
):
    if settings.get("user.help_sort_contexts_by_specificity"):
        return get_sorted_keys_by_context_specificity(
            context_map,
            display_name_to_context_name_map,
        )
    return [
        (display_name, "", 0)
        for display_name in sorted(display_name_to_context_name_map.keys())
    ]


def get_sorted_keys_by_context_specificity(
    context_map: dict[str, Any],
    display_name_to_context_name_map: dict[str, str],
) -> list[tuple[str, str, int]]:
    def get_group(display_name) -> tuple[str, str, int]:
        try:
            context_name = display_name_to_context_name_map[display_name]
            context = context_map[context_name]
            keys = context._match.keys()
            if any(key for key in keys if key.startswith("app.")):
                return (display_name, "Application-specific", 2)
            if keys:
                return (display_name, "Context-dependent", 1)
            return (display_name, "Global", 0)
        except:
            return (display_name, "", 0)

    grouped_list = [
        get_group(display_name) for display_name in display_name_to_context_name_map
    ]
    return sorted(
        grouped_list,
        key=lambda item: (-item[2], item[0]),
    )


def refresh_rule_word_map(context_command_map):
    rule_word_map = defaultdict(set)

    for context_name, commands in context_command_map.items():
        for rule in commands:
            tokens = {token for token in re.split(r"\W+", rule) if token.isalpha()}
            for token in tokens:
                rule_word_map[token].add((context_name, rule))

    return rule_word_map


events_registered = False


def register_events(register: bool):
    global events_registered
    if register:
        if not events_registered and live_update:
            events_registered = True
            # registry.register('post:update_contexts', contexts_updated)
            registry.register("update_commands", commands_updated)
    else:
        events_registered = False
        # registry.unregister('post:update_contexts', contexts_updated)
        registry.unregister("update_commands", commands_updated)


def hide_all_help_guis(block_until_hidden=False):
    egui_windows = (gui_formatters, gui_list_help, gui_operators, gui_help_keys)

    for egui_window in egui_windows:
        egui_window.hide()
    gui_context_help.hide()

    if block_until_hidden:
        for egui_window in egui_windows:
            egui_window.wait_for_hide_to_finish()


MAX_COLUMN_LENGTH_FOR_HELP_LIST = 40
LIST_KEY_HEADER = "Spoken Form"
LIST_VALUE_HEADER = "Value"

def _get_list_description(name):
    return registry.decls.lists[name].desc

async def _render_talon_list(ui, ui_wrapper, title, list_name, scroller, column_titles, page_size, talon_list=None, update_global_column_sizes=False, minimum_width=None, add_page_title=False, max_column_length=None, table=None, minimum_column_sizes=None) -> Table:
    """Renders a Talon list
    title is displayed above the list
    list_name is the name of the list
    scroller is the table page scroller
    column_titles is a list of titles to display in the column headers
    page_size is the number of rows per page
    talon_list is the Talon list itself. Provide this if already retrieved for consistency
    update_global_column_sizes decides if this should update the global column sizes
    minimum_width is the amount of width the table should fill
    add_page_title decides if the title should be for the entire page
    max_column_length is an optional override for the max character length for each column
    table optionally provides the table to render upfront

    returns: the constructed table for the list. 
    """

    if max_column_length is None:
        max_column_length = MAX_COLUMN_LENGTH_FOR_HELP_LIST
        

    # Extract description from list declaration, i.e. mod.list(..., desc=...))
    if (desc := _get_list_description(list_name)) is not None:
        subtitle = desc
    else:
        subtitle = ""
    
    if add_page_title:
        ui_wrapper.title(title, subtitle)
    else:
        ui_wrapper.header(title)
        ui.strong(subtitle)

    # setup paging handling
    scroller.page_size = page_size
    row_size = ui_wrapper.get_label_row_size()
    maximum_height = compute_table_height(
        row_size, ui_wrapper.get_item_spacing(), page_size
    )

    # get the list
    if not talon_list:
        talon_list = _compute_key_value_pair_list_from_talon_list(list_name)

    # set up the table
    if not table:
        table = Table(column_titles, max_column_length)
        table.add_text_rows(talon_list)
    if update_global_column_sizes:
        if minimum_column_sizes:
            update_minimum_column_sizes(minimum_column_sizes)
        else:
            minimum_column_sizes = update_minimum_column_sizes_from_table(table, ui_wrapper)
    elif not minimum_column_sizes:
        minimum_column_sizes = table.get_max_column_widths(ui_wrapper)
    
    if not minimum_width:
        minimum_width = ui_wrapper.get_remaining_width_excluding_margin()

    # show the rows in a table
    if table.has_rows():
        await ui_wrapper.render_table(
            table,
            maximum_height=maximum_height,
            row_height=row_size,
            id_salt="help_list_" + list_name,
            scroller=scroller,
            minimum_column_sizes=minimum_column_sizes,
            minimum_width=minimum_width,
        )

    return table




@open_gui(y=0, refresh_period="500ms")
async def gui_list_help(ui, ui_wrapper):
    global selected_list
    global page_scroller

    # clicking the close button forces a refresh even though we are closing this gui.
    # #If we are closing this list, just return
    if not selected_list:
        return

    title = f"List: {selected_list}"
    column_titles = [LIST_KEY_HEADER, LIST_VALUE_HEADER]
    page_size = settings.get("user.help_max_command_lines_per_page")

    table = await _render_talon_list(ui, ui_wrapper, title, selected_list, page_scroller, column_titles, page_size, update_global_column_sizes=True)

    ui_wrapper.spacing()

    # show navigation buttons. these are arranged horizontally but will wrap onto more rows if needed
    async with ui.horizontal_wrapped():
        add_help_close_button(ui_wrapper)
        if len(table) > page_size:
            add_page_navigation_buttons(ui_wrapper, page_scroller)


# provide page scrollers for the key list tables in the help keys window
# because multiple lists are rendered simultaneously, we need multiple page scrollers
key_page_scrollers = {}
for scroller_name in ("arrow", "modifier", "number", "special", "function", 'keypad', "letter", "symbol"):
    key_page_scrollers[scroller_name] = PageScroller()

@dataclass
class SubTable:
    list_name: str
    scroller_name: str
    title: str
    key_list: list[tuple[str, str]]
    column_titles: list[str]
    description: str
    table: Table
    desired_width: float
    minimum_column_sizes: list[float]

@dataclass
class SubTableFactory:
    default_column_titles: list[str]
    ui: egui.Ui
    ui_wrapper: UIWrapper
    max_column_length: int | None=None

    def create(
        self,
        list_name: str,
        scroller_name: str,
        title: str,
        key_list: list[tuple[str, str]] | None=None,
        column_titles: list[str] | None=None,
        description: str|None=None,
        max_column_length: int=MAX_COLUMN_LENGTH_FOR_HELP_LIST,
    ):
        if description is None:
            description = _get_list_description(list_name) or ""
        
        if key_list is None:
            key_list = _compute_key_value_pair_list_from_talon_list(list_name)
        
        if column_titles is None:
            column_titles = self.default_column_titles

        table = Table(
            column_titles,
            max_column_length,
        )
        table.add_text_rows(key_list)
        column_widths = table.get_max_column_widths(self.ui_wrapper)

        desired_table_width = sum(column_widths) + self.ui.style().spacing.item_spacing.x
        other_widths = [
            self.ui_wrapper.compute_text_width(description),
            self.ui_wrapper.compute_text_width(title, font_id=egui.FontId.proportional(self.ui_wrapper.get_title_text_size())),
        ]
        desired_table_width = max(desired_table_width, *other_widths) + self.ui_wrapper.get_scrollbar_width()

        return SubTable(
            list_name,
            scroller_name,
            title,
            key_list,
            column_titles,
            description,
            table,
            desired_table_width,
            column_widths,
        )




@dataclass
class MultiTableRenderer:
    """Renders multiple tables in columns. Intended to be used once per render frame. After rendering all the columns, use minimum_column_sizes to update the current minimum column sizes if needed for conditional auto sizing"""
    ui: egui.Ui
    ui_wrapper: UIWrapper
    page_scrollers: dict[str, PageScroller]
    max_page_size: int
    max_column_length: int | None=None
    minimum_column_sizes: list[float] = field(default_factory=list, init=False)

    HEADER_SIZE = 5
    BUTTON_SIZE = 1

    async def _render_list(self, subtable: SubTable, page_size: int, minimum_width):
        scroller_name = subtable.scroller_name
        scroller = self.page_scrollers[scroller_name]

        column_titles = subtable.column_titles
        table = subtable.table
        await _render_talon_list(self.ui, self.ui_wrapper, subtable.title, subtable.list_name, scroller, column_titles, page_size, talon_list=subtable.key_list, minimum_width=minimum_width, max_column_length=self.max_column_length, table=table, minimum_column_sizes=subtable.minimum_column_sizes)
        self.minimum_column_sizes.extend(subtable.minimum_column_sizes)

        # show navigation buttons. these are arranged horizontally but will wrap onto more rows if needed
        if len(table) > page_size:
            self.ui_wrapper.spacing()
            async with self.ui.horizontal_wrapped():
                if self.ui_wrapper.command_button(f"{scroller_name} next"):
                    scroller.page_down()

                if self.ui_wrapper.command_button(f"{scroller_name} previous"):
                    scroller.page_up()

    def _compute_subtable_page_sizes(self, subtables: list[SubTable]):
        max_permitted_number_of_rows = self.max_page_size + self.HEADER_SIZE + self.BUTTON_SIZE
        row_overhead_per_table = self.HEADER_SIZE + self.BUTTON_SIZE
        average_page_size = math.floor((max_permitted_number_of_rows)/len(subtables)) - row_overhead_per_table
        # if room for everything, then no need to limit the page size
        is_room_for_everything = max_permitted_number_of_rows - sum(len(t.key_list) for t in subtables) - len(subtables)*row_overhead_per_table >= 0
        surplus_room_available = sum(
            max(0, average_page_size - len(t.key_list))
            for t in subtables
        )
        return average_page_size, is_room_for_everything, surplus_room_available

    def _compute_width(self, subtables, minimum_width):
        max_button_width = max(self.ui_wrapper.compute_text_width(f"{t.scroller_name}") for t in subtables)*2 + self.ui_wrapper.compute_text_width(" nextprevious") + self.ui.style().spacing.item_spacing.x*2
        return max(minimum_width, max_button_width)

    async def render_column(self, subtables: list[SubTable], minimum_width):
        average_page_size, is_room_for_everything, surplus_room_available = self._compute_subtable_page_sizes(subtables)
        if not is_room_for_everything:
            minimum_width = self._compute_width(subtables, minimum_width)

        async with self.ui.vertical():
            for i, table in enumerate(subtables):
                if is_room_for_everything:
                    page_size = self.max_page_size
                else:
                    page_size = max(average_page_size + surplus_room_available, 1)
                    surplus_room_available -= max(0, len(table.key_list) - average_page_size, surplus_room_available)
                        
                await self._render_list(table, page_size, minimum_width)
                if i < len(subtables) - 1 and page_size >= len(table.key_list):
                    self.ui_wrapper.spacing()

    async def render_columns(self, columns: list[list[SubTable]], separator_height=None):
        for i, column in enumerate(columns):
            column_width = max(t.desired_width for t in column)
            await self.render_column(column, column_width)
            if separator_height and i < len(columns) - 1:
                y1 = self.ui.next_widget_position().y
                self.ui_wrapper.vertical_separator(y1, y1 + separator_height)

def _format_key_example_text(ui_wrapper, spoken_form, key):
    return ui_wrapper.concatenate_formatted_text(
        ("Say ", create_italic_text(spoken_form), " to press: ", key)
    )

def _render_key_example(ui, ui_wrapper, key_example, modifier_example=None, spoken_form_prefix=""):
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
    spoken_form_prefix: str=""

    def render(self, ui, ui_wrapper):
        if not self.key_example or not self.modifier_example:
            return 
        _render_key_example(ui, ui_wrapper, self.key_example, self.modifier_example, spoken_form_prefix=self.spoken_form_prefix)

@dataclass
class KeyExample:
    key_example: tuple[str, str]
    spoken_form_prefix: str=""

    def render(self, ui, ui_wrapper):
        if not self.key_example:
            return
        _render_key_example(ui, ui_wrapper, self.key_example, spoken_form_prefix=self.spoken_form_prefix)

async def render_examples_section(ui, ui_wrapper, title, hash, examples, spacing_factor):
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

def _compute_key_value_pair_list_from_talon_list(name):
    return list(actions.user.talon_get_active_registry_list(name).items())

async def _render_command_mode_key_pressing_explanation(ui, ui_wrapper, letter_example, special_example, arrow_example, modifier_example, spacing_factor):
    ui.strong("Command Mode")            
    await render_examples_section(
        ui,
        ui_wrapper,
        "You press keys by saying their spoken forms",
        "simple_examples",
        (KeyExample(letter_example), KeyExample(special_example)),
        spacing_factor
    )
    await render_examples_section(
        ui,
        ui_wrapper,
        "You do a keystroke by saying the names of modifier keys and then a non-modifier key",
        "keystroke_examples",
        (KeyStrokeExample(letter_example, modifier_example), KeyStrokeExample(special_example, modifier_example)),
        spacing_factor
    )
    text_size = ui_wrapper.get_text_size()
    big_star = create_bold_text("*").size(text_size*1.3)
    star_explanation = " Key groups with a * must be used in a keystroke or proceeded by the word \"press\""
    star_text = ui_wrapper.concatenate_formatted_text(
        (big_star, star_explanation)
    )
    await render_examples_section(
        ui,
        ui_wrapper,
        star_text,
        "keystroke_only_examples",
        (KeyExample(modifier_example, spoken_form_prefix="press"), KeyStrokeExample(arrow_example, modifier_example)),
        spacing_factor
    )

async def _render_dictation_mode_key_pressing_explanation(ui, ui_wrapper, letter_example, modifier_example, spacing_factor):
    ui.strong("Dictation Mode")
    await render_examples_section(
        ui,
        ui_wrapper,
        "You press keys in dictation mode by saying press and then the key stroke",
        "dictation_examples",
        (KeyExample(letter_example, spoken_form_prefix="press"), KeyStrokeExample(letter_example, modifier_example, spoken_form_prefix="press")),
        spacing_factor
    )

def _render_key_pressing_wiki_key_page_section(ui, ui_wrapper, spacing_factor):
    ui.strong("See the Wiki for More Information")
    ui_wrapper.spacing(spacing_factor)
    if ui_wrapper.command_button("open Talon Wiki Pressing Keys"):
        actions.user.open_url("https://talon.wiki/Basic%20Usage/basic_usage#pressing-keys")

def _render_press_command_explanation(ui, ui_wrapper):
    ui.strong("Press Command")
    press_command_explanation = ui_wrapper.concatenate_formatted_text(
        ("In command mode, you can open this window by saying only the word ", create_italic_text("press"), " and then pausing.\nYou can then dictate any key without having to say the word press again, and the next key command closes this window.")
    )
    ui.label(press_command_explanation)

async def _render_key_pressing_explanation_sections(ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys):
    letter_example = _get_example_from_list(alphabet)
    modifier_example = _get_example_from_list(modifiers, "ctrl")
    special_example = _get_example_from_list(special_keys, "escape")
    arrow_example = _get_example_from_list(arrow_keys)

    spacing_factor = 0.5
    ui_wrapper.title("How to Press Keys")
    ui_wrapper.spacing()
    await _render_command_mode_key_pressing_explanation(ui, ui_wrapper, letter_example, special_example, arrow_example, modifier_example, spacing_factor)
    ui_wrapper.spacing()
    await _render_dictation_mode_key_pressing_explanation(ui, ui_wrapper, letter_example, modifier_example, spacing_factor)
    ui_wrapper.separator_padded_with_spacing(spacing_factor)
    _render_key_pressing_wiki_key_page_section(ui, ui_wrapper, spacing_factor)
    ui_wrapper.separator_padded_with_spacing(spacing_factor)
    _render_press_command_explanation(ui, ui_wrapper)
    ui_wrapper.separator_padded_with_spacing(spacing_factor)

async def _render_key_pressing_explanation(ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys):
    global page_scroller

    row_size = ui_wrapper.get_label_row_size()
    page_size = settings.get("user.help_max_command_lines_per_page")
    maximum_height = compute_table_height(
        row_size, ui_wrapper.get_item_spacing(), page_size + 5
    )

    async with ui.scope() as scope, scope.style_mut() as style:
        make_scrollbar_always_visible(style)
        async with (create_max_height_scroll_area(maximum_height).show() as scroll_ui):
            scroll_delta = page_scroller.consume_delta()
            scroll_scroll_area(scroll_ui, scroll_delta)
            await _render_key_pressing_explanation_sections(ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys)
            is_scrollbar_needed = does_scroll_area_need_scrollbar(scroll_ui)
    add_help_close_button(ui_wrapper)
    if is_scrollbar_needed:
        async with ui.horizontal_wrapped():
            add_page_navigation_buttons(ui_wrapper, page_scroller)

async def _render_key_lists(ui, ui_wrapper, height, alphabet, modifiers, special_keys, arrow_keys):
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
        key_page_scrollers,
        page_size,
        max_column_length=20,
    )

    columns = [
        [
                sub_table_factory.create("user.modifier_key", "modifier", "Modifier Keys*", modifiers),
                sub_table_factory.create("user.arrow_key", "arrow", "Arrow Keys*", arrow_keys),
                sub_table_factory.create("user.number_key", "number", "Number Keys*"),
        ],
        [
                sub_table_factory.create("user.special_key", "special", "Special Keys", special_keys),
                sub_table_factory.create("user.function_key", "function", "Function Keys"),
        ],
        [sub_table_factory.create("user.keypad_key", "keypad", "Keypad Keys")],
        [sub_table_factory.create("user.letter", "letter", "Letter Keys", alphabet)],
        [sub_table_factory.create("user.symbol_key", "symbol", "Symbol Keys")],
    ]
    await table_renderer.render_columns(columns, height)

    
@open_gui(y=0, refresh_period="500ms")
async def gui_help_keys(ui, ui_wrapper):
    """Render all key lists and explain how to press keys"""
    alphabet = _compute_key_value_pair_list_from_talon_list("user.letter")
    modifiers = _compute_key_value_pair_list_from_talon_list("user.modifier_key")
    special_keys = _compute_key_value_pair_list_from_talon_list("user.special_key")
    arrow_keys = _compute_key_value_pair_list_from_talon_list("user.arrow_key")

    total_available_height = ui.available_height()
    async with ui.with_layout(egui.Layout.top_down(egui.Align.Center)):
        explanation_region_width = 172
        async with ui.with_layout(egui.Layout.left_to_right(egui.Align.TOP)):
            async with ui.vertical():
                explanation_region_space = egui.Vec2(
                    explanation_region_width, total_available_height
                )
                async with (
                    ui.allocate_ui(explanation_region_space),
                    ui.vertical()
                ):
                    await _render_key_pressing_explanation(ui, ui_wrapper, alphabet, modifiers, special_keys, arrow_keys)
            ui_wrapper.vertical_separator()
            await _render_key_lists(ui, ui_wrapper, total_available_height, alphabet, modifiers, special_keys, arrow_keys)

@mod.action_class
class Actions:
    def help_keys(activate_unprefixed_keypress: bool=False):
        """Show how to press keys"""
        global current_gui, allow_unprefixed_keypress, page_scroller
        hide_all_help_guis()
        reset()
        current_gui = gui_help_keys
        page_scroller = SimpleScroller()
        allow_unprefixed_keypress = activate_unprefixed_keypress
        if allow_unprefixed_keypress:
            key_help_ctx.tags = ["user.unprefixed_key_presses"]
        gui_help_keys.show()
        register_events(False)
        ctx.tags = ["user.help_open"]

    def help_list(ab: str):
        """Provides the symbol dictionary"""
        # what you say is stored as a trigger
        global selected_list, current_gui, page_scroller
        hide_all_help_guis(block_until_hidden=True)
        reset()
        current_gui = gui_list_help
        selected_list = ab
        page_scroller = PageScroller()
        gui_list_help.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_formatters(ab: dict, reformat: bool):
        """Provides the list of formatter keywords"""
        # what you say is stored as a trigger
        global formatters_words, formatters_reformat, current_gui
        formatters_words = ab
        formatters_reformat = reformat
        reset()
        current_gui = gui_formatters
        hide_all_help_guis(block_until_hidden=True)
        gui_formatters.show()
        register_events(False)
        ctx.tags = ["user.help_open"]

    def help_operators():
        """Displays the list of operator names"""
        global page_scroller, current_gui
        reset()
        hide_all_help_guis(block_until_hidden=True)
        current_gui = gui_operators
        page_scroller = PageScroller()
        update_operators_text()
        gui_operators.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_context_enabled():
        """Display contextual command info"""
        reset()
        refresh_context_command_map(enabled_only=True)
        hide_all_help_guis()
        gui_context_help.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_context():
        """Display contextual command info"""
        reset()
        refresh_context_command_map()
        hide_all_help_guis()
        gui_context_help.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_search(phrase: str, enabled_only: Optional[bool] = False):
        """Display command info for search phrase"""
        global search_phrase

        reset()
        search_phrase = phrase
        refresh_context_command_map(enabled_only=enabled_only)
        hide_all_help_guis()
        gui_context_help.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_selected_context(m: str):
        """Display command info for selected context"""
        global selected_context
        global selected_context_page

        if not gui_context_help.showing:
            reset()
            refresh_context_command_map()
        else:
            selected_context_page = 1
            update_active_contexts_cache(registry.last_active_contexts)

        selected_context = m
        hide_all_help_guis()
        gui_context_help.show()
        register_events(True)
        ctx.tags = ["user.help_open"]

    def help_next():
        """Navigates to next page"""
        global current_context_page
        global selected_context
        global selected_context_page
        global total_page_count

        global current_list_page

        if page_scroller:
            page_scroller.page_down()
            refresh_gui()
            return

        if gui_context_help.showing:
            if selected_context is None and search_phrase is None:
                if current_context_page != total_page_count:
                    current_context_page += 1
                else:
                    current_context_page = 1
            else:
                if selected_context_page != total_page_count:
                    selected_context_page += 1
                else:
                    selected_context_page = 1

    def help_key_list_next(name: str):
        """Scroll the key list to the next page"""
        if not gui_help_keys.showing:
            return
        scroller = key_page_scrollers[name]
        scroller.page_down()
        refresh_gui()

    def help_key_list_previous(name: str):
        """Scroll the key list to the previous page"""
        if not gui_help_keys.showing:
            return
        scroller = key_page_scrollers[name]
        scroller.page_up()
        refresh_gui()

    def help_select_index(index: int):
        """Select the context by a number"""
        global sorted_display_list, selected_context
        if gui_context_help.showing:  # noqa: SIM102
            if index < settings.get("user.help_max_contexts_per_page") and (  # noqa: SIM102
                (current_context_page - 1)
                * settings.get("user.help_max_contexts_per_page")
                + index
                < len(sorted_display_list)
            ):
                if selected_context is None:
                    selected_context = display_name_to_context_name_map[
                        sorted_display_list[
                            (current_context_page - 1)
                            * settings.get("user.help_max_contexts_per_page")
                            + index
                        ][0]
                    ]

    def help_previous():
        """Navigates to previous page"""
        global current_context_page
        global selected_context
        global selected_context_page
        global total_page_count

        global current_list_page

        if page_scroller:
            page_scroller.page_up()
            refresh_gui()
            return

        if gui_context_help.showing:
            if selected_context is None and search_phrase is None:
                if current_context_page != 1:
                    current_context_page -= 1
                else:
                    current_context_page = total_page_count

            else:
                if selected_context_page != 1:
                    selected_context_page -= 1
                else:
                    selected_context_page = total_page_count

    def help_return():
        """Returns to the main help window"""
        global selected_context
        global selected_context_page
        global show_enabled_contexts_only

        if gui_context_help.showing:
            refresh_context_command_map(show_enabled_contexts_only)
            selected_context_page = 1
            selected_context = None

    def help_refresh():
        """Refreshes the help"""
        global show_enabled_contexts_only
        global selected_context

        if gui_context_help.showing:
            if selected_context is None:
                refresh_context_command_map(show_enabled_contexts_only)
            else:
                update_active_contexts_cache(registry.last_active_contexts)

    def help_hide():
        """Hides the help"""
        reset()

        # print("help_hide - alphabet gui_alphabet: {}".format(gui_alphabet.showing))
        # print(
        #     "help_hide - gui_context_help showing: {}".format(gui_context_help.showing)
        # )

        hide_all_help_guis()
        refresh_context_command_map()
        register_events(False)
        ctx.tags = []
        key_help_ctx.tags = []

    def help_keys_handle_keypress():
        """Hide the key help if unprefixed key pressing is enabled"""
        global allow_unprefixed_keypress
        if allow_unprefixed_keypress:
            allow_unprefixed_keypress = False
            actions.user.help_hide()


def commands_updated(_):
    update_title()


def refresh_gui():
    # egui UIs must be refreshed to update without user interaction
    if current_gui:
        current_gui.refresh()
