import math
from itertools import islice
from pathlib import Path

from talon import Context, Module, actions, app, cron, scope, settings, ui

from ...core.gui.gui import open_gui

is_mac = app.platform == "mac"

mod = Module()
ctx = Context()
ctx_file_manager = Context()
ctx_file_manager.matches = r"""
tag: user.file_manager
"""

mod.tag("file_manager", desc="Tag for enabling generic file management commands")
mod.list("file_manager_directories", desc="List of subdirectories for the current path")
mod.list("file_manager_files", desc="List of files at the root of the current path")

words_to_exclude = [
    "and",
    "zero",
    "one",
    "two",
    "three",
    "for",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "microsoft",
    "windows",
    "Windows",
    "dot",
    "exe",
]

mod.setting(
    "file_manager_auto_show_pickers",
    type=bool,
    default=False,
    desc="Show the file/directories pickers automatically when you use a supported file manager program",
)
mod.setting(
    "file_manager_folder_limit",
    type=int,
    default=1000,
    desc="Maximum number of files/folders to iterate",
)
mod.setting(
    "file_manager_file_limit",
    type=int,
    default=1000,
    desc="Maximum number of files to iterate",
)
mod.setting(
    "file_manager_imgui_limit",
    type=int,
    default=20,
    desc="Maximum number of files/folders to display in the gui",
)
mod.setting(
    "file_manager_string_limit",
    type=int,
    default=20,
    desc="Maximum like of string to display in the gui",
)
cached_path = None
file_selections = folder_selections = []
current_file_page = current_folder_page = 1

ctx.lists["user.file_manager_directories"] = []
ctx.lists["user.file_manager_files"] = []


@ctx_file_manager.capture(
    "user.address",
    rule="{user.system_paths}",
)
def address(m) -> str:
    return str(m)


@mod.action_class
class Actions:
    def file_manager_current_path() -> str:
        """Returns the current path for the active file manager."""
        return ""

    def file_manager_open_parent():
        """file_manager_open_parent"""
        return

    def file_manager_open_volume(volume: str):
        """file_manager_open_volume"""

    def file_manager_open_directory(path: str):
        """opens the directory that's already visible in the view"""

    def file_manager_select_directory(path: str):
        """selects the directory"""

    def file_manager_new_folder(name: str):
        """Creates a new folder in a gui filemanager or inserts the command to do so for terminals"""

    def file_manager_show_properties():
        """Shows the properties for the file"""

    def file_manager_terminal_here():
        """Opens terminal at current location"""

    def file_manager_open_file(path: str):
        """opens the file"""

    def file_manager_select_file(path: str):
        """selects the file"""

    def file_manager_refresh_title():
        """Refreshes the title to match current directory. this is for e.g. windows command prompt that will need to do some magic."""
        return

    def file_manager_update_lists():
        """Forces an update of the lists (e.g., when file or folder created)"""
        update_lists()

    def file_manager_toggle_pickers():
        """Shows the pickers"""
        if gui_files.showing:
            gui_files.hide()
            gui_folders.hide()
        else:
            gui_files.show()
            gui_folders.show()

    def file_manager_hide_pickers():
        """Hides the pickers"""
        if gui_files.showing:
            gui_files.hide()
            gui_folders.hide()

    def file_manager_get_directory_by_index(index: int) -> str:
        """Returns the requested directory for the gui display by index"""
        index = (current_folder_page - 1) * settings.get(
            "user.file_manager_imgui_limit"
        ) + index
        assert index < len(folder_selections)
        return folder_selections[index]

    def file_manager_get_file_by_index(index: int) -> str:
        """Returns the requested directory for the gui display by index"""
        index = (current_file_page - 1) * settings.get(
            "user.file_manager_imgui_limit"
        ) + index
        assert index < len(file_selections)
        return file_selections[index]

    def file_manager_next_file_page():
        """next_file_page"""
        global current_file_page
        if gui_files.showing:
            if current_file_page != total_file_pages:
                current_file_page += 1
            else:
                current_file_page = 1
            gui_files.refresh()
            focus_file_manager_asynchronously()

    def file_manager_previous_file_page():
        """previous_file_page"""
        global current_file_page
        if gui_files.showing:
            if current_file_page != 1:
                current_file_page -= 1
            else:
                current_file_page = total_file_pages

            gui_files.refresh()
            focus_file_manager_asynchronously()

    def file_manager_next_folder_page():
        """next_folder_page"""
        global current_folder_page
        if gui_folders.showing:
            if current_folder_page != total_folder_pages:
                current_folder_page += 1
            else:
                current_folder_page = 1
            gui_folders.refresh()
            focus_file_manager_asynchronously()

    def file_manager_previous_folder_page():
        """previous_folder_page"""
        global current_folder_page
        if gui_folders.showing:
            if current_folder_page != 1:
                current_folder_page -= 1
            else:
                current_folder_page = total_folder_pages
            gui_folders.refresh()
            focus_file_manager_asynchronously()


