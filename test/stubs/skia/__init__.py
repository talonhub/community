class Rect:
    __slots__ = ("width", "x", "y", "height")

    def __init__(self, x, y, width, height):
        self.x = x
        self.y = y
        self.width = width
        self.height = height

    @property
    def center(self):
        return self.x + self.width / 2, self.y + self.height / 2

    def __eq__(self, value: object) -> bool:
        if not isinstance(value, Rect):
            return False

        return (
            self.x == value.x
            and self.y == value.y
            and self.width == value.width
            and self.height == value.height
        )
