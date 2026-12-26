"""The door and the stone of lesson 3-07: each as a detailed model and as a plain box, one inside the other.

A front looks along -Y. The details stand on the front of a slab, and the plain box is `INSIDE` smaller on every side.
"""

import math

import bmesh
import bpy

# How far the plain box lies under the slab of the detailed model. Without this gap, both surfaces would flicker.
INSIDE = 0.003
DOOR = (0.9, 0.1, 1.9)
STONE = (0.8, 0.2, 0.8)


class Relief:
    """Faces on the front of a slab. A place on the front is (x, z), and `out` is how far it stands out."""

    def __init__(self, size):
        self.front = -size[1] / 2
        self.corners, self.faces = [], []
        self.box(size)

    def face(self, *places):
        start = len(self.corners)
        self.corners += [(x, self.front - out, z) for x, z, out in places]
        self.faces.append(list(range(start, start + len(places))))

    def box(self, size):
        self.corners += box_corners(size)
        self.faces += [list(face) for face in BOX_FACES]

    def rings(self, *rings):
        """Four faces between each two rings of four corners. A ring is (left, right, low, high, out)."""
        for (l1, r1, b1, t1, o1), (l2, r2, b2, t2, o2) in zip(rings, rings[1:]):
            one, two = [(l1, b1, o1), (r1, b1, o1), (r1, t1, o1), (l1, t1, o1)], [(l2, b2, o2), (r2, b2, o2), (r2, t2, o2), (l2, t2, o2)]
            for side in range(4):
                after = (side + 1) % 4
                self.face(one[side], one[after], two[after], two[side])

    def bar(self, left, right, low, high, out, slope):
        top = (left + slope, right - slope, low + slope, high - slope, out)
        self.rings((left, right, low, high, 0), top)
        l, r, b, t, o = top
        self.face((l, b, o), (r, b, o), (r, t, o), (l, t, o))

    def frame(self, left, right, low, high, wide, out, slope):
        def inset(by, o):
            return left + by, right - by, low + by, high - by, o

        self.rings(inset(0, 0), inset(slope, out), inset(wide - slope, out), inset(wide, 0))

    def round(self, x, z, profile, sides):
        """Rings of `sides` corners round (x, z). `profile` is (radius, out) from the outside in, and ends at radius 0."""
        def at(side, radius, out):
            turn = math.tau * side / sides
            return x + radius * math.cos(turn), z + radius * math.sin(turn), out

        for (r1, o1), (r2, o2) in zip(profile, profile[1:]):
            for side in range(sides):
                places = [at(side, r1, o1), at(side + 1, r1, o1), at(side + 1, r2, o2), at(side, r2, o2)]
                self.face(*(places if r2 > 0 else places[:3]))

    def dome(self, x, z, radius, out=0.0, high=0.8, sides=12, rows=4):
        steps = [math.pi / 2 * row / rows for row in range(rows + 1)]
        self.round(x, z, [(radius * max(0.0, math.cos(turn)) if row < rows else 0.0, out + radius * high * math.sin(turn)) for row, turn in enumerate(steps)], sides)

    def star(self, x, z, long, short, out, points=4):
        """A star with an edge from each tip and each notch up to its middle."""
        ring = [(x + r * math.sin(turn), z + r * math.cos(turn), 0) for i in range(2 * points) for r, turn in ((short if i % 2 else long, math.pi * i / points),)]
        for one, two in zip(ring, (*ring[1:], ring[0])):
            self.face(two, one, (x, z, out))

    def object(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.corners, [], self.faces)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bm.to_mesh(mesh)
        bm.free()
        return linked(name, mesh)


BOX_FACES = ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0))


def box_corners(size, smaller=0.0):
    """The eight corners of a box that stands on the floor: four below and four above, from the front left one."""
    x, y = size[0] / 2 - smaller, size[1] / 2 - smaller
    return [(a * x, b * y, z) for z in (smaller, size[2] - smaller) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def linked(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def plain_box(name, size, gap=0.02):
    """The plain box with its UV map: the front, the back and the two sides in a row, the top and the underside above them."""
    wide, deep, high = size
    scale = min((1 - 5 * gap) / (2 * wide + 2 * deep), (1 - 3 * gap) / (high + deep))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(box_corners(size, INSIDE), [], [list(face) for face in BOX_FACES])
    layer = mesh.uv_layers.new(name="UVMap").data
    left, top = gap, 2 * gap + high * scale
    # In the order of BOX_FACES: front, right side, back, left side, top, underside.
    for number, long in ((0, wide), (2, wide), (1, deep), (3, deep)):
        lay(layer, number, left, gap, long * scale, high * scale)
        left += long * scale + gap
    lay(layer, 4, gap, top, wide * scale, deep * scale)
    lay(layer, 5, 2 * gap + wide * scale, top, wide * scale, deep * scale)
    return linked(name, mesh)


def lay(layer, face, left, low, wide, high):
    for corner, (a, b) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        layer[4 * face + corner].uv = (left + a * wide, low + b * high)


def door():
    """Door high and Door low: an iron door with a frame, a band across, six long plates, rivets and a round lock."""
    wide, _deep, high = DOOR
    relief = Relief(DOOR)
    half, frame, band = wide / 2, 0.13, (0.86, 1.06)
    relief.frame(-half, half, 0, high, frame, 0.022, 0.012)
    relief.bar(-half + frame - 0.012, half - frame + 0.012, *band, 0.022, 0.012)
    room = wide - 2 * frame
    for low, top in ((frame, band[0]), (band[1], high - frame)):
        for number in range(3):
            left = -half + frame + room * number / 3
            relief.bar(left + 0.015, left + room / 3 - 0.015, low + 0.02, top - 0.02, 0.014, 0.014)
    middle = frame / 2
    heights = [middle + (high - 2 * middle) * step / 6 for step in range(7)]
    places = [(side * (half - middle), z) for side in (-1, 1) for z in heights]
    places += [(x, z) for z in (middle, high - middle) for x in (-0.13, 0.13)]
    for x, z in places:
        relief.dome(x, z, 0.026, 0.022, 0.7)
    x, z = 0.17, sum(band) / 2
    relief.round(x, z, ((0.095, 0.022), (0.085, 0.034), (0.06, 0.034), (0.055, 0.026), (0.0, 0.026)), 32)
    relief.dome(x, z, 0.045, 0.026, 0.4, sides=24, rows=6)
    return relief.object("Door high"), plain_box("Door low", DOOR)


def stone():
    """Stone high and Stone low: a stone block with a frame, a star and a knob in each corner."""
    wide, _deep, high = STONE
    relief = Relief(STONE)
    half, middle = wide / 2, high / 2
    relief.frame(-half, half, 0, high, 0.09, 0.02, 0.016)
    relief.star(0, middle, 0.29, 0.09, 0.03)
    for x, z in ((a * 0.2, middle + b * 0.2) for a in (-1, 1) for b in (-1, 1)):
        relief.dome(x, z, 0.05, 0.0, 0.6, sides=20, rows=5)
    return relief.object("Stone high"), plain_box("Stone low", STONE)
