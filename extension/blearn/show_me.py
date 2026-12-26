"""The button Show me: it selects the place of a failed check in the learner's scene, so that they see it.

Besides Load starter file, this is all that changes something in the scene: the mode, the selection and the active object.
"""

import bmesh
import bpy

from . import lessons, rules
from .checker import check_now
from .places import Place

_MODES = {"OBJECT": "Object Mode", "BONE": "Pose Mode"}  # and Edit Mode for the parts of a mesh
_PARTS = {"VERT": ("point", "points"), "EDGE": ("edge", "edges"), "FACE": ("face", "faces")}
_GONE = "This problem is gone, so there is nothing to show. Press Check my work again"


class BLEARN_OT_show_me(bpy.types.Operator):
    """Select the problem in your scene and bring it into view. This does not change your model"""

    bl_idname = "blearn.show_me"
    bl_label = "Show me"
    bl_options = {"UNDO", "INTERNAL"}

    number: bpy.props.IntProperty(name="Check", description="The number of the check in its lesson, from 0")

    @classmethod
    def poll(cls, context):
        return lessons.get_lesson(context.window_manager.blearn_lesson) is not None

    def execute(self, context):
        checks = lessons.get_lesson(context.window_manager.blearn_lesson)["checks"]
        if not 0 <= self.number < len(checks):
            return {"CANCELLED"}
        kind, message, changed = show(context, checks[self.number])
        self.report({kind}, message)
        return {"FINISHED"} if changed else {"CANCELLED"}


def show(context, check: dict) -> tuple[str, str, bool]:
    """Select where the problem of a check is. Returns the kind of report, its text and whether anything changed."""
    place, problem = _look(context, check)
    if problem:
        return "WARNING", problem, False
    modes = [obj for obj in context.view_layer.objects if obj.mode != "OBJECT"]
    if modes:
        _leave_modes(context, modes)
        # Only now does the mesh itself have what was done in Edit Mode or Sculpt Mode, in this order.
        place, problem = _look(context, check)
        if problem:
            return "WARNING", problem, True

    shown = [obj for name in place.objects if (obj := context.scene.objects[name]) and not _in_the_way(context, obj, place)]
    for obj in context.view_layer.objects:
        obj.select_set(obj in shown)
    context.view_layer.objects.active = shown[0]
    if place.kind == "BONE":
        hidden = _select_bones(shown[0], place.parts)
    elif place.kind != "OBJECT":
        hidden = place.hidden
        _select_parts(context, shown[0], place)
    else:
        hidden = len(place.objects) - len(shown)
    _bring_into_view(context)
    more = f". {hidden} more {'is' if hidden == 1 else 'are'} hidden" if hidden else ""
    return "INFO", f"{_what(place, shown, hidden)} selected in {_MODES.get(place.kind, 'Edit Mode')}{more}", True


def _look(context, check: dict) -> tuple[Place | None, str]:
    """The place of the problem as the scene is now, or why nothing can be selected."""
    ok, _detail, place = check_now(context, check)
    if ok or place is None:
        return None, _GONE if ok else "The scene has changed, so this can't be shown any more. Press Check my work again"
    reasons = [_in_the_way(context, context.scene.objects[name], place) for name in place.objects]
    if all(reasons):
        return None, reasons[0]
    if place.kind in _PARTS and not place.parts:
        return None, f'The {_PARTS[place.kind][1]} to show are hidden in "{place.objects[0]}". Press Alt + H in Edit Mode, then Show me again'
    if place.kind == "BONE" and not _shown_bones(context.scene.objects[place.objects[0]], place.parts):
        return None, f'The bones to show are hidden in "{place.objects[0]}". Press Alt + H in Pose Mode, then Show me again'
    return place, ""