def is_dir(f):
    try:
        return f.is_dir()
    except:
        return False


def is_file(f):
    try:
        return f.is_file()
    except:
        return False


def get_directory_map(current_path):
    directories = [
        f.name
        for f in islice(
            current_path.iterdir(), settings.get("user.file_manager_folder_limit", 1000)
        )
        if is_dir(f)
    ]
    directories.sort(key=str.casefold)
    return actions.user.create_spoken_forms_from_list(
        directories, words_to_exclude=words_to_exclude
    )


def get_file_map(current_path):
    files = [
        f.name
        for f in islice(
            current_path.iterdir(), settings.get("user.file_manager_file_limit", 1000)
        )
        if is_file(f)
    ]
    files.sort(key=str.casefold)
    return actions.user.create_spoken_forms_from_list(
        files, words_to_exclude=words_to_exclude
    )


def focus_file_manager_asynchronously():
    # run in another thread to avoid slowing the render thread
    cron.after("0s", focus_file_manager)


FOLDERS_WINDOW_TITLE = "Community File Manager Folders"


@open_gui(y=0.01, x=0.5, title=FOLDERS_WINDOW_TITLE)
async def gui_folders(ui, ui_wrapper):
    global current_folder_page, total_folder_pages
    total_folder_pages = math.ceil(
        len(folder_selections) / settings.get("user.file_manager_imgui_limit")
    )
    ui_wrapper.title(f"Select a directory ({current_folder_page}/{total_folder_pages})")

    index = 1
    current_index = (current_folder_page - 1) * settings.get(
        "user.file_manager_imgui_limit"
    )

    while index <= settings.get(
        "user.file_manager_imgui_limit"
    ) and current_index < len(folder_selections):
        name = (
            (
                folder_selections[current_index][
                    : settings.get("user.file_manager_string_limit")
                ]
                + ".."
            )
            if len(folder_selections[current_index])
            > settings.get("user.file_manager_string_limit")
            else folder_selections[current_index]
        )
        ui.label(f"{index}: {name} ")
        current_index += 1
        index = index + 1

    if total_folder_pages > 1:
        ui_wrapper.spacing()
        async with ui.horizontal_wrapped():
            if ui_wrapper.command_button("Folder next"):
                actions.user.file_manager_next_folder_page()
            if ui_wrapper.command_button("Folder last"):
                actions.user.file_manager_previous_folder_page()

    ui_wrapper.spacing()
    if ui_wrapper.command_button("Manager close"):
        actions.user.file_manager_hide_pickers()

    gui_folders.auto_size_next_frame()


FILES_WINDOW_TITLE = "Community File Manager Files"


@open_gui(y=0.01, x=0.75, title=FILES_WINDOW_TITLE)
async def gui_files(ui, ui_wrapper):
    global file_selections, current_file_page, total_file_pages
    total_file_pages = math.ceil(
        len(file_selections) / settings.get("user.file_manager_imgui_limit")
    )

    ui_wrapper.title(f"Select a file ({current_file_page}/{total_file_pages})")
    index = 1
    current_index = (current_file_page - 1) * settings.get(
        "user.file_manager_imgui_limit"
    )

    while index <= settings.get(
        "user.file_manager_imgui_limit"
    ) and current_index < len(file_selections):
        name = (
            (
                file_selections[current_index][
                    : settings.get("user.file_manager_string_limit")
                ]
                + ".."
            )
            if len(file_selections[current_index])
            > settings.get("user.file_manager_string_limit")
            else file_selections[current_index]
        )

        ui.label(f"{index}: {name} ")
        current_index = current_index + 1
        index = index + 1

    if total_file_pages > 1:
        ui_wrapper.spacing()
        async with ui.horizontal_wrapped():
            if ui_wrapper.command_button("File next"):
                actions.user.file_manager_next_file_page()
            if ui_wrapper.command_button("File last"):
                actions.user.file_manager_previous_file_page()

    gui_files.auto_size_next_frame()


