from dataclasses import dataclass


@dataclass
class MockPoint2d:
    x: float
    y: float


@dataclass
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def center(self):
        return MockPoint2d(self.x + self.width / 2, self.y + self.height / 2)
