"""The button Show me: it selects the place of a failed check in the learner's scene, so that they see it.

Besides Load starter file, this is all that changes something in the scene: the mode, the selection and the active object.
"""

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import lessons, rules
from .checker import check_now
from .places import Place

_MODES = {"OBJECT": "Object Mode", "BONE": "Pose Mode"}  # and Edit Mode for the parts of a mesh
_BRUSHES = {"SCULPT": "Sculpt Mode", "TEXTURE_PAINT": "Texture Paint", "WEIGHT_PAINT": "Weight Paint", "VERTEX_PAINT": "Vertex Paint"}
_PARTS = {"VERT": ("point", "points"), "EDGE": ("edge", "edges"), "FACE": ("face", "faces")}
_GONE = "This problem is gone, so there is nothing to show. Press Check my work again"
# The number of the check that was shown last and what was said, for the panel. The bar at the bottom is easy to miss.
last_shown: tuple[int, str] | None = None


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
        global last_shown
        checks = lessons.get_lesson(context.window_manager.blearn_lesson)["checks"]
        if not 0 <= self.number < len(checks):
            return {"CANCELLED"}
        kind, message, changed = show(context, checks[self.number])
        last_shown = (self.number, f"{message}. Press Home to see everything again." if kind == "INFO" else message)
        self.report({kind}, message)
        return {"FINISHED"} if changed else {"CANCELLED"}


def show(context, check: dict) -> tuple[str, str, bool]:
    """Select where the problem of a check is. Returns the kind of report, its text and whether anything changed."""
    place, problem = _look(context, check)
    if problem:
        return "WARNING", problem, False
    modes = [obj for obj in context.view_layer.objects if obj.mode != "OBJECT"]
    # The Tab key does not lead back to these.
    before = next((_BRUSHES[obj.mode] for obj in modes if obj.mode in _BRUSHES), None)
    if modes:
        if before:
            _keep_step(f"Before Show me, in {before}")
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
        if before:
            _keep_step(f"Leave {before}")
        _select_parts(context, shown[0], place)
    else:
        hidden = len(place.objects) - len(shown)
    covered = _bring_into_view(context, shown[0], place)
    more = f". {hidden} more {'is' if hidden == 1 else 'are'} hidden" if hidden else ""
    more += f". Ctrl + Z{' twice' if place.kind in _PARTS else ''} brings you back to {before}" if before else ""
    more += ". The model covers what is selected: press Alt + Z to see through it" if covered else ""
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


def _lines_of(context, obj) -> list:
    """The lines in the Outliner of the collections that hold an object."""
    found, left = [], [context.view_layer.layer_collection]
    while left:
        line = left.pop()
        left += line.children
        if obj.name in line.collection.objects:
            found.append(line)
    return found


def _in_the_way(context, obj, place: Place) -> str:
    """Why this object can't be selected or opened, or "". Nothing is unhidden here: that is for the learner to do."""
    space = _viewport(context)[0]
    if space and space.local_view and obj.name in context.view_layer.objects and not obj.local_view_get(space):
        return f'"{obj.name}" does not show in Local View. Choose View > Local View > Toggle Local View to see all objects'
    if not obj.visible_get(view_layer=context.view_layer):
        return rules._why_hidden(context, obj.name)
    if space and not obj.visible_in_viewport_get(space):
        return f'This 3D viewport does not show "{obj.name}"'
    if obj.hide_select:
        return f'"{obj.name}" can\'t be selected. In Object Mode, click it in the Outliner. In the tab Object, open Visibility and tick Selectable, then Show me again'
    locked = next((line.collection for line in _lines_of(context, obj) if line.collection.hide_select), None)
    if locked:
        return f'"{obj.name}" can\'t be selected. Click its collection "{locked.name}" in the Outliner. In the tab Collection, open Visibility and tick Selectable, then Show me again'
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


def _keep_step(message: str):
    """A step for Ctrl + Z, for the way back to a brush.

    The first one keeps the mode of the brush: strokes don't, and neither may the step before them. The second one stands
    between the brush and Edit Mode, because Ctrl + Z there only leaves Edit Mode. Without both, it depends on what the
    learner did before whether Ctrl + Z ends in Object Mode, and pressed once more it takes strokes away.
    """
    bpy.ops.ed.undo_push(message=message)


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


