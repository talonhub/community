mode: dictation
-

^press <user.modifiers>$: key(modifiers)
^press <user.keys>$: key(keys)

# Everything here should call `user.dictation_insert()` instead of `insert()`, to correctly auto-capitalize/auto-space.
<user.raw_prose>: user.dictation_insert(raw_prose)
cap: user.dictation_format_cap()
# Hyphenated variants are for Dragon.
no cap | no-caps: user.dictation_format_no_cap()
no space | no-space: user.dictation_format_no_space()
^cap that$: user.dictation_reformat_cap()
^(no cap | no-caps) that$: user.dictation_reformat_no_cap()
^(no space | no-space) that$: user.dictation_reformat_no_space()

# Navigation
go <number_small> up:
    edit.up()
    repeat(number_small - 1)

go <number_small> down:
    edit.down()
    repeat(number_small - 1)

go <number_small> right:
    edit.right()
    repeat(number_small - 1)

go <number_small> left:
    edit.left()
    repeat(number_small - 1)

go <number_small> (word | words) left:
    edit.word_left()
    repeat(number_small - 1)
go <number_small> (word | words) right:
    edit.word_right()
    repeat(number_small - 1)

go line start: edit.line_start()
go line end: edit.line_end()

# Selection
select <number_small> word left:
    edit.extend_word_left()
    repeat(number_small - 1)
select <number_small> word right:
    edit.extend_word_right()
    repeat(number_small - 1)
select <number_small> left:
    edit.extend_left()
    repeat(number_small - 1)
select <number_small> right:
    edit.extend_right()
    repeat(number_small - 1)

# Deletion
clear <number_small> word left:
    edit.extend_word_left()
    repeat(number_small - 1)
    edit.delete()
clear <number_small> word right:
    edit.extend_word_right()
    repeat(number_small - 1)
    edit.delete()
clear <number_small> left:
    edit.extend_left()
    repeat(number_small - 1)
    edit.delete()
clear <number_small> right:
    edit.extend_right()
    repeat(number_small - 1)
    edit.delete()

# Deprecated commands

go up <number_small> (line | lines):
    user.deprecate_command("2026-12-01", "go up <number_small> (line | lines)", "go <number_small> up")
    edit.up()
    repeat(number_small - 1)
go down <number_small> (line | lines):
    user.deprecate_command("2026-12-01", "go down <number_small> (line | lines)", "go <number_small> down")
    edit.down()
    repeat(number_small - 1)
go left <number_small> (word | words):
    user.deprecate_command("2026-12-01", "go left <number_small> (word | words)", "go <number_small> (word | words) left")
    edit.word_left()
    repeat(number_small - 1)
go right <number_small> (word | words):
    user.deprecate_command("2026-12-01", "go right <number_small> (word | words)", "go <number_small> (word | words) right")
    edit.word_right()
    repeat(number_small - 1)
go left <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "go left <number_small> (character | characters)", "go <number_small> left")
    edit.left()
    repeat(number_small - 1)
go right <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "go right <number_small> (character | characters)", "go <number_small> right")
    edit.right()
    repeat(number_small - 1)

select left <number_small> (word | words):
    user.deprecate_command("2026-12-01", "select left <number_small> (word | words)", "select <number_small> word left")
    edit.extend_word_left()
    repeat(number_small - 1)
select right <number_small> (word | words):
    user.deprecate_command("2026-12-01", "select right <number_small> (word | words)", "select <number_small> word right")
    edit.extend_word_right()
    repeat(number_small - 1)
select left <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "select left <number_small> (character | characters)", "select <number_small> left")
    edit.extend_left()
    repeat(number_small - 1)
select right <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "select right <number_small> (character | characters)", "select <number_small> right")
    edit.extend_right()
    repeat(number_small - 1)

clear left <number_small> (word | words):
    user.deprecate_command("2026-12-01", "clear left <number_small> (word | words)", "clear <number_small> word left")
    edit.extend_word_left()
    repeat(number_small - 1)
    edit.delete()
clear right <number_small> (word | words):
    user.deprecate_command("2026-12-01", "clear right <number_small> (word | words)", "clear <number_small> word right")
    edit.extend_word_right()
    repeat(number_small - 1)
    edit.delete()
clear left <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "clear left <number_small> (character | characters)", "clear <number_small> left")
    edit.extend_left()
    repeat(number_small - 1)
    edit.delete()
clear right <number_small> (character | characters):
    user.deprecate_command("2026-12-01", "clear right <number_small> (character | characters)", "clear <number_small> right")
    edit.extend_right()
    repeat(number_small - 1)
    edit.delete()

# End of deprecated section

# Formatting
formatted <user.format_text>: user.dictation_insert_raw(format_text)
^format selection <user.formatters>$: user.formatters_reformat_selection(formatters)

# Corrections
nope that | scratch that: user.clear_last_phrase()
(nope | scratch) selection: edit.delete()
select that: user.select_last_phrase()
spell that <user.letters>: user.dictation_insert(letters)
spell that <user.formatters> <user.letters>:
    result = user.formatted_text(letters, formatters)
    user.dictation_insert_raw(result)

# Escape, type things that would otherwise be commands
^escape <user.text>$: user.dictation_insert(user.text)
