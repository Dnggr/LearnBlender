"""The pictures that lessons put on models, drawn by code so that they are the project's own.

Each function gives the pixels as common.write_png and common.picture_of take them: rows from the
bottom up, with red, green and blue from 0 to 255. The same call gives the same picture on every run.
"""

import numpy as np

SIZE = 512


def _noise(size: int, cells: int, seed: int) -> np.ndarray:
    """Soft clouds from 0 to 1 that go on at the other side of the picture, `cells` of them along each side."""
    grid = np.random.Generator(np.random.PCG64(seed)).random((cells, cells))
    at = np.arange(size) / size * cells
    low = at.astype(int)
    part = at - low
    part = part * part * (3 - 2 * part)
    high = (low + 1) % cells
    rows = grid[low] * (1 - part[:, None]) + grid[high] * part[:, None]
    return rows[:, low] * (1 - part) + rows[:, high] * part


def _bytes(color: np.ndarray) -> np.ndarray:
    # Steps of 4, so that the file stays small. Nobody sees them.
    return np.clip(np.rint(color / 4) * 4, 0, 255).astype(np.uint8)


def bricks() -> np.ndarray:
    """A brick wall of 1 m by 1 m: 8 rows of 4 bricks. It goes on without a seam on every side."""
    rows, columns, joint = 8, 4, 7
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    row = y * rows // SIZE
    # Every other row is moved by half a brick.
    along = (x + (row % 2) * SIZE // columns // 2) % SIZE
    column = along * columns // SIZE
    high, wide = SIZE // rows, SIZE // columns
    inside_y, inside_x = y % high, along % wide
    edge = np.minimum(np.minimum(inside_y, high - 1 - inside_y), np.minimum(inside_x, wide - 1 - inside_x))
    random = np.random.Generator(np.random.PCG64(7))
    tone = random.random((rows, columns))[row, column][:, :, None]
    dark, light = np.array([126.0, 52, 38]), np.array([188.0, 92, 62])
    brick = dark + (light - dark) * tone
    brick = brick * (0.86 + 0.28 * _noise(SIZE, 32, 1))[:, :, None] * (0.94 + 0.12 * _noise(SIZE, 128, 2))[:, :, None]
    # A little light on the upper edge of each brick and shadow under it.
    brick = brick * np.where(high - 1 - inside_y < joint + 5, 1.14, np.where(inside_y < joint + 5, 0.82, 1.0))[:, :, None]
    mortar = np.array([176.0, 168, 156]) * (0.84 + 0.2 * _noise(SIZE, 64, 3))[:, :, None]
    return _bytes(np.where((edge < joint)[:, :, None], mortar, brick))


def crate_side() -> np.ndarray:
    """One whole side of a wooden crate: a frame of four boards, upright planks in it and a board across."""
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    frame, planks = 76, 5
    dark, light = np.array([112.0, 70, 36]), np.array([176.0, 122, 70])

    def board(along, across, wide, tone, seed):
        """Wood with its grain along a board. `across` goes from 0 to `wide`."""
        rows = (along / SIZE * 512).astype(int) % SIZE
        columns = np.clip(across, 0, SIZE - 1).astype(int)
        grain = 0.5 + 0.5 * np.sin(across / 5 + 7 * _noise(SIZE, 4, seed)[rows, columns] + 2 * _noise(SIZE, 16, seed + 1)[rows, columns])
        color = dark + (light - dark) * np.clip(tone + 0.35 * (grain - 0.5) + 0.2 * (_noise(SIZE, 64, seed + 2)[rows, columns] - 0.5), 0, 1)[:, :, None]
        side = np.minimum(across, wide - across)
        return color * np.where(side < 3, 0.45, np.where(side < 8, 0.8, 1.0))[:, :, None]

    inner = SIZE - 2 * frame
    plank = np.clip((x - frame) * planks // inner, 0, planks - 1)
    tones = np.array([0.38, 0.52, 0.3, 0.46, 0.36])[plank.astype(int)]
    picture = board(y, (x - frame) % (inner / planks), inner / planks, tones, 11) * 0.8
    # The board across, from the lower left corner of the frame to the upper right one, and its shadow.
    across = (x - y) / np.sqrt(2) + 38
    along = (x + y) / np.sqrt(2)
    for shift, shade in ((9, True), (0, False)):
        on = (across + shift * -1 >= 0) & (across + shift * -1 <= 76)
        picture = np.where(on[:, :, None], picture * 0.55 if shade else board(along, across, 76, np.full_like(x, 0.62), 21), picture)
    # The frame: the two level boards lie between the two upright ones.
    for where, distance, length, seed in (
        (y < frame, y, x, 31), (y >= SIZE - frame, SIZE - 1 - y, x, 41), (x < frame, x, y, 51), (x >= SIZE - frame, SIZE - 1 - x, y, 61),
    ):
        picture = np.where(where[:, :, None], board(length, distance, frame, np.full_like(x, 0.75), seed), picture)
    # Shadow of the frame on the planks.
    inside = np.minimum(np.minimum(x, SIZE - 1 - x), np.minimum(y, SIZE - 1 - y)) - frame
    picture = np.where(((inside >= 0) & (inside < 8))[:, :, None], picture * 0.6, picture)
    for at_x in (frame / 2, SIZE - frame / 2):
        for at_y in (frame / 3, frame * 0.7, SIZE - frame * 0.7, SIZE - frame / 3):
            far = np.hypot(x - at_x, y - at_y)
            picture = np.where((far < 7)[:, :, None], np.array([70.0, 70, 74]) + 60 * (far < 3)[:, :, None], picture)
    return _bytes(picture)


# The colors of the palette, 4 by 4 squares, as you see them: the top row first, each from left to right.
PALETTE = (
    (("light stone", "#B7B3A7"), ("stone", "#8C8A84"), ("dark stone", "#5F5E5B"), ("sand", "#B49A6C")),
    (("dry moss", "#93A05C"), ("moss", "#5E7345"), ("brick", "#9A5238"), ("bone", "#DDD3B8")),
    (("light wood", "#A8763F"), ("wood", "#7A5230"), ("dark wood", "#4B3220"), ("gold", "#C9973A")),
    (("iron", "#3C3F45"), ("steel", "#838A91"), ("red cloth", "#8E2A2A"), ("water", "#2F5673")),
)
PALETTE_SIZE = 512


def palette() -> np.ndarray:
    """One picture with all colors of a kit, in large squares of one color each."""
    side = PALETTE_SIZE // len(PALETTE)
    rows = [[[int(code[start : start + 2], 16) for start in (1, 3, 5)] for _name, code in row] for row in PALETTE[::-1]]
    return np.array(rows, dtype=np.uint8).repeat(side, axis=0).repeat(side, axis=1)


def palette_place(name: str) -> tuple:
    """The U and V of the middle of a color's square."""
    count = len(PALETTE)
    return next(((column + 0.5) / count, 1 - (row + 0.5) / count) for row, line in enumerate(PALETTE) for column, (color, _code) in enumerate(line) if color == name)