def _eye(context, space):
    """The camera that a viewport in camera view looks through."""
    return space.camera if space.use_local_camera else context.scene.camera


def _bring_into_view(context, obj, place: Place) -> bool:
    """Move the view to what is selected. Returns whether the model covers all of it."""
    space, area, region = _viewport(context)
    if region is None:
        return False
    # With Lock Camera to View it would move the camera of the learner.
    # Who looks through this very camera sees best there what is wrong with it. From behind a low camera
    # the view would even end up under the floor.
    if space.region_3d.view_perspective == "CAMERA" and (space.lock_camera or obj == _eye(context, space)):
        return False
    if place.kind in _PARTS:
        return _look_at_parts(space, obj, place)
    with context.temp_override(area=area, region=region):
        if bpy.ops.view3d.view_selected.poll():
            bpy.ops.view3d.view_selected()
            # An object that fills the view hides what is wrong with its place: the gap beside it, or what it stands in.
            space.region_3d.view_distance *= _ROOM_ROUND_OBJECT
    return False


def _look_at_parts(space, obj, place: Place) -> bool:
    """Look at the selected parts of the mesh in Edit Mode, from the side that they face.

    View > Frame Selected would go so close to a small face that the learner no longer knows where it is.
    """
    bm = bmesh.from_edit_mesh(obj.data)
    parts = [part for part in {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[place.kind] if part.select]
    corners = [obj.matrix_world @ vert.co for part in parts for vert in _corners(part)]
    everything = [obj.matrix_world @ vert.co for vert in bm.verts]
    middle, reach = _ball_round(corners)
    size = max(reach, _ROOM_ROUND * _ball_round(everything)[1])

    view = space.region_3d
    turn = obj.matrix_world.to_3x3().inverted_safe().transposed()
    faces = sum((turn @ part.normal for part in parts), Vector()) if place.kind == "FACE" else Vector()
    toward_eye = view.view_rotation @ Vector((0, 0, 1))
    if view.view_perspective == "CAMERA":
        view.view_perspective = "PERSP"
    if faces.length > 1e-6 and not view.lock_rotation and faces.normalized().dot(toward_eye) < _SLANT:
        # Half from the front and half from where the learner looked before, so that the turn is as small as it can be.
        toward_eye = (faces.normalized() + 0.7 * toward_eye).normalized()
        if toward_eye.dot(faces) <= 0:
            toward_eye = faces.normalized()
        view.view_rotation = toward_eye.to_track_quat("Z", "Y")
    view.view_location = middle
    view.view_distance = max(size * 3.4 * space.lens / 50, 0.01)
    return _covered(bm, obj, parts, toward_eye, size)


_ROOM_ROUND_OBJECT = 2.5  # how much further away than View > Frame Selected
_ROOM_ROUND = 0.7  # how much of the model shows around a small part
_SLANT = 0.35  # a face that looks further away than this is hard to see


def _corners(part) -> list:
    return [part] if isinstance(part, bmesh.types.BMVert) else list(part.verts)


def _ball_round(points: list) -> tuple[Vector, float]:
    """The middle of the box round these points, and how far the farthest one is from it."""
    low, high = (Vector(map(pick, zip(*points))) for pick in (min, max))
    middle = (low + high) / 2
    return middle, max((point - middle).length for point in points)


def _covered(bm, obj, parts: list, toward_eye: Vector, size: float) -> bool:
    """Whether another face of the model is in front of each of these parts."""
    tree = BVHTree.FromPolygons([obj.matrix_world @ vert.co for vert in bm.verts], [[vert.index for vert in face.verts] for face in bm.faces if not face.hide])
    for part in parts:
        verts = _corners(part)
        middle = obj.matrix_world @ (sum((vert.co for vert in verts), Vector()) / len(verts))
        if tree.ray_cast(middle + toward_eye * size * 0.002, toward_eye)[0] is None:
            return False
    return True
