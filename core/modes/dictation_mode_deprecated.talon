mode: dictation
-

go up <number_small> (line | lines):
    user.deprecate_command("2026-12-01", "go up <number_small> (line | lines)", "go <number_small> up")
    edit.up()
    repeat(number_small - 1)
go down <number_small> (line | lines):
    user.deprecate_command("2026-12-01", "go down <number_small> (line | lines)", "go <number_small> down")
    edit.down()
    repeat(number_small - 1)
go left <number_small> (word | words):
    user.deprecate_command("2026-12-01", "go left <number_small> (word | words)", "go <number_small> word left")
    edit.word_left()
    repeat(number_small - 1)
go right <number_small> (word | words):
    user.deprecate_command("2026-12-01", "go right <number_small> (word | words)", "go <number_small> word right")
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
