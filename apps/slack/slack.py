from talon import Context, Module, actions, clip, settings

ctx = Context()
mod = Module()
mod.setting(
    "slack_dialog_delay",
    type=int,
    default=400,
    desc="Milliseconds to wait for Slack's new message dialog and its suggestions",
)
apps = mod.apps
apps.slack = "app.name: Slack"
mod.apps.slack = r"""
os: windows
and app.name: Slack
os: windows
and app.exe: /^slack\.exe$/i
"""
apps.slack = """
os: mac
and app.bundle: com.tinyspeck.slackmacgap
"""
apps.slack = """
tag: browser
browser.host: app.slack.com
"""
ctx.matches = r"""
app: slack
"""


@ctx.action_class("edit")
class EditActions:
    def line_insert_down():
        actions.edit.line_end()
        actions.key("shift-enter")


@mod.action_class
class Actions:
    def slack_open_workspace(number: int):
        """Opens the specified Slack workspace"""

    def slack_show_channel_info():
        """Shows the current channel's information"""

    def slack_section_next():
        """Selects the next Slack section"""
        actions.key("f6")

    def slack_section_previous():
        """Selects the previous Slack section"""
        actions.key("shift-f6")

    def slack_open_direct_messages():
        """Opens direct messages in Slack"""

    def slack_open_threads():
        """Opens threads in Slack"""

    def slack_go_back():
        """Navigates back in Slack"""

    def slack_go_forward():
        """Navigates forward in Slack"""

    def slack_open_activity():
        """Opens Activity in Slack"""

    def slack_open_directory():
        """Opens Directory in Slack"""

    def slack_open_unread_messages():
        """Opens Unread Messages in Slack"""

    def slack_open_starred_items():
        """Opens Starred Items in Slack"""

    def slack_toggle_full_screen():
        """Toggles full screen mode in Slack"""

    def slack_add_reaction():
        """Adds a reaction to the current message in Slack"""

    def slack_insert_command():
        """Inserts a command in Slack"""

    def slack_insert_link():
        """Inserts a link in Slack"""

    def slack_insert_code():
        """Inserts a code block in Slack"""

    def slack_start_bulleted_list():
        """Starts a bulleted list in Slack"""

    def slack_start_numbered_list():
        """Starts a numbered list in Slack"""

    def slack_insert_quotation():
        """Inserts a quotation in Slack"""

    def slack_toggle_bold():
        """Toggles bold formatting in Slack"""

    def slack_toggle_italic():
        """Toggles italic formatting in Slack"""

    def slack_toggle_strikethrough():
        """Toggles strikethrough formatting in Slack"""

    def slack_create_snippet():
        """Opens the menu for creating a snippet in Slack"""

    def slack_huddle():
        """Starts a huddle in Slack"""

    def slack_open_keyboard_shortcuts():
        """Opens the keyboard shortcuts menu in Slack"""

    def slack_toggle_left_sidebar():
        """Toggles the visibility of the left sidebar in Slack"""

    def slack_toggle_right_sidebar():
        """Toggles the visibility of the right sidebar in Slack"""


def dialog_delay() -> str:
    return f"{settings.get('user.slack_dialog_delay')}ms"


def select_search_filter(attempts: int = 10) -> bool:
    """Waits for Slack's search field to open and selects the "in:" filter it prefills.

    Copies the line until the filter shows up on the clipboard, then restores the clipboard.
    """
    with clip.revert():
        for _ in range(attempts):
            serial = clip.serial()
            actions.edit.select_line()
            actions.edit.copy()
            # A change also means the copy's modifier keys were handled, so the
            # first character typed next won't be swallowed as a shortcut
            changed = clip.await_change(0.05, after=serial) is not None
            if changed and (clip.text() or "").startswith("in:"):
                return True
    return False


@ctx.action_class("user")
class UserActions:
    def messaging_search_messages_from(name: str):
        actions.key("escape")
        actions.user.messaging_open_search()
        # Typing over anything else could replace and send a message draft
        if not select_search_filter():
            actions.app.notify("Slack search did not open with an 'in:' filter")
            return
        # Best effort: Slack does not reliably recognize a typed name as a
        # person, especially a name with spaces. If the search comes back
        # empty, pick the person from Slack's suggestions instead.
        actions.insert(f"from:@{name}")
        actions.sleep(dialog_delay())
        actions.key("enter")

    def messaging_message_contact(name: str):
        actions.key("escape")
        actions.user.messaging_open_new_message()
        delay = dialog_delay()
        # The recipient field opens empty, so there is nothing to select or replace.
        # It can't be detected through the clipboard, hence the delays.
        actions.sleep(delay)
        actions.insert(name)
        actions.sleep(delay)
        actions.key("enter")
        actions.sleep(delay)
        # Move focus from the recipient field to the message field
        actions.key("tab")
