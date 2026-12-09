# allows accessing the breaking changes file
# this expects the breaking changes document to be two directory levels above the current one
# if the breaking changes file is moved or renamed, update the get_breaking_changes_path action

import pathlib

from talon import Module, actions

mod = Module()


@mod.action_class
class Actions:
    def get_breaking_changes_path() -> pathlib.Path:
        """Compute the path to the breaking changes file"""
        current_directory = pathlib.Path(__file__).parent
        grandparent = current_directory.parent.parent
        return grandparent / "BREAKING_CHANGES.txt"

    def breaking_changes_open():
        """Opens the breaking changes file"""
        path = actions.user.get_breaking_changes_path()
        actions.user.edit_text_file(path)
