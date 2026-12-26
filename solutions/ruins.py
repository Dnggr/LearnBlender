"""The modular kit of level 9: the pieces that the arena of ruins is built from.

Every piece is a closed mesh with one material, in meters, with a scale of 1. Its origin is in a bottom corner at the
front, so a piece that stands on whole meters meets its neighbor. All detail goes inwards. A piece therefore fills
exactly the box that its size says, and nothing sticks out into the piece beside it.

    wall = ruins.wall()                               a new object at the origin, that runs along X
    ruins.copy(wall, (2, 0, 0))                       a linked copy, as Alt + D makes it
    ruins.copy(wall, (0, -2, 0), turn=90)             the same, turned round Z

`room` is the corner that the steps of 9-01 build, and `run` is what its exercise asks for. `gate_wall` is the wall with an
arch of 9-02, and `tower_wall` the one with two arrow slits and a round window that its exercise asks for.
"""

import math

import bmesh
import bpy

import studio

GRID = 2.0
STONE = "#8C8A84"
# The size of each piece in meters, along X, Y and Z.
WALL = (2.0, 0.5, 2.0)
FLOOR = (2.0, 2.0, 0.2)
POST = (0.5, 0.5, 2.0)
LOW_WALL = (3.0, 1.0, 1.0)
PILLAR = (1.0, 1.0, 3.0)
GATE_WALL = (4.0, 0.5, 4.0)
TOWER_WALL = (4.0, 1.0, 6.0)
# The gate: its left and its right side along X, its top, and the bevel that makes the arch of it.
GATE, ARCH, ARCH_SEGMENTS = (1.0, 3.0, 3.0), 0.9, 6
# The openings of the tower wall: the middle along X and Z, and the size.
SLITS, WINDOW = ((1.0, 2.0, 0.2, 1.6), (3.0, 2.0, 0.2, 1.6)), (2.0, 4.4, 1.2)
# The front of a wall: a sunken panel with a raised plate in it. Each is how far the edge goes in, and how deep.
PANEL, PLATE = (0.2, 0.1), (0.15, -0.05)
BEVEL = 0.05
# Low walls and pillars are a stack of rectangles: how far each is set back at the ends and at the sides, and its height.
LOW_WALL_STACK = ((0, 0, 0), (0, 0, 0.2), (0, 0.15, 0.3), (0, 0.15, 0.7), (0, 0, 0.8), (0, 0, 1))
PILLAR_STACK = ((0, 0, 0), (0, 0, 0.4), (0.12, 0.12, 0.52), (0.12, 0.12, 2.48), (0, 0, 2.6), (0, 0, 3))


def material(name: str = "Stone", color: str = STONE, roughness: float = 0.9):
    """One material for all pieces, so that a game draws the kit in one go."""
    return bpy.data.materials.get(name) or studio._material(name, color, roughness)


def new(name: str, bm, color: str = STONE, look: str = "Stone", turned: bool = True):
    """An object from a mesh that is being built, in the open scene. Without `turned` the faces already look outwards."""
    if turned:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material(look, color))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def copy(obj, at=(0, 0, 0), turn: float = 0, name: str | None = None):
    """A linked copy at another place, turned round Z by some degrees."""
    other = bpy.data.objects.new(name or obj.name, obj.data)
    other.location, other.rotation_euler.z = at, math.radians(turn)
    bpy.context.scene.collection.objects.link(other)
    return other


def paneled(low, high, panels=()):
    """A box with nested panels in its front, the side against Y. The faces inside the last panel have the slot 1, all others 0."""
    bm = bmesh.new()

    def ring(margin, depth):
        (x, y, z), (right, _back, top) = low, high
        return [bm.verts.new((a, y + depth, b)) for a, b in ((x + margin, z + margin), (right - margin, z + margin), (right - margin, top - margin), (x + margin, top - margin))]

    def joined(one, other):
        for i in range(4):
            bm.faces.new((one[i], one[(i + 1) % 4], other[(i + 1) % 4], other[i]))

    front, back = ring(0, 0), ring(0, high[1] - low[1])
    bm.faces.new(back[::-1])
    joined(back, front)
    margin = depth = 0
    for inwards, deep in panels:
        for margin, depth in ((margin + inwards, depth), (margin + inwards, depth + deep)):
            inner = ring(margin, depth)
            joined(front, inner)
            front = inner
    bm.faces.new(front).material_index = 1
    return bm


