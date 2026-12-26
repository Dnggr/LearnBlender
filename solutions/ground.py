"""The ground of the arena: a sheet of 20 x 20 m, shaped with proportional editing (lesson 9-04).

`arena()` is the ground that lesson 9-04 asks for and that the project 9-08 stands on: hills on three sides, a flat
middle where the fighter walks, and an open front. Everything is done with the operators of the keys in the lesson.
"""

import bpy

import facts

SIZE, SQUARES = 20, 20
HEIGHT, REACH = 3, 5


def sheet(size=SIZE, squares=SQUARES, name=None):
    """Shift + A > Mesh > Grid, with these numbers in the panel Add Grid."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=squares, y_subdivisions=squares, size=size)
    obj = bpy.context.view_layer.objects.active
    if name:
        obj.name = name
    return obj


def pick(wanted) -> int:
    """Select the points for which `wanted(x, y)` is true, in Edit Mode and vertex mode. Returns how many."""
    obj = bpy.context.view_layer.objects.active
    if obj.mode != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for vert in obj.data.vertices:
        vert.select = bool(wanted(round(vert.co.x, 3), round(vert.co.y, 3)))
    count = sum(vert.select for vert in obj.data.vertices)
    bpy.ops.object.mode_set(mode="EDIT")
    return count


def pull(up: float, reach: float | None = None, falloff="SMOOTH"):
    """G, Z and a number. With `reach`, proportional editing is on and this is its Proportional Size."""
    with facts.in_viewport():
        bpy.ops.transform.translate(
            value=(0, 0, up), constraint_axis=(False, False, True),
            use_proportional_edit=reach is not None, proportional_edit_falloff=falloff, proportional_size=reach or 1,
        )  # fmt: skip


def on_rim(x: float, y: float, opening=7.5, half=SIZE / 2) -> bool:
    """The points on the edge that the hills are pulled up from: all but those of the opening at the front."""
    return max(abs(x), abs(y)) > half - 0.01 and not (y < -half + 0.01 and abs(x) < opening)


def arena(name="Arena", up=HEIGHT, reach=REACH, opening=7.5, falloff="SMOOTH", smooth=True, size=SIZE, squares=SQUARES):
    """The ground of the exercise, in Object Mode."""
    obj = sheet(size, squares, name)
    pick(lambda x, y: on_rim(x, y, opening, size / 2))
    pull(up, reach, falloff)
    bpy.ops.object.mode_set(mode="OBJECT")
    if smooth:
        bpy.ops.object.shade_smooth()
    return obj
