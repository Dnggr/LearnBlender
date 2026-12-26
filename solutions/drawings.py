"""Line drawings of a model from the front and from the side, for the lesson about reference pictures.

Each drawing is a square sheet that shows `sheet` meters each way. The corners of a drawing are given in meters: from
the middle line to the right, and up from the ground line. The rows of pixels go from the bottom up, as
common.write_png takes them. The same call gives the same picture on every run.
"""

import numpy as np

SIZE = 1024
PAPER, LINE, FINE, GUIDE, HEAD = (244, 239, 228), (43, 45, 51), (118, 116, 112), (201, 83, 58), (74, 122, 168)
STEEL, FIRE, WOOD, DARK = (203, 208, 214), (242, 180, 120), (216, 186, 146), (120, 126, 136)

# The strokes of the few letters that a sheet needs, on a grid of 4 across and 6 up.
LETTERS = {
    "F": [[(0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "R": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    "O": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "S": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "I": [[(2, 0), (2, 6)]],
    "D": [[(0, 0), (0, 6), (2, 6), (4, 4), (4, 2), (2, 0), (0, 0)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    " ": [],
}


class Sheet:
    """A sheet with a middle line, a ground line and a word in the corner."""

    # How much thicker the lines are. The small copies on the page need it, or their lines are gone.
    bold = 1.0

    def __init__(self, sheet: float, ground: float, word: str):
        """`ground` is where the ground line lies, as a share of the height of the sheet."""
        self.sheet, self.ground = sheet, ground
        self.pixels = np.empty((SIZE, SIZE, 3))
        self.pixels[:] = PAPER
        self.word = word

    def at(self, points) -> np.ndarray:
        """Places in meters as pixels, from the lower left corner."""
        points = np.array(points, float)
        return np.stack([(points[:, 0] / self.sheet + 0.5) * SIZE, (points[:, 1] / self.sheet + self.ground) * SIZE], axis=1)

    def share(self, points) -> list:
        """Places in meters as shares of the sheet, for the checks."""
        return [[round(float(x), 4), round(float(y), 4)] for x, y in self.at(points) / SIZE]

    def fill(self, points, color):
        corners = self.at(points)
        y, x = np.mgrid[0:SIZE, 0:SIZE] + 0.5
        inside = np.zeros((SIZE, SIZE), bool)
        for (x1, y1), (x2, y2) in zip(corners, np.roll(corners, -1, axis=0)):
            if y1 != y2:
                inside ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        self.pixels[inside] = color

    def _stroke(self, a, b, width, color):
        reach = width / 2 + 1
        low = np.maximum(np.floor(np.minimum(a, b) - reach), 0).astype(int)
        high = np.minimum(np.ceil(np.maximum(a, b) + reach), SIZE).astype(int)
        y, x = np.mgrid[low[1] : high[1], low[0] : high[0]] + 0.5
        along = b - a
        part = np.clip(((x - a[0]) * along[0] + (y - a[1]) * along[1]) / max(along @ along, 1e-9), 0, 1)
        far = np.hypot(x - a[0] - part * along[0], y - a[1] - part * along[1])
        cover = np.clip(width / 2 - far + 0.5, 0, 1)[:, :, None]
        spot = self.pixels[low[1] : high[1], low[0] : high[0]]
        spot[:] = spot * (1 - cover) + np.array(color) * cover

    def line(self, points, width=3.0, color=LINE, closed=False, dash=0.0):
        """A line through points in meters. `dash` is the length of a dash and of a gap, in pixels."""
        corners, width = self.at(points), width * self.bold
        ends = np.roll(corners, -1, axis=0) if closed else corners[1:]
        for a, b in zip(corners, ends):
            if not dash:
                self._stroke(a, b, width, color)
                continue
            length = np.hypot(*(b - a))
            for start in np.arange(0, length, 2 * dash):
                self._stroke(a + (b - a) * start / length, a + (b - a) * min(start + dash, length) / length, width, color)

    def done(self) -> np.ndarray:
        """The guides and the word go on last, so that nothing hides them."""
        half = self.sheet / 2
        low, high = -self.ground * self.sheet, (1 - self.ground) * self.sheet
        self.line([(0, low), (0, high)], 2, GUIDE, dash=14)
        self.line([(-half, 0), (half, 0)], 3, GUIDE)
        pixel = self.sheet / SIZE
        for number, letter in enumerate(self.word):
            for stroke in LETTERS[letter]:
                self.line([(-half + (36 + 40 * number + 6 * x) * pixel, high - (76 - 6 * y) * pixel) for x, y in stroke], 4, FINE)
        # Steps of 12, so that the file stays small. Nobody sees them.
        return np.clip(np.rint(self.pixels / 12) * 12, 0, 255).astype(np.uint8)


def both_sides(right) -> list:
    """The whole outline of something with two equal sides, from the points of its right half, from below to above."""
    left = [(-x, z) for x, z in reversed(right) if x > 0]
    return [*right, *left]


# The helmet: how wide each row of points is, and how far it reaches to the front and to the back. In meters, with the
# rim on the ground. It fits around the head of the fighter of 5-07, whose chin is 0.03 above the rim.
HELMET = {
    "sheet": 0.6, "ground": 0.15,
    "rows": [0, 0.04, 0.11, 0.18, 0.25, 0.3],
    "wide": [0.125, 0.112, 0.128, 0.128, 0.105, 0.05],
    "front": [-0.185, -0.165, -0.195, -0.195, -0.16, -0.08],
    "back": [0.155, 0.165, 0.195, 0.195, 0.16, 0.08],
    # The crest from the brow over the top to the neck, and half its width.
    "crest": [(-0.215, 0.2), (-0.175, 0.3), (-0.085, 0.36), (0.03, 0.345), (0.13, 0.4), (0.235, 0.3), (0.225, 0.185)],
    "crest_wide": 0.012,
    "round": 1.2,
    "slit": 0.014,
}
# The head of the fighter, seen from the front (half) and from the side, moved to the middle of the helmet.
HEAD_FRONT = [(0, 0.01), (0.075, 0.01), (0.088, 0.03), (0.097, 0.1), (0.097, 0.17), (0.087, 0.25)]
HEAD_SIDE = [(-0.075, 0.01), (-0.128, 0.03), (-0.154, 0.1), (-0.154, 0.17), (-0.123, 0.25), (0.123, 0.25), (0.154, 0.17), (0.154, 0.1), (0.128, 0.03), (0.075, 0.01)]

# The shield of the exercise: rows from the tip up, half its width, the front of its middle and the back of its rim.
SHIELD = {
    "sheet": 1.2, "ground": 0.125,
    "rows": [0, 0.15, 0.4, 0.65, 0.9],
    "wide": [0.02, 0.13, 0.25, 0.28, 0.24],
    "front": [-0.02, -0.06, -0.1, -0.11, -0.08],
    "back": [0.03, 0.04, 0.05, 0.05, 0.04],
    "thick": 0.03,
}


def helmet_front(plan=HELMET):
    page = Sheet(plan["sheet"], plan["ground"], "FRONT")
    rows, wide, crest = plan["rows"], plan["wide"], plan["crest_wide"]
    top = max(z for _y, z in plan["crest"])
    dome = both_sides(list(zip(wide, rows)))
    outline = both_sides([*zip(wide, rows), (crest, rows[-1]), (crest, top)])
    page.fill(dome, STEEL)
    page.fill(both_sides([(crest, plan["crest"][0][1]), (crest, top)]), FIRE)
    corner = [across / plan["round"] for across in wide]
    for z, across in zip(rows[1:-1], wide[1:-1]):
        page.line([(-across, z), (across, z)], 2, FINE)
    for side in (-1, 1):
        page.line([(side * x, z) for x, z in zip(corner, rows)], 2, FINE)
        page.line([(side * crest, 0), (side * crest, top)], 2, FINE)
        gap = plan["slit"]
        slit = [(crest + gap, rows[2] + gap), (corner[2] - gap, rows[2] + gap), (corner[3] - gap, rows[3] - gap), (crest + gap, rows[3] - gap)]
        page.fill([(side * x, z) for x, z in slit], DARK)
        page.line([(side * x, z) for x, z in slit], 3, LINE, closed=True)
    page.line(both_sides(HEAD_FRONT), 2, HEAD, closed=True, dash=8)
    page.line(outline, 6, LINE, closed=True)
    return page, outline


def helmet_side(plan=HELMET):
    page = Sheet(plan["sheet"], plan["ground"], "SIDE")
    rows, front, back = plan["rows"], plan["front"], plan["back"]
    dome = [*zip(front, rows), *reversed(list(zip(back, rows)))]
    crest = plan["crest"]
    # The outline goes up at the front, over the crest and down at the back.
    outline = [*list(zip(front, rows))[:4], *crest, *reversed(list(zip(back, rows))[:4])]
    page.fill(dome, STEEL)
    page.fill([(front[3], rows[3]), *crest, (back[3], rows[3]), (back[4], rows[4]), (back[5], rows[5]), (front[5], rows[5]), (front[4], rows[4])], FIRE)
    for z, one, two in list(zip(rows, front, back))[1:-1]:
        page.line([(one, z), (two, z)], 2, FINE)
    page.line([(one + (two - one) * (1 - 1 / plan["round"]) / 2, z) for z, one, two in zip(rows, front, back)], 2, FINE)
    page.line([(two - (two - one) * (1 - 1 / plan["round"]) / 2, z) for z, one, two in zip(rows, front, back)], 2, FINE)
    page.line(dome[3:9], 3, LINE)
    page.line(HEAD_SIDE, 2, HEAD, closed=True, dash=8)
    page.line(outline, 6, LINE, closed=True)
    return page, outline


def shield_front(plan=SHIELD):
    page = Sheet(plan["sheet"], plan["ground"], "FRONT")
    rows, wide = plan["rows"], plan["wide"]
    outline = both_sides(list(zip(wide, rows)))
    page.fill(outline, WOOD)
    for z, across in zip(rows[1:-1], wide[1:-1]):
        page.line([(-across, z), (across, z)], 2, FINE)
    page.line(outline, 6, LINE, closed=True)
    return page, outline


def shield_side(plan=SHIELD):
    page = Sheet(plan["sheet"], plan["ground"], "SIDE")
    rows, front, back = plan["rows"], plan["front"], plan["back"]
    outline = [*zip(front, rows), *reversed(list(zip(back, rows)))]
    page.fill(outline, WOOD)
    page.line([(y - plan["thick"], z) for y, z in zip(back, rows)], 3, LINE)
    for z, one, two in list(zip(rows, front, back))[1:-1]:
        page.line([(one, z), (two, z)], 2, FINE)
    page.line(outline, 6, LINE, closed=True)
    return page, outline


SHEETS = {"helmet-front": helmet_front, "helmet-side": helmet_side, "shield-front": shield_front, "shield-side": shield_side}


def pixels(name: str, bold: float = 1.0) -> np.ndarray:
    """One of the SHEETS as the file that the learner gets, or with thicker lines."""
    Sheet.bold = bold
    try:
        return SHEETS[name]()[0].done()
    finally:
        Sheet.bold = 1.0


def outline(name: str) -> list:
    """The corners of the outline on a sheet, as shares of it, for the rule outline_fits."""
    page, corners = SHEETS[name]()
    return page.share(corners)
