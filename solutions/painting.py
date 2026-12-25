"""Paint on the picture of a model from a script, where no mouse can draw a stroke.

A brush in Texture Paint colors the points of the picture whose place on the model lies under it.
`Canvas` knows that place for every point, from the UV map, so a script can color the same points.
"""

import bpy
import numpy as np

import common


class Canvas:
    """The picture of a model with a UV map. `pixels` has rows from the bottom up, as common.write_png takes them."""

    # How many pixels the paint goes on past the edge of a piece, as Blender's Bleed does.
    BLEED = 3

    def __init__(self, obj, size: int, color: str):
        self.obj, self.size = obj, size
        self.pixels = np.empty((size, size, 3), dtype=np.uint8)
        self.pixels[:] = _bytes(color)
        # Which face each point belongs to, and where it lies on the model.
        self.face = np.full((size, size), -1)
        self.place = np.zeros((size, size, 3))
        near = np.full((size, size), -np.inf)
        mesh = obj.data
        uvs = mesh.uv_layers.active.data
        mesh.calc_loop_triangles()
        for triangle in mesh.loop_triangles:
            flat = np.array([uvs[loop].uv[:] for loop in triangle.loops]) * size - 0.5
            solid = np.array([mesh.vertices[vertex].co[:] for vertex in triangle.vertices])
            (ax, ay), (bx, by), (cx, cy) = flat
            whole = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(whole) < 1e-9:
                continue
            low = np.maximum(np.floor(flat.min(axis=0)).astype(int) - self.BLEED, 0)
            high = np.minimum(np.ceil(flat.max(axis=0)).astype(int) + self.BLEED + 1, size)
            y, x = np.mgrid[low[1] : high[1], low[0] : high[0]]
            b = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / whole
            c = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / whole
            shares = np.stack([1 - b - c, b, c], axis=-1)
            # How far inside the triangle a point is, in pixels. Below 0 it is outside.
            sides = [np.hypot(*(flat[(i + 1) % 3] - flat[(i + 2) % 3])) for i in range(3)]
            inside = (shares * (abs(whole) / np.array(sides))).min(axis=-1)
            part = (slice(low[1], high[1]), slice(low[0], high[0]))
            here = (inside > -self.BLEED) & (inside > near[part])
            near[part][here] = inside[here]
            self.face[part][here] = triangle.polygon_index
            self.place[part][here] = (shares @ solid)[here]

    def paint(self, color: str, faces, under=None):
        """Color all of these faces, or only where `under`(x, y, z) says that the brush was, from 0 to 1."""
        amount = np.isin(self.face, list(faces)).astype(float)
        if under is not None:
            amount *= np.clip(under(*np.moveaxis(self.place, -1, 0)), 0, 1)
        mixed = self.pixels + (np.array(_bytes(color)) - self.pixels) * amount[:, :, None]
        self.pixels = np.rint(mixed).astype(np.uint8)

    def color_of(self, faces) -> str:
        """The one color that these faces have. Ends the run when there are more."""
        found = np.unique(self.pixels[np.isin(self.face, list(faces))], axis=0)
        if len(found) != 1:
            common.fail(f"faces {min(faces)} to {max(faces)} have {len(found)} colors in the picture, expected one")
        return "#" + "".join(f"{value:02X}" for value in found[0])

    def fill_image(self, image):
        """Give a picture in Blender these pixels, as strokes would."""
        values = np.ones((self.size, self.size, 4), dtype=np.float32)
        values[:, :, :3] = self.pixels / 255
        image.pixels.foreach_set(values.ravel())
        image.update()


def _bytes(color: str) -> list[int]:
    return [int(color[start : start + 2], 16) for start in (1, 3, 5)]


def line(start: tuple, end: tuple, radius: float, soft: float = 0.004):
    """A stroke seen from the front: from one x, z to another, with round ends. For `under` of Canvas.paint."""
    (x1, z1), (x2, z2) = start, end
    long = (x2 - x1) ** 2 + (z2 - z1) ** 2

    def under(x, _y, z):
        along = np.clip(((x - x1) * (x2 - x1) + (z - z1) * (z2 - z1)) / long, 0, 1) if long else 0
        far = np.hypot(x - x1 - along * (x2 - x1), z - z1 - along * (z2 - z1))
        return (radius - far) / soft + 0.5

    return under


def new_slot(obj, name: str, color: str, size: int = 1024):
    """The + in the Texture Slots list, then Base Color. Returns the picture. Leaves the object in Texture Paint."""
    import facts

    facts.click(obj)
    with facts.in_viewport():
        bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
        before = set(bpy.data.images)
        bpy.ops.paint.add_texture_paint_slot(
            type="BASE_COLOR", name=name, color=(*(value / 255 for value in _bytes(color)), 1), width=size, height=size
        )
    return next(image for image in bpy.data.images if image not in before)


def save_all_images():
    """Save All Images. Blender packs a picture without a file into the Blender file."""
    import facts

    with facts.in_viewport():
        return bpy.ops.image.save_all_modified()
