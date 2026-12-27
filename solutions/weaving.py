"""The cape and the flag of lesson 12-02: cloth that Blender's own simulation moves. It works without a window."""

import math

import bpy

import animating
import common
import facts
import rigging

BACK = 0.15
CAPE_WIDE, CAPE_LONG, CAPE_AT = 0.6, 1.0, 1.5
ACROSS, DOWN = 8, 10
PIN = "Pin"
LARGER, CAPE_WIND, END = -0.3, 800.0, 80
POLE, FLAG_WIDE, FLAG_HIGH, FLAG_AT, FLAG_WIND = 0.04, 1.2, 0.8, 2.0, 1500.0


def fighter():
    """The body of level 5 without a rig. His back is where the learner looks from."""
    body = rigging.add_body()
    for vert in body.data.vertices:
        vert.co.x, vert.co.y = -vert.co.x, -vert.co.y
    body.data.update()
    return body


def grid(name, across, down, place, size, turn=(0, 0, 0)):
    """Add > Mesh > Grid with these numbers, and Apply > All Transforms but the place."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=across, y_subdivisions=down, size=1, location=place, rotation=turn)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (*size, 1)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


def cape():
    return grid("Cape", ACROSS, DOWN, (0, -BACK - CAPE_LONG / 2, CAPE_AT), (CAPE_WIDE, CAPE_LONG))


def pin(obj, axis: int, side: int, part: float = 1e-4, name=PIN):
    """A vertex group with the points at one edge, or a part of the length from there. `side` is -1 or 1."""
    ends = [side * vert.co[axis] for vert in obj.data.vertices]
    near = max(ends) - part * (max(ends) - min(ends)) - 1e-5
    group = obj.vertex_groups.new(name=name)
    group.add([vert.index for vert, end in zip(obj.data.vertices, ends) if end >= near], 1, "REPLACE")
    return group


def held_edges(obj) -> list:
    """The edges with both ends in the vertex group."""
    held = {vert.index for vert in obj.data.vertices if vert.groups}
    return [tuple(edge.vertices) for edge in obj.data.edges if held.issuperset(edge.vertices)]


def subdivide(obj):
    """Edit Mode, A, Subdivide. The new points on the pinned edge are in its group too."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide()
    bpy.ops.object.mode_set(mode="OBJECT")


def cloth(obj, pinned=PIN, quality=5, larger=0.0):
    """The button Cloth in the Physics tab, and what the steps change."""
    made = obj.modifiers.new("Cloth", "CLOTH")
    made.settings.quality = quality
    made.settings.shrink_min = larger
    if pinned:
        made.settings.vertex_group_mass = pinned
    return made


def solid(obj):
    """The button Collision in the Physics tab."""
    return obj.modifiers.new("Collision", "COLLISION")


def wind(strength, place, turn):
    """Add > Force Field > Wind. It blows along its own Z."""
    bpy.ops.object.effector_add(type="WIND", location=place, rotation=turn)
    obj = bpy.context.object
    obj.field.strength = strength
    return obj


def cape_scene(fine=False, pinned=True, body=True, larger=0.0, strength=0.0, end=END, quality=5):
    """The fighter and his cape after some of the steps."""
    man, made = fighter(), cape()
    pin(made, 1, 1)
    if fine:
        subdivide(made)
    cloth(made, PIN if pinned else "", quality, larger)
    if body:
        solid(man)
    if strength:
        wind(strength, (0, 2, 1), (math.radians(90), 0, 0))
    bpy.context.scene.frame_end = end
    return man, made


def play(last: int, first: int = 1):
    for frame in range(first, last + 1):
        bpy.context.scene.frame_set(frame)


def still(obj, name: str):
    """Object > Convert > Mesh with a tick at Keep Original: the form of this frame as a plain mesh."""
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
    copy = bpy.data.objects.new(name, mesh)
    copy.matrix_world = obj.matrix_world
    bpy.context.scene.collection.objects.link(copy)
    return copy


# --- The exercise: a flag on a pole -----------------------------------------------------------------------------------


def pole(radius=POLE, high=2.4, sides=32):
    """Add > Mesh > Cylinder with these numbers."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=high, location=(0, 0, high / 2))
    obj = bpy.context.object
    obj.name = "Pole"
    return obj


def flag(across=12, down=8, size=(FLAG_WIDE, FLAG_HIGH), gap=0.03, way=0, pinned="edge", radius=POLE, strength=FLAG_WIND, blow=0, fine=0, collision=True, frame=60, quality=5, make_still=True, larger=0.0, sides=32):
    """The answer to the exercise, or a wrong one. `way` turns all of it around the pole, and `blow` only the wind, in degrees."""
    stick = pole(radius, sides=sides)
    if collision:
        solid(stick)
    turn = math.radians(way)
    out = radius + gap + size[0] / 2
    made = grid("Flag", across, down, (out * math.cos(turn), out * math.sin(turn), FLAG_AT), size, (math.radians(90), 0, turn))
    along = [vert.co.x * math.cos(turn) + vert.co.y * math.sin(turn) for vert in made.data.vertices]
    ends = {"edge": lambda x, z: x < min(along) + 1e-4, "far": lambda x, z: x > max(along) - 1e-4, "all": lambda x, z: True, "none": lambda x, z: False,
            "corners": lambda x, z: x < min(along) + 1e-4 and abs(abs(z) - size[1] / 2) < 1e-4, "corner": lambda x, z: x < min(along) + 1e-4 and z > size[1] / 2 - 1e-4}
    if pinned:
        group = made.vertex_groups.new(name=PIN)
        group.add([vert.index for vert, x in zip(made.data.vertices, along) if ends[pinned](x, vert.co.z)], 1, "REPLACE")
    if fine:
        made.modifiers.new("Subdivision", "SUBSURF").levels = fine
    cloth(made, PIN if pinned else "", quality, larger)
    if strength:
        aim = turn + math.radians(blow)
        wind(strength, (-math.cos(aim), -math.sin(aim), FLAG_AT), (0, math.radians(90), aim))
    bpy.context.scene.frame_end = 100
    play(frame)
    kept = still(made, "Flag Still") if make_still else None
    return stick, made, kept


# --- What the page draws ----------------------------------------------------------------------------------------------


class Show(animating.Show):
    """The shapes of the lesson. A cape is another part of the build before and after Subdivide, and the fighter has a part for each color."""

    PARTS = {"fighter": ("Fighter", 0), "cape": ("Cape", ACROSS * DOWN), "cape_fine": ("Cape", 4 * ACROSS * DOWN), "pole": ("Pole", 0), "flag": ("Flag", 0)}

    def __init__(self, colors: dict):
        """The groups of the build are read from the fighter that stands in the scene."""
        groups, paints = rigging.color_groups(bpy.data.objects["Fighter"])
        self.body = groups
        super().__init__(self.PARTS, {**colors, **paints})

    def read(self) -> dict:
        self.parts = {part: name for part, (name, count) in self.PARTS.items() if name in bpy.data.objects and count in (0, len(bpy.data.objects[name].data.polygons))}
        return super().read()

    def groups_of(self, part: str, faces: list) -> dict:
        return {name: [faces[face] for face in own] for name, own in self.body.items()} if part == "fighter" else {part: faces}
