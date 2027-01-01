import talon

if hasattr(talon, "test_mode"):
    from dataclasses import dataclass
    from unittest.mock import patch

    from core.spoken_form_expansion.tree_computation import (
        SpokenFormChildren,
        SpokenFormTree,
    )

    @dataclass
    class MockCapture:
        name: str
        rule: str
        description: str = ""

    MOCK_CAPTURES_LIST = [
        MockCapture(
            "user.foo",
            "{user.bar} <user.testing> {user.bar} <user.missing> <user.simple>",
        ),
        MockCapture("user.testing", "test ({user.bar}+ | {user.list}) "),
        MockCapture("user.simple", "prefix <user.testing>"),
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
    SINGLE_LIST_EXPECTED_LISTS = [ExpectedList(SINGLE_LIST_NAME)]
    SINGLE_LIST_EXPECTED_NUMBERED_TO_LIST = {1: ExpectedList(SINGLE_LIST_NAME)}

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
        third_list_name = "user.list"
        expected_lists = [
            ExpectedList(SINGLE_LIST_NAME),
            ExpectedList(missing_list_name, is_in_registry=False),
            ExpectedList(third_list_name),
        ]
        _assert_lists_matches_expected(tree.children.lists, expected_lists)
        expected_number_to_list = {
            i + 1: expected_lists[i] for i in range(len(expected_lists))
        }
        _assert_number_to_list_matches_expected(
            tree.number_to_list, expected_number_to_list
        )
        _assert_tree_missing_captures(tree)

    def test_single_capture():
        tree = _create_tree("<user.testing>")

    def test_nested_capture():
        tree = _create_tree("<user.foo>")
