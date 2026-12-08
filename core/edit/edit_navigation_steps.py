from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Literal

from talon import Context, Module, actions, settings


@dataclass
class NavigationStep:
    modifier: Literal[
        "wordLeft", "wordRight", "word", "left", "right", "lineUp", "lineDown"
    ]
    count: int


mod = Module()


def _create_navigation_step(m):
    """Create the navigation step from the capture input"""
    count = 1
    modifier = m.edit_modifier_repeatable

    with suppress(AttributeError):
        count = m.number_small

    return NavigationStep(
        modifier=modifier,
        count=count,
    )


@mod.capture(rule="[<number_small>] {user.edit_modifier_repeatable}")
def navigation_step(m) -> NavigationStep:
    return _create_navigation_step(m)


dictation_mode_ctx = Context()
dictation_mode_ctx.matches = r"""
mode: dictation
and not mode: command
"""


@dictation_mode_ctx.capture(
    "user.navigation_step", rule="<number_small> {user.edit_modifier_repeatable}"
)
def dictation_mode_navigation_step(m) -> NavigationStep:
    return _create_navigation_step(m)


@mod.action_class
class Actions:
    def perform_navigation_steps(steps: list[NavigationStep]):
        """Navigate by a series of steps"""
        for step in steps:
            actions.user.performed_navigation_step(step)

    def performed_navigation_step(step: NavigationStep):
        """Perform a navigation step"""
        match step.modifier:
            case "wordLeft":
                repeat_action(actions.edit.word_left, step.count, True)
            case "wordRight":
                repeat_action(actions.edit.word_right, step.count, True)
            case "word":
                repeat_action(actions.edit.word_right, step.count, True)
            case "left":
                repeat_action(actions.edit.left, step.count)
            case "right":
                repeat_action(actions.edit.right, step.count)
            case "lineUp":
                repeat_action(actions.edit.up, step.count)
            case "lineDown":
                repeat_action(actions.edit.down, step.count)


def repeat_action(action: Callable[[], None], count: int, delay: bool = False):
    delay_string = None

    if delay:
        delay_string = f"{settings.get('user.edit_command_word_selection_delay')}ms"

    for _ in range(count):
        action()

        if delay_string:
            actions.sleep(delay_string)