def slab(low, high, bevel: float = 0.0):
    """A box with a bevel round its top. The slots: 0 for the sides and below, 1 for the bevel, 2 for the top."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, y in ((low[0] + by, low[1] + by), (high[0] - by, low[1] + by), (high[0] - by, high[1] - by), (low[0] + by, high[1] - by))] for by, z in ((0, low[2]), (0, high[2] - bevel), (bevel, high[2]))]
    bm.faces.new(rings[0][::-1])
    for slot, (one, other) in enumerate(zip(rings, rings[1:])):
        for i in range(4):
            bm.faces.new((one[i], one[(i + 1) % 4], other[(i + 1) % 4], other[i])).material_index = slot
    bm.faces.new(rings[2]).material_index = 2
    return bm


def stacked(size, stack):
    """Rectangles on top of each other, joined to one closed piece."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, y in ((a, b), (size[0] - a, b), (size[0] - a, size[1] - b), (a, size[1] - b))] for a, b, z in stack]
    bm.faces.new(rings[0][::-1])
    for one, other in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((one[i], one[(i + 1) % 4], other[(i + 1) % 4], other[i]))
    bm.faces.new(rings[-1])
    return bm


def arched(left: float, right: float, low: float, top: float, radius: float = ARCH) -> list[tuple]:
    """The outline of a gate along X and Z, from the foot of its left side over the arch to the foot of its right side."""
    turns = [math.radians(90 * number / ARCH_SEGMENTS) for number in range(ARCH_SEGMENTS + 1)]
    up = top - radius
    over = [(left + radius - radius * math.cos(turn), up + radius * math.sin(turn)) for turn in turns]
    return [(left, low), *over, *((left + right - x, z) for x, z in reversed(over)), (right, low)]


def prism(outline: list, front: float, back: float, slots: dict | None = None, panels=()):
    """An outline along X and Z that goes from `front` to `back` along Y. It runs against the clock, as seen from the front.

    `slots` maps the number of a side of the outline to its slot. `panels` are nested in the front, as in `paneled`. The
    front has the slot 1, and what a panel adds round it the slot 2.
    """
    bm = bmesh.new()
    count = len(outline)
    sides = [(number, (number + 1) % count) for number in range(count)]

    def ring(points, y):
        return [bm.verts.new((x, y, z)) for x, z in points]

    def inwards(points, by):
        """Every side moves in by the same distance, as Inset does it."""
        normals = []
        for a, b in sides:
            along = (points[b][0] - points[a][0], points[b][1] - points[a][1])
            length = math.hypot(*along) or 1
            normals.append((-along[1] / length, along[0] / length))
        moved = []
        for number, (x, z) in enumerate(points):
            one, other = normals[number - 1], normals[number]
            by_both = by / (1 + one[0] * other[0] + one[1] * other[1])
            moved.append((x + (one[0] + other[0]) * by_both, z + (one[1] + other[1]) * by_both))
        return moved

    near, far = ring(outline, front), ring(outline, back)
    bm.faces.new(far[::-1])
    for a, b in sides:
        bm.faces.new((near[a], far[a], far[b], near[b])).material_index = (slots or {}).get(a, 0)
    y = front
    for margin, depth in panels:
        outline = inwards(outline, margin) if margin else outline
        for y in (y, y + depth):
            inner = ring(outline, y)
            for a, b in sides:
                bm.faces.new((near[a], near[b], inner[b], inner[a])).material_index = 2
            near = inner
    bm.faces.new(near).material_index = 1
    return bm


def gate(low=(0, 0, 0), high=GATE_WALL, opening=GATE, panel=PANEL):
    """A wall with a gate that starts at the ground. The faces in the arch have the slot 3.

    `opening` can also be "slot", a gate of no height, or None: then the gate is folded into a corner. `panel` may be (0, 0).
    """
    (x, y, z), (right, back, top) = low, high
    if opening is None:
        gate = [(x, z)] * (2 * ARCH_SEGMENTS + 4)
    else:
        gate = arched(*GATE[:2], z, GATE[2])
        gate = [(across, z) for across, _up in gate] if opening == "slot" else gate
    outline = [(x, z), *gate, (right, z), (right, top), (x, top)]
    return prism(outline, y, back, dict.fromkeys(range(1, len(gate)), 3), (panel,))


def _plain(bm):
    for face in bm.faces:
        face.material_index = 0
    return bm


