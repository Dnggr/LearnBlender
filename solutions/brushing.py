"""Strokes of a brush on a model, from a script. A script without a window can't start Blender's own strokes.

`Brush` colors the points of the picture that a stroke in Texture Paint reaches: those that the view shows, on the
faces that the paint mask leaves free, as strong as the falloff of the brush says. Checked against strokes of a mouse.
"""

import base64
import copy

import numpy as np

from painting import Canvas

# The axes of the screen, right and up, and the way to the eye.
VIEWS = {
    "front": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "back": ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "right": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
    "left": ((0, -1, 0), (0, 0, 1), (-1, 0, 0)),
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    # From the front, without Occlude, Backface Culling and Normal Falloff: right through the model.
    "through": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
}
# Strength of Paint Soft in the lesson. Paint Hard has 1.
STRENGTH = 0.7
# Normal Falloff of a brush: full up to 80 degrees from the eye, nothing at 90.
STEEP, EDGE = np.cos(np.radians(80)), 0.0
# Meters between two points of the picture that says what the view shows.
FINE = 0.002


class Brush(Canvas):
    """A canvas that takes strokes. `color` is the color of the new picture, `falloff` the tick Normal Falloff."""

    def __init__(self, obj, size: int, color: str, falloff=True):
        super().__init__(obj, size, color)
        self.normal_falloff = falloff
        self.on = np.flatnonzero(self.face.ravel() >= 0)
        self.at = self.place.reshape(-1, 3)[self.on]
        self.of = self.face.ravel()[self.on]
        self.normals = np.array([polygon.normal[:] for polygon in obj.data.polygons])
        self.values = np.zeros((len(self.on), 3), dtype=np.float32)
        self.fill(color, range(len(self.normals)))
        self.views = {}

    def fill(self, color: str, faces):
        """A click with Fill on the faces of the mask."""
        self.values[np.isin(self.of, list(faces))] = _rgb(color)

    def stroke(self, view: str, points: list, radius: float, color: str, faces=None, soft=True, mirror=True):
        """One stroke through these places on the screen, in meters from the middle, with the button held down.

        `mirror` is X in the menu Symmetry. `soft` is Paint Soft, otherwise it is Paint Hard. Each keeps the Strength that the lesson sets for it.
        """
        free = np.ones(len(self.normals), dtype=bool) if faces is None else np.isin(np.arange(len(self.normals)), list(faces))
        # Both sides are one stroke, so where they meet the color does not get stronger than Strength.
        layers = np.zeros(len(self.on), dtype=np.float32)
        for sign in (1, -1) if mirror else (1,):
            # A stroke in the view from the left is the mirrored one of the view from the right.
            other = {"right": "left", "left": "right"}.get(view, view) if sign < 0 else view
            if other not in self.views:
                self.views[other] = self._seen(other)
            flat, seen = self.views[other]
            line = np.array(points, dtype=float)
            if sign < 0:
                line = line * (-1, 1)
            low, high = line.min(axis=0) - radius, line.max(axis=0) + radius
            near = np.flatnonzero(((flat > low) & (flat < high)).all(axis=1) & (seen > 0) & free[self.of])
            if len(line) == 1:
                layers[near] += -np.log1p(-_falloff(np.hypot(*(flat[near] - line[0]).T) / radius, soft)) * seen[near]
            for start, end in zip(line, line[1:]):
                long = np.hypot(*(end - start))
                way = (end - start) / max(long, 1e-9)
                off = (flat[near] - start) / radius
                layers[near] += _layers(off @ way, np.abs(off @ (-way[1], way[0])), long / radius, soft) * seen[near]
        reached = np.flatnonzero(layers)
        amount = ((1 - np.exp(-layers[reached])) * (STRENGTH if soft else 1))[:, None].astype(np.float32)
        self.values[reached] += (_rgb(color) - self.values[reached]) * amount

    def copy(self):
        """The same picture, to go on in another way."""
        other = copy.copy(self)
        other.values, other.pixels = self.values.copy(), self.pixels.copy()
        return other

    def finish(self):
        """Put the strokes into `pixels`, and return them."""
        flat = self.pixels.reshape(-1, 3)
        flat[self.on] = np.rint(np.clip(self.values, 0, 1) * 255).astype(np.uint8)
        return self.pixels

    def _seen(self, view: str) -> tuple:
        """Where each point lies on the screen, and how much of a brush reaches it from there."""
        right, up, eye = (np.array(axis, dtype=float) for axis in VIEWS[view])
        flat, depth = np.stack([self.at @ right, self.at @ up], axis=1), self.at @ eye
        if view == "through":
            return flat, np.ones(len(flat))
        mesh = self.obj.data
        corners = np.array([vertex.co[:] for vertex in mesh.vertices])
        screen, near = np.stack([corners @ right, corners @ up], axis=1), corners @ eye
        low = screen.min(axis=0) - FINE
        wide, high = (np.ceil((screen.max(axis=0) - low) / FINE).astype(int) + 2).tolist()
        front = np.full((high, wide), -np.inf)
        for triangle in mesh.loop_triangles:
            corner = list(triangle.vertices)
            (ax, ay), (bx, by), (cx, cy) = (screen[corner] - low) / FINE
            whole = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(whole) < 1e-6:
                continue
            left, right_end = int(min(ax, bx, cx)), int(max(ax, bx, cx)) + 2
            bottom, top = int(min(ay, by, cy)), int(max(ay, by, cy)) + 2
            y, x = np.mgrid[bottom:top, left:right_end]
            b = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / whole
            c = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / whole
            inside = (b >= 0) & (c >= 0) & (b + c <= 1)
            there = near[corner] @ np.stack([1 - b - c, b, c]).reshape(3, -1)
            part = front[bottom:top, left:right_end]
            part[inside] = np.maximum(part[inside], there.reshape(inside.shape)[inside])
        column, row = np.rint((flat - low) / FINE).astype(int).T
        column, row = np.clip(column, 0, wide - 1), np.clip(row, 0, high - 1)
        facing = (self.normals @ eye)[self.of]
        # A steep face changes its depth within one point of the screen.
        slack = 0.004 + FINE * np.sqrt(np.clip(1 - facing**2, 0, 1)) / np.maximum(facing, 0.05)
        shown = depth >= front[row, column] - slack
        reached = np.clip((facing - EDGE) / (STEEP - EDGE), 0, 1) if self.normal_falloff else facing > 0
        return flat, np.where(shown, reached, 0)