def _in_the_way(context, obj, place: Place) -> str:
    """Why this object can't be selected or opened, or "". Nothing is unhidden here: that is for the learner to do."""
    space = _viewport(context)[0]
    if space and space.local_view and obj.name in context.view_layer.objects and not obj.local_view_get(space):
        return f'"{obj.name}" does not show in Local View. Choose View > Local View > Toggle Local View to see all objects'
    if not obj.visible_get(view_layer=context.view_layer):
        return rules._why_hidden(context, obj.name)
    if space and not obj.visible_in_viewport_get(space):
        return f'This 3D viewport does not show "{obj.name}"'
    if obj.hide_select or any(line.collection.hide_select for line in rules._lines_of(context, obj)):
        return f'"{obj.name}" can\'t be selected: the arrow on its line in the Outliner is off'
    # A linked mesh can't be edited, and a linked object can't change its mode. See File > Link.
    linked = [obj] if place.kind == "BONE" else [obj, obj.data] if place.kind in _PARTS else []
    if any(data.library or data.override_library for data in linked):
        return f'"{obj.name}" comes from another Blender file, so it can\'t be opened here'
    return ""


def _leave_modes(context, objects: list):
    for obj in objects:
        if obj.mode != "OBJECT":  # leaving takes along the others that are in the same mode
            context.view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode="OBJECT")


def _select_parts(context, obj, place: Place):
    """Go to Edit Mode and select these parts of the mesh, and nothing else."""
    context.tool_settings.mesh_select_mode = [place.kind == kind for kind in _PARTS]
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(obj.data)
    everything = {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}
    for parts in everything.values():
        for part in parts:
            part.select_set(False)
    bm.select_history.clear()
    wanted = set(place.parts)
    for number, part in enumerate(everything[place.kind]):
        if number in wanted:
            part.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)


def _shown_bones(rig, names: tuple) -> list:
    """Those of the bones that are not hidden, by themselves or with their Bone Collections. One from Edit Mode counts as shown."""
    bones = [(name, rig.pose.bones.get(name)) for name in names]
    return [
        name
        for name, bone in bones
        if bone is None
        or not bone.hide
        and (not bone.bone.collections or any(group.is_visible_effectively for group in bone.bone.collections))
    ]


def _select_bones(rig, names: tuple) -> int:
    """Go to Pose Mode and select these bones, and nothing else. Returns how many of them are hidden."""
    bpy.ops.object.mode_set(mode="POSE")
    shown = _shown_bones(rig, names)
    for bone in rig.pose.bones:
        bone.select = bone.name in shown
    rig.data.bones.active = rig.data.bones[shown[0]]
    return len(names) - len(shown)


def _what(place: Place, shown: list, hidden: int) -> str:
    """What was selected, in words, with the verb."""
    if place.kind in _PARTS:
        one, many = _PARTS[place.kind]
        count = len(place.parts)
        return f'{count} {one if count == 1 else many} of "{shown[0].name}" {"is" if count == 1 else "are"}'
    names = [obj.name for obj in shown] if place.kind == "OBJECT" else _shown_bones(shown[0], place.parts)
    if len(names) > 2:
        return f"{len(names)} {'objects' if place.kind == 'OBJECT' else 'bones'} are"
    return " and ".join(f'"{name}"' for name in names) + (" is" if len(names) == 1 else " are")


def _viewport(context) -> tuple:
    """The 3D viewport that the button was pressed in, and its area and main region. None without a window."""
    area = context.area
    if area is None or area.type != "VIEW_3D":
        return None, None, None
    return area.spaces.active, area, next((region for region in area.regions if region.type == "WINDOW"), None)


def _bring_into_view(context):
    """View > Frame Selected."""
    space, area, region = _viewport(context)
    # With Lock Camera to View it would move the camera of the learner.
    if region is None or (space.region_3d.view_perspective == "CAMERA" and space.lock_camera):
        return
    with context.temp_override(area=area, region=region):
        if bpy.ops.view3d.view_selected.poll():
            bpy.ops.view3d.view_selected()
