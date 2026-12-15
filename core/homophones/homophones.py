import os
from typing import Optional

from talon import Context, Module, actions, app, cron, fs, settings, ui

from ..gui.gui import create_italic_text, open_gui

########################################################################
# global setting
########################################################################

# a list of homophones where each line is a comma separated list
# e.g. where,wear,ware
# a suitable one can be found here:
# https://github.com/pimentel/homophones
cwd = os.path.dirname(os.path.realpath(__file__))
homophones_file = os.path.join(cwd, "homophones.csv")
########################################################################

ctx = Context()
mod = Module()

mod.list("homophones_canonicals", desc="list of words ")
mod.tag(
    "homophones_open",
    desc="Tag for enabling homophones commands when the associated gui is open",
)

# the window that was focused before opening the homophones window
# focus it before inserting a homophone
target_window = None
# the last homophone option chosen
last_homophone_option = None

mod.setting(
    "homophones_quick_replace",
    type=bool,
    default=True,
    desc="When only one homophone exists for the selected word, the homophone commands will replace it without displaying the options",
)


def update_homophones(name, flags):
    if name != homophones_file:
        return

    phones = {}
    canonical_list = []
    with open(homophones_file) as f:
        for line in f:
            words = line.rstrip().split(",")
            words = [x for x in words if x.strip() != ""]
            canonical_list.append(words[0])
            merged_words = set(words)
            for word in words:
                old_words = phones.get(word.lower(), [])
                merged_words.update(old_words)
            merged_words = sorted(merged_words)
            for word in merged_words:
                phones[word.lower()] = merged_words

    global all_homophones
    all_homophones = phones
    ctx.lists["user.homophones_canonicals"] = canonical_list


fs.watch(cwd, update_homophones)
active_word_list = []
is_selection = False


PHONES_FORMATTERS = [
    lambda word: word.capitalize(),
    lambda word: word.upper(),
]


def find_matching_format_function(word_with_formatting, format_functions):
    """Finds the formatter function from a list of formatter functions which transforms a word into itself.
    Returns an identity function if none exists"""
    for formatter in format_functions:
        formatted_word = formatter(word_with_formatting)
        if word_with_formatting == formatted_word:
            return formatter

    return lambda word: word


WINDOW_TITLE = "Community Homophones Window"


def raise_homophones(word_to_find_homophones_for, forced=False, selection=False):
    global \
        active_word_list, \
        force_raise, \
        is_selection, \
        target_window, \
        last_homophone_option

    force_raise = forced
    is_selection = selection

    if is_selection:
        word_to_find_homophones_for = word_to_find_homophones_for.strip()
    formatter = find_matching_format_function(
        word_to_find_homophones_for, PHONES_FORMATTERS
    )

    word_to_find_homophones_for = word_to_find_homophones_for.lower()

    # We support plurals, but very naively. If we can't find your word but your word ends in an s, presume its plural
    # and attempt to find the singular, then present the presumed plurals back. This could be improved!
    if word_to_find_homophones_for in all_homophones:
        valid_homophones = all_homophones[word_to_find_homophones_for]
    elif (
        word_to_find_homophones_for.endswith("s")
        and word_to_find_homophones_for[:-1] in all_homophones
    ):
        valid_homophones = (
            word + "s" for word in all_homophones[word_to_find_homophones_for[:-1]]
        )
    else:
        app.notify(
            "homophones.py", f'"{word_to_find_homophones_for}" not in homophones list'
        )
        return

    # Move current word to end of list to reduce searcher's cognitive load
    valid_homophones_reordered = list(
        filter(
            lambda word_from_list: (
                word_from_list.lower() != word_to_find_homophones_for
            ),
            valid_homophones,
        )
    ) + [word_to_find_homophones_for]
    active_word_list = list(map(formatter, valid_homophones_reordered))

    if (
        is_selection
        and len(active_word_list) == 2
        and settings.get("user.homophones_quick_replace")
        and not force_raise
    ):
        if word_to_find_homophones_for == active_word_list[0].lower():
            new = active_word_list[1]
        else:
            new = active_word_list[0]

        actions.insert(new)
        last_homophone_option = new
        return

    active_window = ui.active_window()
    if active_window.title != WINDOW_TITLE or active_window.app.name != "Talon":
        target_window = active_window
    ctx.tags = ["user.homophones_open"]
    gui.refresh()
    gui.show()


