import talon

if hasattr(talon, "test_mode"):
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
