import egui
from talon import Module, actions

from ..gui.gui import (
    open_gui,
)
from .spoken_form_expansion_computation import SpokenFormTree
from .spoken_form_expansion_rendering import TreeRenderer


class TreeManager:
    """Manages tree state"""

    def __init__(self, refresh_callback):
        self._root = egui.Mutable("")
        self._is_rendering_new_tree = True
        self._tree = None
        self._history = []
        self._tree_renderer = TreeRenderer(
            self.set_root_to_child, self.update_tree, self.set_root_to_parent
        )
        self._refresh_callback = refresh_callback

    async def render(self, ui, ui_wrapper):
        """Render the tree ui"""
        await self._tree_renderer.render(
            ui,
            ui_wrapper,
            self._root,
            self._tree,
            self._history,
            self._is_rendering_new_tree,
        )
        self._is_rendering_new_tree = False

    def set_root(self, root):
        """Update the tree root"""
        self._root.set(root)
        self.update_tree()

    def set_root_to_child(self, child):
        """Navigate to the child node and remember the parent so we can return to it"""
        self._history.append(self._root.get())
        self.set_root(child)

    def set_root_to_parent(self):
        """Navigate back to the parent node"""
        if not self._history:
            return
        root = self._history.pop()
        self.set_root(root)

    def update_tree(self):
        """Update the tree to reflect the new inputted root and refresh the gui"""
        self._is_rendering_new_tree = True
        try:
            self._tree = SpokenFormTree(self._root.get())
        except ValueError:
            self._tree = None
        self._refresh_callback()

    def get_list(self, number):
        """Get the list by id number"""
        if not self._tree:
            return None
        return self._tree.number_to_list.get(number)

    def get_capture(self, number):
        """Get the capture by id number"""
        if not self._tree:
            return None
        return self._tree.number_to_capture.get(number)


expansion = None


@open_gui(
    width=0.75,
    height=0.75,
    always_on_top=False,
    tag="user.spoken_form_expansion_showing",
)
async def gui_expansion(ui, ui_wrapper):
    if expansion:
        await expansion.render(ui, ui_wrapper)


mod = Module()
mod.tag(
    "spoken_form_expansion_showing", desc="The spoken form expansion window is showing"
)


@mod.action_class
class Actions:
    def spoken_form_expansion_show(text: str = ""):
        """Show the spoken form expansion window"""
        global expansion
        actions.user.spoken_form_expansion_hide()
        expansion = TreeManager(gui_expansion.refresh)
        expansion.set_root(text)
        gui_expansion.show()

    def spoken_form_expansion_hide(block: bool = True):
        """Hide the spoken form expansion window"""
        global expansion
        if gui_expansion.showing:
            gui_expansion.hide()
            if block:
                gui_expansion.wait_for_hide_to_finish()
        if expansion:
            expansion = None

    def spoken_form_expansion_show_help_for_list(number: int):
        """Show the help for the list with a given number in the spoken form expansion"""
        if target_list := expansion.get_list(number):
            actions.user.help_list(target_list.name)

    def spoken_form_expansion_make_capture_root(number: int):
        """Show the spoken form expansion for the capture with the given number in the current expansion"""
        if target_capture := expansion.get_capture(number):
            expansion.set_root_to_child(
                target_capture.compute_talon_script_representation()
            )

    def spoken_form_expansion_return_to_parent():
        """Return to showing the spoken form expansion for the parent"""
        expansion.set_root_to_parent()
