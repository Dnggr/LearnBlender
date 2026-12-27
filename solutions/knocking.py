"""The wall of lesson 12-01 and the tower of its exercise: loose stones, a hollow ramp and an iron ball.

Everything that moves is moved by Blender's own rigid bodies. `play` goes through the frames one by one, as Space does.
"""

import math

import bmesh
import bpy

import animating
import facts

STONE, DARK, SAND, WOOD, IRON = "#8C8A84", "#5F5E5B", "#B49A6C", "#7A5230", "#3C3F45"
COLORS = {"stone": {"color": STONE}, "dark": {"color": DARK}, "floor": {"color": SAND}, "ramp": {"color": WOOD}, "crate": {"color": "#B07A3E"}, "ball": {"color": IRON, "roughness": 0.45}}
# A stone of the wall: long, deep and high. The rows start in turn with a whole and with a half stone.
LONG, DEEP, HIGH, ROWS = 0.6, 0.3, 0.3, 4
# The ramp is a quarter of a circle. The ball lies near its upper end.
RADIUS, FOOT, SIDES = 2.0, -1.0, 8
BALL, UP = 0.3, 62
END = 80


def block(name: str, size, at, paint: dict):
    """A box with its origin in its middle, and a scale of 1."""
    bm = bmesh.new()
    animating.box(bm, [-one / 2 for one in size], [one / 2 for one in size])
    obj = animating.made(name, bm, paint)
    obj.location = at
    return obj


def wall() -> list:
    stones = []
    for row in range(ROWS):
        halves = row % 2
        line = [(-0.75, 0.5), (-0.3, 1), (0.3, 1), (0.75, 0.5)] if halves else [(-0.6, 1), (0, 1), (0.6, 1)]
        for x, part in line:
            stones.append(block("Stone", (LONG * part, DEEP, HIGH), (x, 0, HIGH * (row + 0.5)), COLORS["dark" if len(stones) % 3 == 1 else "stone"]))
    return stones


def floor():
    return block("Floor", (6, 10, 0.4), (0, 1.5, -0.2), COLORS["floor"])


def ramp():
    """A block of wood with a hollow top, that the ball rolls down toward +Y."""
    turns = [math.radians(90) * number / SIDES for number in range(SIDES + 1)]
    line = [(FOOT - RADIUS * math.sin(turn), RADIUS - RADIUS * math.cos(turn)) for turn in turns]
    outline = [*line, (FOOT - RADIUS - 0.2, RADIUS), (FOOT - RADIUS - 0.2, 0)]
    bm = bmesh.new()
    left, right = ([bm.verts.new((x, y, z)) for y, z in outline] for x in (-0.5, 0.5))
    bm.faces.new(left)
    bm.faces.new(right)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((left[i], left[j], right[j], right[i]))
    return animating.made("Ramp", bm, COLORS["ramp"])


def ball():
    """A little above the ramp, so that the two don't overlap."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=BALL)
    obj = animating.made("Ball", bm, COLORS["ball"])
    turn, off = math.radians(UP), RADIUS - BALL - 0.02
    obj.location = (0, FOOT - off * math.sin(turn), RADIUS - off * math.cos(turn))
    return obj


def starter() -> list:
    return [floor(), ramp(), *wall(), ball()]


# --- What the learner does with it ------------------------------------------------------------------------------------


def add_bodies(objects, kind: str = "ACTIVE"):
    """Object > Rigid Body > Add Active or Add Passive with these selected."""
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in objects)
    bpy.context.view_layer.objects.active = objects[-1]
    with facts.in_viewport():
        bpy.ops.rigidbody.objects_add(type=kind)


def play(last: int):
    """Space from the first frame on. Blender works out a frame only after the one before it."""
    scene = bpy.context.scene
    for frame in range(scene.frame_start, last + 1):
        scene.frame_set(frame)


def bake(objects, end: int, start: int = 1):
    """Object > Rigid Body > Bake to Keyframes with these selected."""
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in objects)
    bpy.context.view_layer.objects.active = objects[-1]
    with facts.in_viewport():
        bpy.ops.rigidbody.bake_to_keyframes(frame_start=start, frame_end=end, step=1)
    bpy.context.scene.frame_set(start)


# --- The exercise: a tower of crates before the same ramp -----------------------------------------------------


def new_file():
    """Blender's own new file without its cube. It has a window, which the operators need."""
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])


def tower(wide=2, high=4, size=0.5, at=(0, 0), step=None, mass=10.0, end=100, baked=True, gap=0.0, ball_shape="SPHERE", ramp_shape="MESH", shape="CONVEX_HULL", passive=("Floor", "Ramp"), names="Crate"):
    """The answer to the exercise, or a wrong one: the starter again, with a tower of crates in place of the wall."""
    new_file()
    things = {obj.name: obj for obj in starter() if not obj.name.startswith("Stone")}
    for obj in [obj for obj in bpy.data.objects if obj.name.startswith("Stone")]:
        bpy.data.objects.remove(obj)
    crates = []
    for z in range(high):
        for x in range(wide):
            place = (at[0] + (x - (wide - 1) / 2) * (step or size), at[1], (z + 0.5) * (size + gap))
            crates.append(block(names, [size] * 3, place, COLORS["crate"]))
    iron = things["Ball"]
    add_bodies([*things.values(), *crates])
    for name in passive:
        things[name].rigid_body.type = "PASSIVE"
    things["Ramp"].rigid_body.collision_shape = ramp_shape
    iron.rigid_body.collision_shape = ball_shape
    iron.rigid_body.mass = mass
    for crate in crates:
        crate.rigid_body.collision_shape = shape
    bpy.context.scene.frame_end = end
    if baked:
        bake([*crates, iron], end)
    return things, crates, iron
