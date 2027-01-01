import talon

if hasattr(talon, "test_mode"):
    from dataclasses import dataclass
    from unittest.mock import patch

    from core.spoken_form_expansion.tree_computation import (
        SpokenFormChildren,
        SpokenFormTree,
    )

    def test_handles_empty_text():
        tree = SpokenFormTree("")
        assert tree.number_to_list == {}
        assert tree.number_to_capture == {}
        assert tree.children == SpokenFormChildren()
        assert tree.is_empty()

    @dataclass
    class MockCapture:
        name: str
        rule: str
        description: str = ""

    MOCK_CAPTURES_LIST = [
        MockCapture("user.foo", "{user.bar} <user.testing> {user.bar}"),
        MockCapture("user.testing", "test ({user.bar}+ | {user.list}) "),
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

    def _create_tree(text):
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
            return SpokenFormTree(text)

    @dataclass
    class ExpectedList:
        name: str
        is_in_registry: bool = True

        def assert_matches(self, talon_list):
            assert self.name == talon_list.name
            assert self.is_in_registry == talon_list.is_in_registry

    def _assert_lists_matches_expected(tree_lists, expected):
        assert len(tree_lists) == len(expected)
        for l, e in zip(tree_lists, expected):
            e.assert_matches(l)

    def _assert_tree_missing_captures(tree):
        assert not tree.children.captures
        assert not tree.number_to_capture

    def test_handles_single_list():
        tree = _create_tree("{user.bar}")
        expected_lists = [ExpectedList("user.bar")]
        _assert_lists_matches_expected(tree.children.lists, expected_lists)
        assert not tree.is_empty()
        _assert_tree_missing_captures(tree)
        lists = tree.children.lists
        actual = lists[0]
        assert len(tree.number_to_list) == 1
        assert tree.number_to_list[1] == actual
