from typing import Optional

from talon import Module, actions, settings, speech_system

from ...core.gui.gui import create_italic_text, open_gui
from ..subtitles.on_phrase import skip_phrase

# We keep command_history_size lines of history, but by default display only
# command_history_display of them.
mod = Module()
mod.setting(
    "command_history_size",
    type=int,
    default=50,
    desc="The total number of command history lines to display",
)
mod.setting(
    "command_history_display",
    type=int,
    default=10,
    desc="The default number of command history lines to display",
)

hist_more: bool = False
history: list[str] = []


@open_gui(y=0, id="command history")
async def gui(ui, ui_wrapper):
    global history
    ui_wrapper.title("Command History")
    text = (
        history[:]
        if hist_more
        else history[-settings.get("user.command_history_display") :]
    )
    for line in text:
        ui.label(line)

    ui_wrapper.spacing()
    close_button_text = create_italic_text("Command history close")
    if ui_wrapper.button(close_button_text):
        actions.user.history_disable()


def refresh_gui():
    gui.auto_size_next_frame()
    gui.refresh()


def on_phrase(j):
    global history
    if skip_phrase(j):
        return

    words = j.get("phrase")
    text = actions.user.history_transform_phrase_text(words)
    if text is not None:
        history.append(text)
        history = history[-settings.get("user.command_history_size") :]
    refresh_gui()


speech_system.register("phrase", on_phrase)


@mod.action_class
class Actions:
    def history_toggle():
        """Toggles viewing the history"""
        if gui.showing:
            gui.hide()
        else:
            gui.show()

    def history_enable():
        """Enables the history"""
        gui.show()

    def history_disable():
        """Disables the history"""
        gui.hide()

    def history_clear():
        """Clear the history"""
        global history
        history = []
        refresh_gui()

    def history_more():
        """Show more history"""
        global hist_more
        hist_more = True
        refresh_gui()

    def history_less():
        """Show less history"""
        global hist_more
        hist_more = False
        refresh_gui()

    def history_get(number: int) -> str:
        """returns the history entry at the specified index"""
        num = (0 - number) - 1
        return history[num]

    def history_transform_phrase_text(words: list[str]) -> Optional[str]:
        """Transforms phrase text for presentation in history. Return `None` to omit from history"""
        return " ".join(words) if words else None
