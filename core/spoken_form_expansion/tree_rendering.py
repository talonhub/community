import re

import egui
from talon import actions, cron

from ..gui.gui import (
    create_italic_text,
    let_user_use_page_keys_to_scroll_scroll_area,
)


def _get_description_or_default(description):
    if not description:
        return "Could not find description"
    return description


def _get_rule_or_default(rule):
    if not rule:
        return "Could not find rule"
    return rule


def _find_curly_bracing_enclosed_pairs(text):
    """Return the start, end index pairs for text enclosed in curly braces including the braces"""
    pattern = r"\{([^}]*)\}"
    return [(match.start(), match.end()) for match in re.finditer(pattern, text)]


def _open_list_help(name):
    # doing this in the egui thread freezes Talon's egui windows
    cron.after("0ms", lambda: actions.user.help_list(name))


class TreeRenderer:
    def __init__(
        self,
        set_root_to_child_callback,
        update_tree_callback,
        set_root_to_parent_callback,
    ):
        """Used to let the user input a spoken form and render its tree"""
        self._encountered_this_render = set()
        self._set_root_to_child_callback = set_root_to_child_callback
        self._update_tree_callback = update_tree_callback
        self._set_root_to_parent_callback = set_root_to_parent_callback
        self._ui = None
        self._ui_wrapper = None

    def _render_list_button(self, talon_list):
        button_text = self._ui_wrapper.concatenate_formatted_text(
            (
                create_italic_text(f"help list {talon_list.id_number}"),
                f": {talon_list.name}",
            )
        )
        if self._ui_wrapper.button(button_text):
            _open_list_help(talon_list.name)

    async def _render_list(self, name_to_list, list_text):
        l = name_to_list.get(list_text[1:-1])
        if l is None:
            self._ui.label(list_text)
            return
        if not l.is_in_registry:
            self._ui.weak(f"{l.name} (list not found)")
            return
        self._render_list_button(l)

    async def _render_rule(self, lists, rule_text: str):
        """Render the rule showing the lists as buttons that can be clicked to render the full list"""
        list_positions = _find_curly_bracing_enclosed_pairs(rule_text)
        list_index = 0
        index = 0
        name_to_list = {l.name: l for l in lists}
        async with self._ui.horizontal_wrapped():
            while index < len(rule_text):
                # if no more lists remaining, treat the end as the start of the next list
                if list_index >= len(list_positions):
                    next_list_start = len(rule_text)
                # otherwise get the list indexes
                else:
                    next_list_start, next_list_end = list_positions[list_index]

                # if before the next label position, render the text with a label
                if index < next_list_start:
                    self._ui.label(rule_text[index:next_list_start])
                    index = next_list_start
                # if at the next list position, render the list
                else:
                    list_index += 1
                    index = next_list_end
                    await self._render_list(
                        name_to_list, rule_text[next_list_start:next_list_end]
                    )

    async def _render_capture_ui(self, capture):
        """Renders information about the capture"""
        if (
            capture.description is None
            and capture.rule is None
            and capture.children.is_empty()
        ):
            self._ui.label("Could not find information on this capture.")
            return

        async with self._ui.horizontal_wrapped():
            # render description
            description = capture.description
            if description is not None:
                description = _get_description_or_default(description)
                self._ui.label(f"Description: {description}")
            # render button for making this the root
            if self._ui_wrapper.button(
                create_italic_text(f"hoist {capture.id_number}")
            ):
                self._set_root_to_child_callback(
                    capture.compute_talon_script_representation()
                )
        # render rule
        rule = _get_rule_or_default(capture.rule)
        rule_text = f"Rule: {rule}"
        await self._render_rule(capture.children.lists, rule_text)

        # render child captures
        await self._render_captures(capture.children.captures)

    async def _render_lists(self, lists):
        """Render a list of Talon lists"""
        if lists:
            async with self._ui.horizontal_wrapped():
                self._ui.label("lists: ")
                for i, l in enumerate(lists):
                    if i > 0:
                        self._ui.separator()
                    if l.is_in_registry:
                        self._render_list_button(l)
                    else:
                        self._ui.weak(f"{l.name} (list not found)")

    async def _render_capture_card(self, capture):
        """Renders the card around the capture ui"""
        title = f"Capture {capture.compute_talon_script_representation()}."
        expand_by_default = capture.name not in self._encountered_this_render
        self._encountered_this_render.add(capture.name)
        collapsing_header = egui.CollapsingHeader(title).default_open(expand_by_default)
        async with self._ui.scope() as scope, scope.style_mut() as style:
            # do not render vertical line for the collapsing header
            visuals = style.visuals()
            visuals.indent_has_left_vline = False
            style.set_visuals(visuals)
            async with self._ui.group(), collapsing_header.show():
                await self._render_capture_ui(capture)

    async def _render_captures(self, captures):
        """Render the capture cards for the captures"""
        for c in captures:
            await self._render_capture_card(c)

    async def _render_expansion_tree(self, tree):
        """Render a spoken form expansion tree"""
        if not tree or tree.is_empty():
            return
        async with self._ui.group():
            if tree.children.lists:
                await self._render_lists(tree.children.lists)
            await self._render_captures(tree.children.captures)
        self._encountered_this_render.clear()

    async def _renderer_header(self, root, history, is_rendering_new_tree):
        """Renders the spoken form inputs"""
        async with self._ui.horizontal_wrapped():
            self._ui.strong("Spoken form to expand:")
            old_root = root.get()
            response = self._ui.add(egui.TextEdit.singleline(root))
            if old_root != root.get():
                self._update_tree_callback()
            if is_rendering_new_tree:
                response.request_focus()
            if history:
                return_button_text = self._ui_wrapper.concatenate_formatted_text(
                    (create_italic_text("expansion return"), f": {history[-1]}")
                )
                if self._ui_wrapper.button(return_button_text):
                    self._set_root_to_parent_callback()

    async def _render_bottom_navigation_buttons(self):
        """Renders the bottom navigation buttons"""
        async with self._ui.with_layout(egui.Layout.bottom_up(egui.Align.Center)):
            async with self._ui.horizontal_wrapped():
                if self._ui.button(create_italic_text("expansion close")).clicked():
                    actions.user.spoken_form_expansion_hide(block=False)
                if self._ui_wrapper.button(create_italic_text("page down")):
                    actions.key("pagedown")
                if self._ui_wrapper.button(create_italic_text("page up")):
                    actions.key("pageup")
                await self._ui_wrapper.render_key(
                    "PgDn", "Page Down", "scroll the window down"
                )
                await self._ui_wrapper.render_key(
                    "PgUp", "Page Up", "scroll the window up"
                )
            self._ui.separator()

    async def render(
        self,
        ui,
        ui_wrapper,
        root: egui.Mutable[str],
        tree,
        history: list[str],
        is_rendering_new_tree: bool,
    ):
        """Render the ui for inputting a spoken form and seeing the resulting expansion tree"""
        self._ui = ui
        self._ui_wrapper = ui_wrapper
        await self._renderer_header(root, history, is_rendering_new_tree)
        if root.get() and tree:
            maximum_height = ui.available_height() - 30
            scroll_area = egui.ScrollArea.vertical().max_height(maximum_height)
            async with scroll_area.show() as scroll_ui:
                await let_user_use_page_keys_to_scroll_scroll_area(scroll_ui)
                await self._render_expansion_tree(tree)
        await self._render_bottom_navigation_buttons()
        self._ui = None
        self._ui_wrapper = None
