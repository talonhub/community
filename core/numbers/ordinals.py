from talon import Context, Module

# The primitive ordinal words in English below a hundred.
ordinal_words = {
    0: "zeroth",
    1: "first",
    2: "second",
    3: "third",
    4: "fourth",
    5: "fifth",
    6: "sixth",
    7: "seventh",
    8: "eighth",
    9: "ninth",
    10: "tenth",
    11: "eleventh",
    12: "twelfth",
    13: "thirteenth",
    14: "fourteenth",
    15: "fifteenth",
    16: "sixteenth",
    17: "seventeenth",
    18: "eighteenth",
    19: "nineteenth",
    20: "twentieth",
    30: "thirtieth",
    40: "fortieth",
    50: "fiftieth",
    60: "sixtieth",
    70: "seventieth",
    80: "eightieth",
    90: "ninetieth",
}
tens_words = [
    "zero",
    "ten",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
]

# ordinal_numbers maps ordinal words into their corresponding numbers.
ordinal_numbers = {}
ordinal_small = {}
# ordinal_days covers the days of a month (1-31)
ordinal_days = {}

for n in range(1, 100):
    if n in ordinal_words:
        word = ordinal_words[n]
    else:
        tens, units = divmod(n, 10)
        assert 1 < tens < 10, "we have already handled all ordinals < 20"
        assert units > 0, "we have already handled all ordinals divisible by ten"
        word = f"{tens_words[tens]} {ordinal_words[units]}"
    if n <= 20:
        ordinal_small[word] = str(n)
    if n <= 31:
        ordinal_days[word] = str(n)
    ordinal_numbers[word] = str(n)


mod = Module()
ctx = Context()

mod.list("ordinals", "List of ordinals (1-99)")
mod.list("ordinals_small", "List of small ordinals (1-20)")

ctx.lists["user.ordinals"] = ordinal_numbers
ctx.lists["user.ordinals_small"] = ordinal_small


@mod.capture(rule="{user.ordinals}")
def ordinals(m) -> int:
    """Returns a single ordinal as an integer"""
    return int(m.ordinals)


@mod.capture(rule="{user.ordinals_small}")
def ordinals_small(m) -> int:
    """Returns a single small ordinal as an integer"""
    return int(m.ordinals_small)


@mod.action_class
class Actions:
    def ordinals_from_number(number: int) -> str:
        """Returns the English ordinal for a number, e.g. "1st", "22nd" or "11th\""""
        if 11 <= number % 100 <= 13:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
        return f"{number}{suffix}"
