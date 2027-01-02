import talon

if hasattr(talon, "test_mode"):
    from dataclasses import dataclass
    from typing import Self
    from unittest.mock import patch

    from core.spoken_form_expansion.tree_computation import (
        SpokenFormChildren,
        SpokenFormTree,
    )

    @dataclass
    class MockCapture:
        name: str
        rule: str | None
        description: str | None = ""

    FOO_CAPTURE = MockCapture(
        "user.foo",
        "{user.bar} <user.testing> {user.bar} <user.missing> <user.simple>",
        "foo!",
    )
    MISSING_CAPTURE = MockCapture("user.missing", None, None)

    TESTING_CAPTURE = MockCapture(
        "user.testing", "test ({user.bar}+ | {user.list}) ", "helps with testing"
    )
    SIMPLE_CAPTURE = MockCapture(
        "user.simple", "prefix <user.testing>", "for simple things"
    )
    MOCK_CAPTURES_LIST = [
        FOO_CAPTURE,
        TESTING_CAPTURE,
        SIMPLE_CAPTURE,
    ]
    MOCK_CAPTURES = {capture.name: capture for capture in MOCK_CAPTURES_LIST}
    MOCK_LIST = {"user.bar", "user.list"}

    def _mock_is_list_defined(name):
        return name in MOCK_LIST

    def _mock_get_capture_description(name):
        if capture := MOCK_CAPTURES.get(name):
            return capture.description
        return None

    def _mock_get_capture_rule(name):
        if capture := MOCK_CAPTURES.get(name):
            return capture.rule
        return None

    def _create_tree(text, expecting_empty=False):
        with (
            patch(
                "core.spoken_form_expansion.tree_computation._get_capture_description",
                _mock_get_capture_description,
            ),
            patch(
                "core.spoken_form_expansion.tree_computation._get_capture_rule",
                _mock_get_capture_rule,
            ),
            patch(
                "core.spoken_form_expansion.tree_computation._is_list_defined",
                _mock_is_list_defined,
            ),
        ):
            tree = SpokenFormTree(text)
            assert tree.is_empty() == expecting_empty
            if expecting_empty:
                assert tree.number_to_list == {}
                assert tree.number_to_capture == {}
                assert tree.children == SpokenFormChildren()
            return tree

    @dataclass
    class ExpectedList:
        name: str
        is_in_registry: bool = True

        def assert_matches(self, talon_list):
            assert self.name == talon_list.name
            assert self.is_in_registry == talon_list.is_in_registry

    EXPECTED_BAR_LIST = ExpectedList("user.bar")
    EXPECTED_MISSING_LIST = ExpectedList("user.missing", is_in_registry=False)
    EXPECTED_LIST_LIST = ExpectedList("user.list")

    def _assert_lists_matches_expected(tree_lists, expected):
        assert len(tree_lists) == len(expected)
        for l, e in zip(tree_lists, expected, strict=True):
            e.assert_matches(l)

    def _assert_tree_missing_captures(tree):
        assert not tree.children.captures
        assert not tree.number_to_capture

    def _assert_number_to_list_matches_expected(number_to_list, expected):
        assert number_to_list.keys() == expected.keys()
        for key in number_to_list:
            expected.get(key).assert_matches(number_to_list.get(key))

    SINGLE_LIST_NAME = "user.bar"
    SINGLE_LIST_EXPECTED_LISTS = [EXPECTED_BAR_LIST]
    SINGLE_LIST_EXPECTED_NUMBERED_TO_LIST = {1: EXPECTED_BAR_LIST}

    def test_handles_single_list():
        tree = _create_tree("{user.bar}")

        _assert_number_to_list_matches_expected(
            tree.number_to_list, SINGLE_LIST_EXPECTED_NUMBERED_TO_LIST
        )
        _assert_lists_matches_expected(tree.children.lists, SINGLE_LIST_EXPECTED_LISTS)
        _assert_tree_missing_captures(tree)

    def test_handles_single_list_repeated():
        tree = _create_tree("{user.bar} {user.bar} {user.bar}{user.bar}")

        _assert_number_to_list_matches_expected(
            tree.number_to_list, SINGLE_LIST_EXPECTED_NUMBERED_TO_LIST
        )
        _assert_lists_matches_expected(tree.children.lists, SINGLE_LIST_EXPECTED_LISTS)
        _assert_tree_missing_captures(tree)

    def test_handles_empty_text():
        _create_tree("", expecting_empty=True)

    def test_handles_no_list_or_capture():
        _create_tree(
            "user.bar (user.list) | [user.testing]+ bar*", expecting_empty=True
        )

    def test_handles_multiple_lists():
        tree = _create_tree(
            "prefix {user.bar} | {user.un_prefixed_bar} | other prefix ({user.list} | {user.bar})"
        )

        missing_list_name = "user.un_prefixed_bar"
        expected_lists = [
            EXPECTED_BAR_LIST,
            ExpectedList(missing_list_name, is_in_registry=False),
            EXPECTED_LIST_LIST,
        ]
        _assert_lists_matches_expected(tree.children.lists, expected_lists)
        expected_number_to_list = {
            i + 1: expected_lists[i] for i in range(len(expected_lists))
        }
        _assert_number_to_list_matches_expected(
            tree.number_to_list, expected_number_to_list
        )
        _assert_tree_missing_captures(tree)

    @dataclass
    class ExpectedCapture:
        expected_root: MockCapture
        lists: list[ExpectedList]
        captures: list[Self]

    def _assert_capture_matches_expected(capture, expected: ExpectedCapture):
        assert capture.name == expected.expected_root.name
        assert capture.description == expected.expected_root.description
        assert capture.rule == expected.expected_root.rule
        if not capture.children.is_empty() or expected.lists or expected.captures:
            _assert_children_match(capture.children, expected.captures, expected.lists)

    def _assert_captures_matches_expected(captures, expected: list[ExpectedCapture]):
        assert len(captures) == len(expected)
        for c, e in zip(captures, expected, strict=True):
            _assert_capture_matches_expected(c, e)

    def _assert_children_match(children, expected_captures, expected_lists):
        actual_captures = children.captures
        actual_lists = children.lists
        _assert_lists_matches_expected(actual_lists, expected_lists)
        _assert_captures_matches_expected(actual_captures, expected_captures)

    EXPECTED_TESTING_CAPTURE = ExpectedCapture(
        TESTING_CAPTURE,
        [EXPECTED_BAR_LIST, EXPECTED_LIST_LIST],
        [],
    )

    def _assert_number_to_capture_matches_expected(number_to_capture, expected):
        assert number_to_capture.keys() == expected.keys()
        for key in number_to_capture:
            a = number_to_capture.get(key)
            e = expected.get(key)
            _assert_capture_matches_expected(a, e)

    # note that the id numbers are assigned going across the current level and for each item doing depth first
    def test_single_capture():
        tree = _create_tree("<user.testing>")
        assert len(tree.children.captures) == 1
        assert not tree.children.lists
        _assert_capture_matches_expected(
            tree.children.captures[0], EXPECTED_TESTING_CAPTURE
        )
        expected_number_to_list = {
            1: EXPECTED_BAR_LIST,
            2: EXPECTED_LIST_LIST,
        }
        _assert_number_to_list_matches_expected(
            tree.number_to_list, expected_number_to_list
        )
        expected_number_to_capture = {1: EXPECTED_TESTING_CAPTURE}
        _assert_number_to_capture_matches_expected(
            tree.number_to_capture, expected_number_to_capture
        )

    EXPECTED_MISSING_CAPTURE = ExpectedCapture(MISSING_CAPTURE, [], [])
    EXPECTED_SIMPLE_CAPTURE = ExpectedCapture(
        SIMPLE_CAPTURE, [], [EXPECTED_TESTING_CAPTURE]
    )
    EXPECTED_FOO_CAPTURE = ExpectedCapture(
        FOO_CAPTURE,
        [EXPECTED_BAR_LIST],
        [
            EXPECTED_TESTING_CAPTURE,
            EXPECTED_MISSING_CAPTURE,
            EXPECTED_SIMPLE_CAPTURE,
        ],
    )

    FOO_EXPECTED_NUMBER_TO_LIST = {
        1: EXPECTED_BAR_LIST,
        2: EXPECTED_LIST_LIST,
    }

    FOO_EXPECTED_NUMBER_TO_CAPTURE = {
        1: EXPECTED_FOO_CAPTURE,
        2: EXPECTED_TESTING_CAPTURE,
        3: EXPECTED_MISSING_CAPTURE,
        4: EXPECTED_SIMPLE_CAPTURE,
    }

    def test_nested_capture():
        tree = _create_tree("<user.foo>")
        _assert_capture_matches_expected(
            tree.children.captures[0], EXPECTED_FOO_CAPTURE
        )
        assert len(tree.children.captures) == 1
        assert not tree.children.lists
        _assert_number_to_list_matches_expected(
            tree.number_to_list, FOO_EXPECTED_NUMBER_TO_LIST
        )
        _assert_number_to_capture_matches_expected(
            tree.number_to_capture, FOO_EXPECTED_NUMBER_TO_CAPTURE
        )

    def test_multiple_captures():
        tree = _create_tree("<user.foo> <user.testing> <user.foo>")
        expected_captures = [EXPECTED_FOO_CAPTURE, EXPECTED_TESTING_CAPTURE]
        _assert_children_match(tree.children, expected_captures, [])
        _assert_number_to_list_matches_expected(
            tree.number_to_list, FOO_EXPECTED_NUMBER_TO_LIST
        )
        _assert_number_to_capture_matches_expected(
            tree.number_to_capture, FOO_EXPECTED_NUMBER_TO_CAPTURE
        )

    def test_different_multiple_captures():
        tree = _create_tree("<user.simple> <user.testing> <user.foo>")
        expected_captures = [
            EXPECTED_SIMPLE_CAPTURE,
            EXPECTED_TESTING_CAPTURE,
            EXPECTED_FOO_CAPTURE,
        ]
        _assert_children_match(tree.children, expected_captures, [])

    def test_multiple_lists_and_captures():
        tree = _create_tree(
            "{user.list} <user.foo> <user.testing> <user.foo> {user.bar}"
        )
        expected_lists = [EXPECTED_LIST_LIST, EXPECTED_BAR_LIST]
        expected_captures = [EXPECTED_FOO_CAPTURE, EXPECTED_TESTING_CAPTURE]
        _assert_children_match(tree.children, expected_captures, expected_lists)
        _assert_number_to_capture_matches_expected(
            tree.number_to_capture, FOO_EXPECTED_NUMBER_TO_CAPTURE
        )
        expected_number_to_list = {1: EXPECTED_LIST_LIST, 2: EXPECTED_BAR_LIST}
        _assert_number_to_list_matches_expected(
            tree.number_to_list, expected_number_to_list
        )
