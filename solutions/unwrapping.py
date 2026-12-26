"""How the fighter gets his UV map: the seams of lesson 10-03, each made with the operator that the learner's click starts.

Lesson 10-04 paints on the same map, so both take it from here.
"""

import bmesh
import bpy
from mathutils import Vector

import common
import facts

# A place on a line that a click with Alt takes, in meters.
HEAD, CHIN = (0.09, -0.02, 1.57), (0.04, -0.1, 1.51)
LEG, OTHER_LEG = (0.145, 0, 1.122), (-0.145, 0, 1.122)
HEM, OTHER_HEM = (0.05, -0.115, 0.92), (-0.05, -0.115, 0.92)
SLEEVE, OTHER_SLEEVE = (0.24, -0.08, 1.4), (-0.24, -0.08, 1.4)
COLLAR = (0.04, -0.095, 1.46)
GLOVE, OTHER_GLOVE = (0.767, 0, 1.04), (-0.767, 0, 1.04)
BOOT, OTHER_BOOT = (0.117, -0.21, 0.097), (-0.117, -0.21, 0.097)
BODY_LINES = {"head_line": [HEAD], "chin_ring": [CHIN], "leg_line": [LEG], "other_leg_line": [OTHER_LEG], "hem": [HEM, OTHER_HEM], "sleeves": [SLEEVE, OTHER_SLEEVE]}
LEATHER_LINES = [GLOVE, OTHER_GLOVE, BOOT, OTHER_BOOT]
MARGIN = 0.01


def open_bmesh(obj):
    mesh = bmesh.from_edit_mesh(obj.data)
    for items in (mesh.verts, mesh.edges, mesh.faces):
        items.ensure_lookup_table()
    return mesh


def edit(obj, select_mode="VERT"):
    """The workspace UV Editing with the object in Edit Mode, and nothing selected."""
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type=select_mode)
    bpy.ops.mesh.select_all(action="DESELECT")


def select_leather(obj):
    """3, Alt + A, a click on Leather in the Material tab and the button Select."""
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    obj.active_material_index = next(number for number, slot in enumerate(obj.material_slots) if slot.material.name == "Leather")
    bpy.ops.object.material_slot_select()


def hide(others=False):
    """H, or Shift + H. And 2 for the lines."""
    bpy.ops.mesh.hide(unselected=others)
    bpy.ops.mesh.select_mode(type="EDGE")


def click_line(obj, at):
    """Shift + Alt + click on the line that goes through a place."""
    mesh = open_bmesh(obj)
    edge = min((edge for edge in mesh.edges if not edge.hide), key=lambda edge: ((edge.verts[0].co + edge.verts[1].co) / 2 - Vector(at)).length)
    with facts.in_viewport():
        bpy.ops.mesh.loop_select(object_index=0, edge_index=edge.index, extend=True)


def boundary():
    """A, and Select > Select Loops > Boundary of Selected: the open ends of what shows."""
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.region_to_loop()


def unwrap(method="ANGLE_BASED"):
    """A, and U > Unwrap Angle Based."""
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method=method, margin=0.001)


def in_uv_editor(obj, *calls):
    """Rows of the menu UV, each an operator with its options. The window goes back to Layout after it, and that leaves Edit Mode."""
    screen = bpy.data.workspaces["UV Editing"].screens[0]
    area = next(area for area in screen.areas if area.type == "IMAGE_EDITOR")
    region = next(region for region in area.regions if region.type == "WINDOW")
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], screen=screen, area=area, region=region):
        for operator, options in calls:
            if operator(**options) != {"FINISHED"}:
                common.fail(f"{operator} did nothing")
    if obj.mode != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")


def pack(obj, average=True, rotate=False, margin=MARGIN):
    """UV > Average Islands Scale, and UV > Pack Islands without Rotate."""
    bpy.ops.mesh.select_all(action="SELECT")
    in_uv_editor(obj, *([(bpy.ops.uv.average_islands_scale, {})] if average else []), (bpy.ops.uv.pack_islands, {"rotate": rotate, "margin": margin}))


def body_steps(obj, seen=lambda step: None, lines=BODY_LINES):
    """The steps of the lesson on the body, up to the packed map. `seen` is called with the name of what was done."""
    edit(obj)
    seen("editing")
    select_leather(obj)
    seen("leather")
    hide()
    seen("hidden")
    for name, places in lines.items():
        for place in places:
            click_line(obj, place)
        seen(name)
    bpy.ops.mesh.mark_seam(clear=False)
    seen("marked")
    boundary()
    seen("ends")
    bpy.ops.mesh.mark_seam(clear=False)
    seen("ends_marked")
    unwrap()
    seen("unwrapped")
    in_uv_editor(obj, (bpy.ops.uv.average_islands_scale, {}))
    seen("averaged")
    pack(obj, average=False)
    seen("packed")
    bpy.ops.mesh.reveal(select=True)
    seen("shown")


def leather_seams(obj, lines=LEATHER_LINES):
    """The first half of the exercise: only gloves and boots show, and get one line each."""
    select_leather(obj)
    hide(others=True)
    bpy.ops.mesh.select_all(action="DESELECT")
    for place in lines:
        click_line(obj, place)
    bpy.ops.mesh.mark_seam(clear=False)


def finish(obj):
    """The whole exercise after the steps, as the last hint does it. Leaves Edit Mode."""
    leather_seams(obj)
    bpy.ops.mesh.reveal(select=False)
    unwrap()
    pack(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