def clear_lists():
    global folder_selections, file_selections, current_folder_page, current_file_page
    if (
        len(ctx.lists["user.file_manager_directories"]) > 0
        or len(ctx.lists["user.file_manager_files"]) > 0
    ):
        current_folder_page = current_file_page = 1
        ctx.lists.update(
            {
                "user.file_manager_directories": [],
                "user.file_manager_files": [],
            }
        )
        folder_selections = []
        file_selections = []


def update_guis():
    if gui_folders.showing or settings.get("user.file_manager_auto_show_pickers"):
        for gui in (gui_folders, gui_files):
            gui.refresh()
            gui.show()


def update_lists(path=None):
    global folder_selections, file_selections, current_folder_page, current_file_page
    is_valid_path = False
    if not path:
        path = actions.user.file_manager_current_path()
    directories = {}
    files = {}
    folder_selections = []
    file_selections = []
    # print(path)
    try:
        current_path = Path(path)
        is_valid_path = current_path.is_dir()
    except:
        is_valid_path = False

    if is_valid_path:
        # print("valid..." + str(current_path))
        try:
            directories = get_directory_map(current_path)
            files = get_file_map(current_path)
        except:
            # print("invalid path...")

            directories = {}
            files = {}

    current_folder_page = current_file_page = 1
    ctx.lists.update(
        {
            "user.file_manager_directories": directories,
            "user.file_manager_files": files,
        }
    )

    folder_selections = list(set(directories.values()))
    folder_selections.sort(key=str.casefold)
    file_selections = list(set(files.values()))
    file_selections.sort(key=str.casefold)

    update_guis()


file_manager_window = None


def focus_file_manager():
    # this is a temporary solution for Talon 1.0 allowing the egui windows to sometimes gain focus
    window = file_manager_window
    if window and window != ui.active_window():
        actions.user.switcher_focus_window(window)


def is_tag_missing():
    return "user.file_manager" not in scope.get("tag")


def hide_pickers_if_tag_missing():
    global cached_path
    if is_tag_missing():
        actions.user.file_manager_hide_pickers()
        clear_lists()
        cached_path = None


class HidePickersJob:
    """Refocusing the file manager from an egui window has the problem that the tag is inactive when the event handler is called. This class handles this case by waiting half a second before closing the file manager to make sure the tag is still inactive"""

    __slots__ = ("job",)

    def __init__(self):
        self.job = None

    def reset_job(self):
        if self.job:
            cron.cancel(self.job)
            self.job = None

    def start_job(self):
        self.reset_job()
        self.job = cron.after("500ms", hide_pickers_if_tag_missing)


hide_pickers_job = HidePickersJob()


def win_event_handler(window):
    global cached_path, file_manager_window

    # on windows, we get events from the clock
    # and such, so this check is important
    if not window.app.exe or window != ui.active_window():
        return

    is_window_app_talon = window.app.name == "Talon"
    if is_window_app_talon and window.title in (
        FOLDERS_WINDOW_TITLE,
        FILES_WINDOW_TITLE,
    ):
        focus_file_manager()
        return

    if is_tag_missing():
        if is_mac and is_window_app_talon:
            # On Mac with Talon1.0, we could not get the window title reliably when the file manager windows are focused
            # leave them open if the current app is Talon for now
            return
        hide_pickers_job.start_job()
        return
    file_manager_window = window
    hide_pickers_job.reset_job()

    path = actions.user.file_manager_current_path()

    if path:
        if cached_path != path:
            update_lists(path)
    elif cached_path:
        clear_lists()
        actions.user.file_manager_hide_pickers()

    cached_path = path


def register_events():
    ui.register("win_title", win_event_handler)
    ui.register("win_focus", win_event_handler)


# prevent scary errors in the log by waiting for talon to be fully loaded
# before registering the events
app.register("ready", register_events)