def handle_homophone_button_clicked(index):
    """This prevents a bug from how Python handles lambdas defined directly in a loop"""
    homophone = active_word_list[index]
    # call in another thread to prevent freeze
    cron.after("0s", lambda: actions.user.homophones_close_with_insert(homophone))


@open_gui(y=0, title=WINDOW_TITLE)
async def gui(ui, ui_wrapper):
    global active_word_list
    ui_wrapper.title("Select a homophone")
    number = 1

    for word in active_word_list:
        option_text = ui_wrapper.concatenate_formatted_text(
            (create_italic_text(f"Choose {number}"), f": {word}")
        )
        if ui_wrapper.button(option_text):
            handle_homophone_button_clicked(number - 1)
        number = number + 1

    ui_wrapper.spacing()
    if ui_wrapper.command_button("Phones (hide | exit)"):
        actions.user.homophones_hide()

    gui.auto_size_next_frame()


@mod.capture(rule="{user.homophones_canonicals}")
def homophones_canonical(m) -> str:
    "Returns a single string"
    return m.homophones_canonicals


@mod.action_class
class Actions:
    def homophones_hide():
        """Hides the homophones display"""
        gui.hide()
        ctx.tags = []

    def homophones_show(m: str):
        """Show the homophones display"""
        raise_homophones(m, False, False)

    def homophones_show_auto():
        """Show homophones for selection, or current word if selection is empty."""
        text = actions.edit.selected_text()
        if text:
            raise_homophones(text, False, True)
        else:
            actions.edit.select_word()
            actions.user.homophones_show_selection()

    def homophones_show_selection():
        """Show the homophones display for the selected text"""
        raise_homophones(actions.edit.selected_text(), False, True)

    def homophones_force_show(m: str):
        """Show the homophones display forcibly"""
        raise_homophones(m, True, False)

    def homophones_force_show_selection():
        """Show the homophones display for the selected text forcibly"""
        raise_homophones(actions.edit.selected_text(), True, True)

    def homophones_select(number: int) -> str:
        """selects the homophone by number"""
        if number <= len(active_word_list) and number > 0:
            return active_word_list[number - 1]

        error = (
            f"homophones.py index {number} is out of range (1-{len(active_word_list)})"
        )
        app.notify(error)
        raise IndexError(error)

    def homophones_get(word: str) -> Optional[list[str]]:
        """Get homophones for the given word"""
        word = word.lower()
        if word in all_homophones:
            return all_homophones[word]
        return None

    def homophones_close_with_insert(text: str):
        """Close the homophone window and insert the text in the window that was focused just before first opening the homophone window"""
        global last_homophone_option
        last_homophone_option = text

        actions.user.homophones_hide()

        try:
            actions.user.switcher_focus_window(target_window)
        except Exception:
            app.notify(
                "Failed to focus original window, manually focus intended destination and say 'phones last' to insert homophone"
            )
            return

        actions.insert(text)

    def homophones_insert_last():
        """Insert the last chosen homophone"""
        if not last_homophone_option:
            app.notify(
                "Could not insert the last homophone: you have not chosen a homophone to insert yet"
            )
            return

        if gui.showing:
            actions.user.homophones_close_with_insert(last_homophone_option)
        else:
            actions.insert(last_homophone_option)


ctx_homophones_open = Context()
ctx_homophones_open.matches = """
tag: user.homophones_open
"""


@ctx_homophones_open.action_class("user")
class UserActions:
    def choose(number_small: int):
        """Choose the nth homophone"""
        result = actions.user.homophones_select(number_small)
        actions.user.homophones_close_with_insert(result)


def on_ready():
    update_homophones(homophones_file, None)


app.register("ready", on_ready)
