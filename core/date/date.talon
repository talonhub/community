date insert:
    user.deprecate_command("2026-05-10", "date insert", "date today")
    insert(user.time_format("%Y-%m-%d"))

date insert UTC:
    user.deprecate_command("2026-05-10", "date insert UTC", "date today UTC")
    insert(user.time_format_utc("%Y-%m-%d"))

date today UTC: insert(user.time_format_utc("%Y-%m-%d"))

timestamp insert: insert(user.time_format("%Y-%m-%d %H:%M:%S"))
timestamp insert high resolution: insert(user.time_format("%Y-%m-%d %H:%M:%S.%f"))
timestamp insert UTC: insert(user.time_format_utc("%Y-%m-%d %H:%M:%S"))
timestamp insert UTC high resolution:
    insert(user.time_format_utc("%Y-%m-%d %H:%M:%S.%f"))

# The commands below insert dates using the user.date_format setting.

# e.g. "date November fifth" or "date November fifth twenty twenty six".
# Enable the user.date_day_first tag to switch to day-first dictation e.g. "date five November".
<user.date_numeric>: insert(date_numeric)

# e.g. "date today", "date next week", "date next Wednesday", "date first of the month".
# See date_relative.talon-list for the full list.
<user.date_relative_numeric>: insert(date_relative_numeric)
