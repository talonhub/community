import datetime as dt

from talon import Module, actions, settings

mod = Module()
# Tells us the last time a notification was shown so we can
# decide when to re-show it without annoying the user too
# much
notification_last_shown = {}

mod.setting(
    "debounce_notify_interval_hours",
    type=float,
    desc="""How long, in hours, to wait before notifying the user again via debounce_notify, eg for deprecations.""",
    default=24,
)


@mod.action_class
class Actions:
    def debounce_notify(
        id: str, title: str, body: str, subtitle: str = "", sound: bool = False
    ):
        """
        Notify the user at most once every `user.debounce_notify_interval_hours` hours.

        Args:
            id: Uniquely identifies this message family; messages with the same id are debounced together.
            title: Notification title passed to `actions.app.notify`.
            body: Notification body text passed to `actions.app.notify`.
            subtitle: Optional notification subtitle passed to `actions.app.notify`.
            sound: Whether to play a notification sound via `actions.app.notify`.
        """
        last_shown = notification_last_shown.get(id)
        now = dt.datetime.now()
        debounce_hours = settings.get("user.debounce_notify_interval_hours")
        threshold = now - dt.timedelta(hours=debounce_hours)
        if not last_shown or last_shown < threshold:
            actions.app.notify(body=body, title=title, subtitle=subtitle, sound=sound)
            notification_last_shown[id] = now
