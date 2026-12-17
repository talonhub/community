import math
import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from talon import actions, registry, settings


@dataclass
class ContextHelpState:
    # context name -> commands
    context_command_map: dict = field(default_factory=dict)
    # context name -> actual context
    context_map: dict = field(default_factory=dict)
    # rule word -> Set[(context name, rule)]
    rule_word_map: dict[str, set[tuple[str, str]]] = field(
        default_factory=lambda: defaultdict(set)
    )
    current_context_page: int = 1
    _selected_context: str | None = None
    selected_context_page: int = 1
    # sorted list of diplay names
    _sorted_display_list: list = field(default_factory=list)
    show_enabled_contexts_only: bool = False
    cached_active_contexts: set = field(default_factory=set)
    total_page_count: int = 1
    search_phrase: str | None = None
    # display names -> context name
    display_name_to_context_name_map: dict = field(default_factory=dict)
    on_command_map_refresh_callback: Callable | None = None

    def get_search_commands(self) -> dict[str, tuple[str, str]]:
        tokens = self.search_phrase.split(" ")
        rule_word_map = self.rule_word_map

        viable_commands = rule_word_map[tokens[0]]
        for token in tokens[1:]:
            viable_commands &= rule_word_map[token]

        # sets have no stable sort order, unlike dicts
        viable_commands = list(viable_commands)
        viable_commands.sort()

        commands_grouped = defaultdict(list)
        for context, rule in viable_commands:
            command = self.context_command_map[context][rule]
            commands_grouped[context].append((rule, command))

        return commands_grouped

    def format_context_title(self, context_name: str) -> str:
        return "{} [{}]".format(
            context_name,
            (
                "ACTIVE"
                if self.context_map.get(context_name) in self.cached_active_contexts
                else "INACTIVE"
            ),
        )

    def get_total_context_pages(self) -> int:
        return math.ceil(
            len(self.sorted_display_list)
            / settings.get("user.help_max_contexts_per_page")
        )

    @property
    def sorted_display_list(self):
        return self._sorted_display_list

    @sorted_display_list.setter
    def sorted_display_list(self, new_value):
        self._sorted_display_list = new_value
        self.total_page_count = self.get_total_context_pages()

    def format_context_label(self, context_label: str) -> str:
        context_name = self.display_name_to_context_name_map[context_label]
        should_show_asterisk: bool = (
            not self.show_enabled_contexts_only
            and self.context_map.get(context_name) in self.cached_active_contexts
        )
        postfix: str = "*" if should_show_asterisk else ""

        return f". {context_label}{postfix}"

    def update_context_information(self):
        if self.selected_context is None:
            self.refresh_context_command_map()
        else:
            self.cached_active_contexts = registry.last_active_contexts

    def refresh_context_command_map(self):
        """Update information on command contexts"""
        active_contexts = registry.last_active_contexts
        active_context_cache = set()

        local_context_map = {}
        local_display_name_to_context_name_map = {}
        local_context_command_map = {}
        cached_context_names = {}

        for context_name, context in registry.contexts.items():
            splits = context_name.split(".")
            if splits[-1] != "talon" or (
                self.show_enabled_contexts_only and context not in active_contexts
            ):
                continue
            current_context_map = {
                str(val.rule.rule): val.script.code
                for command_alias, val in context.commands.items()
                if not self.show_enabled_contexts_only
                or command_alias in registry.commands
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

        self.context_map = local_context_map
        self.context_command_map = local_context_command_map
        self.sorted_display_list = get_sorted_display_keys(
            local_context_map,
            local_display_name_to_context_name_map,
        )
        self.show_enabled_contexts_only = self.show_enabled_contexts_only
        self.display_name_to_context_name_map = local_display_name_to_context_name_map
        self.rule_word_map = refresh_rule_word_map(local_context_command_map)

        if self.on_command_map_refresh_callback:
            self.on_command_map_refresh_callback(cached_context_names)
        self.cached_active_contexts = active_context_cache

    def get_selected_context_commands(self):
        return self.context_command_map[self.selected_context].items()

    def _compute_next_page(self, page):
        if page != self.total_page_count:
            return page + 1
        return 1

    def _compute_previous_page(self, page):
        if page != 1:
            return page - 1
        return self.total_page_count

    def page_next(self):
        if self.is_context_selected:
            self.selected_context_page = self._compute_next_page(
                self.selected_context_page
            )
        else:
            self.current_context_page = self._compute_next_page(
                self.current_context_page
            )

    def page_previous(self):
        if self.is_context_selected:
            self.selected_context_page = self._compute_previous_page(
                self.selected_context_page
            )
        else:
            self.current_context_page = self._compute_previous_page(
                self.current_context_page
            )

    @property
    def is_context_selected(self):
        return self.selected_context is not None or self.search_phrase is not None

    def is_valid_index(self, index):
        return index < settings.get("user.help_max_contexts_per_page") and (  # noqa: SIM102
            (self.current_context_page - 1)
            * settings.get("user.help_max_contexts_per_page")
            + index
            < len(self.sorted_display_list)
        )

    def select_index(self, index):
        self.selected_context = self.display_name_to_context_name_map[
            self.sorted_display_list[
                (self.current_context_page - 1)
                * settings.get("user.help_max_contexts_per_page")
                + index
            ][0]
        ]

    def clear_selected_context_page(self):
        self.selected_context = None

    @property
    def selected_context(self):
        return self._selected_context

    @selected_context.setter
    def selected_context(self, new_value):
        self._selected_context = new_value
        self.selected_context_page = 1

    def get_items_on_page(self):
        current_item_index = 1
        for display_name, group, _ in self.sorted_display_list:
            target_page = get_context_page(current_item_index)
            if self.current_context_page == target_page:
                yield display_name, group
            current_item_index += 1


def is_any_context_command_active(context) -> bool:
    """Returns if any command in the context is active"""
    return any(command_alias in registry.commands for command_alias in context.commands)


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


# translates 1-based index -> actual index in sorted_context_map_keys
def get_context_page(index: int) -> int:
    return math.ceil(index / settings.get("user.help_max_contexts_per_page"))