def _falloff(far, soft: bool):
    """How strong one dab is, from the middle (0) to the edge (1)."""
    inside = np.clip(1 - far, 0, 1)
    return np.minimum(inside * inside * (3 - 2 * inside) if soft else inside * 8, 0.999)


# A brush puts a dab every tenth of its width, and dabs lie on each other, up to Strength.
STEP = 0.2
_FINE = 100
_SUMS = {}


def _layers(along, beside, long: float, soft: bool):
    """The sum of the dabs of a straight line at places beside it. All numbers are in radii of the brush."""
    if soft not in _SUMS:
        way, off = np.mgrid[-_FINE : _FINE + 1, 0 : _FINE + 1] / _FINE
        _SUMS[soft] = np.cumsum(-np.log1p(-_falloff(np.hypot(way, off), soft)), axis=0) / _FINE / STEP
    sums = _SUMS[soft]
    column = np.minimum(np.rint(beside * _FINE), _FINE).astype(int)

    def up_to(place):
        return sums[np.clip(np.rint(place * _FINE) + _FINE, 0, 2 * _FINE).astype(int), column]

    return up_to(along) - up_to(along - long)


def _rgb(color: str):
    return np.array([int(color[start : start + 2], 16) / 255 for start in (1, 3, 5)], dtype=np.float32)


def runs_of(pixels, size: int, over=None) -> tuple:
    """A picture as the site draws it, as rows of pixels with one color. Returns it with its small pixels.

    `over` is the name and the small pixels of an earlier picture: only what differs from it is kept.
    """
    large = len(pixels)
    step = large // size
    small = pixels.reshape(size, step, size, step, 3).mean(axis=(1, 3))
    for coarse in (4, 6, 8, 10, 12, 16, 20):
        now = np.clip(np.rint(small / coarse) * coarse, 0, 255).astype(np.uint8)
        same = (now == over[1]).all(axis=2) if over else np.zeros((size, size), dtype=bool)
        colors, numbers = np.unique(now[~same], axis=0, return_inverse=True)
        if len(colors) <= 255:
            break
    flat = np.full(size * size, len(colors))
    flat[~same.ravel()] = numbers.ravel()
    starts = np.flatnonzero(np.r_[True, flat[1:] != flat[:-1]])
    runs = bytearray()
    for start, end in zip(starts, [*starts[1:], len(flat)]):
        for part in range(start, end, 256):
            runs += bytes((int(flat[start]), min(256, end - part) - 1))
    picture = {"size": size, "colors": ["#" + "".join(f"{value:02X}" for value in color) for color in colors], "runs": base64.b64encode(runs).decode()}
    return (picture | {"over": over[0]} if over else picture), now
