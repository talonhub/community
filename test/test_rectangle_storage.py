import talon

if hasattr(talon, "test_mode"):
    from core.gui.rectangle_storage import RelativeRectangle

    def test_can_load_version_one_rectangle_from_dictionary():
        dictionary = {"x": 0.5, "y": 0.4, "width": 0.3, "height": 0.2, "version": 1}
        rectangle = RelativeRectangle(**dictionary)
        for attribute in dictionary:
            assert dictionary[attribute] == getattr(rectangle, attribute)
