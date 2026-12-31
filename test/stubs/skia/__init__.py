from dataclasses import dataclass


@dataclass
class MockPoint2d:
    x: float
    y: float

    def __getitem__(self, index):
        if index == 0:
            return self.x
        if index == 1:
            return self.y
        raise IndexError(
            f"You tried to access index {index} of a MockPoint2d, which are always length 2!"
        )

    def __len__(self):
        return 2


@dataclass
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def center(self):
        return MockPoint2d(self.x + self.width / 2, self.y + self.height / 2)
