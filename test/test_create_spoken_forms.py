import talon

if hasattr(talon, "test_mode"):
    # Only include this when we're running tests

    import itertools
    from collections.abc import Callable

    from talon import actions

    import core.abbreviate
    import core.user_settings

    # we need to replace the track_csv_list decorator for unit tests.
    CallbackT = Callable[[dict[str, str]], None]
    DecoratorT = Callable[[CallbackT], CallbackT]

    def track_csv_list_test(
        filename: str,
        headers: tuple[str, str],
        default: dict[str, str] = None,
        is_spoken_form_first: bool = False,
    ) -> DecoratorT:
        def decorator(fn: CallbackT) -> CallbackT:
            extensions = {
                "dot see sharp": ".cs",
            }
            abbreviations = {"source": "src", "whats app": "WhatsApp"}
            if filename == "abbreviations.csv":
                fn(abbreviations)
            elif filename == "file_extensions.csv":
                fn(extensions)

        return decorator

    # replace track_csv_list before importing create_spoken_forms
    core.user_settings.track_csv_list = track_csv_list_test

    import core.create_spoken_forms

    def test_excludes_words():
        result = actions.user.create_spoken_forms("hi world", ["world"], 0, True)

        assert "world" not in result
        assert "hi world" in result

    def test_handles_empty_input():
        result = actions.user.create_spoken_forms("", None, 0, True)

        assert result == []

    def test_handles_minimum_term_length():
        result = actions.user.create_spoken_forms("hi world", None, 3, True)

        assert "hi" not in result
        assert "world" in result

    def test_handles_generate_subsequences():
        result = actions.user.create_spoken_forms("hi world", None, 0, False)

        assert "world" not in result
        assert "hi world" in result

    def test_expands_special_chars():
        result = actions.user.create_spoken_forms("hi $world", None, 0, True)

        assert "hi world" in result

    def test_expands_file_extensions():
        result = actions.user.create_spoken_forms("hi .cs", None, 0, True)

        assert "hi dot see sharp" in result

    def test_expands_abbreviations():

        result = actions.user.create_spoken_forms("src", None, 0, True)

        assert "source" in result
        assert "src" in result

        result = actions.user.create_spoken_forms("WhatsApp", None, 0, True)

        assert "whats app" in result

    def test_expand_upper_case():
        result = actions.user.create_spoken_forms("LICENSE", None, 0, True)

        assert "license" in result
        assert "L I C E N S E" in result

    def test_small_word_to_upper_case():
        result = actions.user.create_spoken_forms("vm", None, 0, True)

        assert "V M" in result

    def test_explode_packed_words():
        result = actions.user.create_spoken_forms("README", None, 0, True)

        assert "read me" in result

    def test_email():
        result = actions.user.create_spoken_forms("stupid@test.com", None, 0, True)
        assert "stupid at test dot com" in result

    def test_symbol_removal():
        result = actions.user.create_spoken_forms("$ this_is_a-'test'", None, 0, True)

        assert "this is a test" in result

    def test_and_symbol():
        result = actions.user.create_spoken_forms("movies & tv", None, 0, True)

        assert "movies tv" in result
        assert "movies and tv" in result

    def test_apostrophe_stripping():
        result = actions.user.create_spoken_forms("Sam's club", None, 0, True)

        assert "sams club" in result

    def test_curly_apostrophe_stripping():
        result = actions.user.create_spoken_forms("Don’t Save", None, 0, True)

        assert "dont save" in result
        assert "don t save" not in result
        assert "don" not in result

        straight = actions.user.create_spoken_forms("Don't Save", None, 0, True)
        assert set(result) == set(straight)

    def test_properties():
        """
        Throw some random inputs at the function to make sure it behaves itself
        """

        def _example_generator():
            pieces = ["hi", "world", "dollar", ".cs", "1900"]
            params = list(
                itertools.product(
                    [None, ["world"], ["dot"]],  # Dot is from the expanded ".cs"
                    [0, 3],
                    [True, False],
                )
            )
            count = 0
            while True:
                for exclude, min_count, subseq in params:
                    for tokens in itertools.combinations(pieces, r=count):
                        yield (tokens, exclude, min_count, subseq)
                count += 1

        examples = itertools.islice(_example_generator(), 0, 100)
        for tokens, exclude, min_count, subseq in examples:
            source = " ".join(tokens)
            result = actions.user.create_spoken_forms(
                source, exclude, min_count, subseq
            )

            statement = (
                f'create_spoken_forms("{source}", {exclude}, {min_count}, {subseq})'
            )

            # No duplicates in result
            assert len(result) == len(set(result)), statement

            # No empty strings in result
            assert "" not in result, statement

            # Generates a form if we give it a non-empty input
            if len(tokens) > 0:
                assert len(result) >= 1, statement

            # Generated forms at least as numerous as input if subseq is True
            if subseq:
                assert len(result) >= len(tokens), statement

    def _assert_year_spoken_form_matches_expected(year: str, expected: str):
        result = core.create_spoken_forms.create_spoken_form_years(year)
        print(
            f"test_year: test string = {year}, result = {result}, expected = {expected}"
        )
        assert result == expected

    def test_eleven_hundred_year():
        _assert_year_spoken_form_matches_expected("1100", "eleven hundred")

    def test_teen_century_single_digit_year():
        _assert_year_spoken_form_matches_expected("1905", "nineteen five")

    def test_teen_century_decade_year():
        _assert_year_spoken_form_matches_expected("1910", "nineteen ten")

    def test_teen_century_two_digit_year():
        _assert_year_spoken_form_matches_expected("1925", "nineteen twenty five")

    def test_single_digit_century_hundred_year():
        _assert_year_spoken_form_matches_expected("2000", "two thousand")

    def test_single_digit_century_single_digit_year():
        _assert_year_spoken_form_matches_expected("2005", "two thousand five")

    def test_tens_century_decade_year():
        _assert_year_spoken_form_matches_expected("2020", "twenty twenty")

    def test_tens_century_teen_year():
        _assert_year_spoken_form_matches_expected("2019", "twenty nineteen")

    def test_tens_century_two_digit_year():
        _assert_year_spoken_form_matches_expected("2085", "twenty eighty five")

    def test_two_digit_century_hundred_year():
        _assert_year_spoken_form_matches_expected("2100", "twenty one hundred")

    def test_two_digit_century_single_digit_year():
        _assert_year_spoken_form_matches_expected("2105", "twenty one five")

    def test_two_digit_century_two_digit_year():
        _assert_year_spoken_form_matches_expected("9999", "ninety nine ninety nine")