def wall(name: str = "Wall"):
    """2 m long and high, 0.5 m thick, behind the line that it stands on. Its panel looks to the front."""
    return new(name, _plain(paneled((0, 0, 0), WALL, (PANEL, PLATE))))


def floor(name: str = "Floor"):
    """A slab of 2 by 2 m, in front of the line that a wall stands on."""
    return new(name, _plain(slab((0, -FLOOR[1], 0), (FLOOR[0], 0, FLOOR[2]), BEVEL)))


def post(name: str = "Post"):
    """Fills the hole where two walls meet at a corner."""
    return new(name, _plain(paneled((0, 0, 0), POST)))


def low_wall(name: str = "LowWall"):
    return new(name, stacked(LOW_WALL, LOW_WALL_STACK))


def pillar(name: str = "Pillar"):
    return new(name, stacked(PILLAR, PILLAR_STACK))


def gate_wall(name: str = "GateWall"):
    """4 m long and high, with a gate of 2 x 3 m. Its panel runs round the arch too. The front is one flat face with 20 corners."""
    return new(name, _plain(gate()), turned=False)


def gate_cutter(name: str = "Cutter", middle: float = 0.0, radius: float = ARCH):
    """What cuts the gate: 2 m wide and deep. It stands out of the wall at the front, at the back and below. The arch has the slot 4."""
    half = (GATE[1] - GATE[0]) / 2
    outline = arched(middle - half, middle + half, -0.5, GATE[2], radius)[::-1]
    bm = prism(outline, -1, 1, {number: 4 for number in range(1, len(outline) - 2) if number != ARCH_SEGMENTS + 1})
    return new(name, bm, turned=False)


def tower_cutters() -> list:
    """Two boxes for the slits and a cylinder for the window, all 2 m deep."""
    made = []
    for number, (x, z, width, height) in enumerate(SLITS):
        half, tall = width / 2, height / 2
        made.append(new(f"Slit{number + 1}", _plain(prism([(x - half, z - tall), (x + half, z - tall), (x + half, z + tall), (x - half, z + tall)], -0.5, 1.5)), turned=False))
    x, z, width = WINDOW
    turns = [math.tau * number / 24 for number in range(24)]
    made.append(new("Window", _plain(prism([(x + math.cos(turn) * width / 2, z + math.sin(turn) * width / 2) for turn in turns], -0.5, 1.5)), turned=False))
    return made


def cut(wall, cutters, apply: bool = True):
    """A Boolean modifier for each cutter, with the settings of a new one. `apply` also deletes the cutters."""
    for cutter in cutters:
        modifier = wall.modifiers.new("Boolean", "BOOLEAN")
        modifier.operation, modifier.object = "DIFFERENCE", cutter
        cutter.display_type, cutter.hide_render = "WIRE", True
    bpy.context.view_layer.update()
    if apply:
        mesh = bpy.data.meshes.new_from_object(wall.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        wall.modifiers.clear()
        wall.data = mesh
        for cutter in cutters:
            bpy.data.objects.remove(cutter)
    return wall


def tower_wall(name: str = "TowerWall", apply: bool = True, panel: bool = False):
    """4 m long, 1 m thick and 6 m high, with two arrow slits and a round window. With `panel` its front is sunken as that of a wall."""
    return cut(new(name, _plain(paneled((0, 0, 0), TOWER_WALL, (PANEL,) if panel else ()))), tower_cutters(), apply)


def room():
    """The corner of the steps of 9-01: a floor of 4 slabs, 2 walls behind it, 2 on its left side and a post between."""
    one, slab_ = wall(), floor()
    for at in ((2, 0, 0), (0, -2, 0), (2, -2, 0)):
        copy(slab_, at)
    copy(one, (2, 0, 0))
    for at in ((0, -2, 0), (0, -4, 0)):
        copy(one, at, turn=90)
    post().location = (-0.5, 0, 0)
    bpy.context.view_layer.update()


def run(walls: int = 2):
    """Pillars with low walls between them, in a line along X."""
    first, low = pillar(), low_wall()
    step = PILLAR[0] + LOW_WALL[0]
    low.location.x = PILLAR[0]
    for number in range(1, walls + 1):
        copy(first, (number * step, 0, 0))
        if number < walls:
            copy(low, (number * step + PILLAR[0], 0, 0))
    bpy.context.view_layer.update()
