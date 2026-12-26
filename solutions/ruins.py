"""The modular kit of level 9: the pieces that the arena of ruins is built from.

Every piece is a closed mesh with one material, in meters, with a scale of 1. Its origin is in a bottom corner at the
front, so a piece that stands on whole meters meets its neighbor. All detail goes inwards. A piece therefore fills
exactly the box that its size says, and nothing sticks out into the piece beside it.

    wall = ruins.wall()                               a new object at the origin, that runs along X
    ruins.copy(wall, (2, 0, 0))                       a linked copy, as Alt + D makes it
    ruins.copy(wall, (0, -2, 0), turn=90)             the same, turned round Z

`room` is the corner that the steps of 9-01 build, and `run` is what its exercise asks for.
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
# The front of a wall: a sunken panel with a raised plate in it. Each is how far the edge goes in, and how deep.
PANEL, PLATE = (0.2, 0.1), (0.15, -0.05)
BEVEL = 0.05
# Low walls and pillars are a stack of rectangles: how far each is set back at the ends and at the sides, and its height.
LOW_WALL_STACK = ((0, 0, 0), (0, 0, 0.2), (0, 0.15, 0.3), (0, 0.15, 0.7), (0, 0, 0.8), (0, 0, 1))
PILLAR_STACK = ((0, 0, 0), (0, 0, 0.4), (0.12, 0.12, 0.52), (0.12, 0.12, 2.48), (0, 0, 2.6), (0, 0, 3))


def material(name: str = "Stone", color: str = STONE, roughness: float = 0.9):
    """One material for all pieces, so that a game draws the kit in one go."""
    return bpy.data.materials.get(name) or studio._material(name, color, roughness)


def new(name: str, bm, color: str = STONE, look: str = "Stone"):
    """An object from a mesh that is being built, in the open scene."""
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
