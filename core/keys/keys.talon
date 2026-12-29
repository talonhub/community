<user.letter>:
    key(letter)
    user.help_keys_handle_keypress()
(ship | uppercase) <user.letters> [(lowercase | sunk)]:
    user.insert_formatted(letters, "ALL_CAPS")
<user.symbol_key>:
    key(symbol_key)
    user.help_keys_handle_keypress()
spike <user.symbol_key>: user.end_line_with_symbol_and_start_line(symbol_key)
<user.function_key>:
    key(function_key)
    user.help_keys_handle_keypress()
<user.special_key>:
    key(special_key)
    user.help_keys_handle_keypress()
<user.keypad_key>:
    key(keypad_key)
    user.help_keys_handle_keypress()
<user.modifiers> <user.unmodified_key>:
    key("{modifiers}-{unmodified_key}")
    user.help_keys_handle_keypress()
# for key combos consisting only of modifiers, eg. `press super`.
press <user.modifiers>:
    key(modifiers)
    user.help_keys_handle_keypress()
# for consistency with dictation mode and explicit arrow keys if you need them.
press <user.keys>:
    key(keys)
    user.help_keys_handle_keypress()
