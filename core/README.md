# core

This folder contains `edit_settings.talon`, which has a command to open various [settings](https://github.com/talonhub/community?tab=readme-ov-file#settings) files. As an overview of what commands the subfolders contain:

- `abbreviate` has a command for the use of abbreviations
- `breaking_changes` supports opening the breaking changes file and getting its path.
- `app_switcher` does not have commands but has the implementation of functions that allow for switching between applications
- `command_client` has the client code for communicating with the VSCode command server
- `contacts` has captures for inserting contact information including name and email.
- `dates` has commands and captures for writing dates, including relative dates such as `date tomorrow`, and the current time
- `edit` has commands for navigating and editing text with copy, paste, etc., as well as commands for zooming in and out
- `edit_text_file` has a command for opening configuration files including .talon-list and .csv files
- `file_extension` has a command for inserting file extensions
- `formatters` has commands for formatting text
- `gui` has code for building user interfaces with egui
- `help` has commands to open various help menus, as described in the top level [README](https://github.com/talonhub/community?tab=readme-ov-file#getting-started-with-talon)
- `homophones` has commands to replace words with their homophones
- `keys` has commands for [pressing keys](https://github.com/talonhub/community?tab=readme-ov-file#keys)
- `menu_choose` has commands for picking an item from a dropdown.
- `modes` has commands for switching between dictation, command, and sleep mode, as well as for forcing a certain [programming language](https://github.com/talonhub/community?tab=readme-ov-file#programming-languages) mode
- `mouse_grid` has commands to use a grid on the screen to click at a specific location
- `navigation` has commands for going back and forward in an application
- `numbers` has the command for writing a number
- `screens` has a command for talon to show the index associated with each of your computer screens for the sake of moving windows to different screens
- `snippets` has commands for inserting snippets of code for various languages
- `stored_state_management` has actions for storing and reading data saved in files
- `text` has commands for inserting and reformatting text
- `top_level_domain` has commands for inserting top level domains
- `vocabulary` has commands for adding new words to be recognized and for having certain words automatically be replaced by others
- `websites_and_search_engines` has commands for opening websites, following links, and making browser searches
- `windows_and_tabs` has commands for tab and [window management](https://github.com/talonhub/community?tab=readme-ov-file#window-management), launching and switching between different applications, and snapping application windows to different locations on the screen
