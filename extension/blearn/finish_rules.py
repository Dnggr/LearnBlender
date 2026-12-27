"""The rules of lesson 10-08: a whole fighter of the learner's own, from the mesh to the video.

Nothing here knows how the fighter looks. A check of this lesson is about one stage of the work, so it often stands for
several rules of the lessons before. `all_of` runs them one after another and says what the first one that fails says.
"""

import inspect
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from . import fbx_rules, paint_rules, places, rules
from .places import Fault, bones_at, mesh_at, objects_at
from .rules import OK, Result

# Two tones have the same hue when their shares of red, green and blue differ by less than this.
SAME_HUE = 0.07
# How much lighter or darker one tone must be than the other: a part of its brightness, and never less than this step.
LIGHTER, STEP = 0.1, 0.03
# The ground may be this far above or below the lowest point of the fighter, in meters.
ON_GROUND = 0.06
# A point that moved this far after the export, in meters, is a change you see.
MOVED = 0.005
# How many ways are looked at round the fighter, and how far.
WAYS, FAR = 36, 30.0


# Several rules in one check.


def _parts(check: dict) -> list[dict]:
    """The rules of an `all_of`, each as a check of its own. What the parts share stands only once, beside them."""
    shared = {key: value for key, value in check.items() if key not in ("rule", "label", "hint", "parts")}
    made = []
    for part in check["parts"]:
        takes = inspect.signature(rules.RULES[part["rule"]]).parameters
        made.append({**{key: value for key, value in shared.items() if key in takes}, "hint": check.get("hint", ""), **part})
    return made


def _result(context, part: dict) -> Result:
    return rules.RULES[part["rule"]](context, **{key: value for key, value in part.items() if key not in ("rule", "hint")})


def all_of(context, parts: list[dict], **shared) -> Result:
    """Each of these rules must pass. The first one that fails says what is wrong and where."""
    for part in _parts({"parts": parts, **shared}):
        ok, detail = result = _result(context, part)
        if not ok:
            return Fault(detail, places.place_of(context, part, result))
    return OK


def at_fault(context, check: dict) -> dict:
    """The part of an `all_of` that fails, with its own hint. Any other check is its own only part."""
    if check["rule"] != "all_of":
        return check
    return next((part for part in _parts(check) if not _result(context, part)[0]), check)


# The paint.


def shaded(context, name: str, share: float = 0.03, thirds: tuple = ("The lowest third", "The middle third", "The highest third")) -> Result:
    """In each third of its height, the color that covers the most must also be there lighter or darker.

    So it does not matter which colors a fighter has, and a different color on another part is no light and dark.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = rules._picture_on(obj, bm)
        if problem:
            return Fault(problem, objects_at(obj))
        if image.size[0] * image.size[1] > 4 * rules._MAX_PIXELS:
            return False, f"The picture is {image.size[0]} by {image.size[1]} pixels. 2048 by 2048 is enough"
        read = paint_rules._Read(image)
        heights = {face: (obj.matrix_world @ face.calc_center_median()).z for face in bm.faces}
        low, high = min(heights.values()), max(heights.values())
        if high - low < 1e-6:
            return Fault(f'"{name}" is flat', objects_at(obj))
        for number, part in enumerate(thirds):
            faces = [face for face, height in heights.items() if number <= (height - low) / (high - low) * 3 <= number + 1]
            if not faces:
                continue
            colors = np.asarray(rules._colors_on(read, paint_rules._Some(bm, faces), uvs), dtype=float)[:, :3]
            if len(colors) and _other_tones(colors) < share:
                return Fault(f"{part} is still flat: its main color has no lighter and no darker tone", mesh_at(obj, bm, faces))
        return OK


def _other_tones(colors) -> float:
    """How much of these points has the hue of the main color, and is lighter or darker than it."""
    _steps, which, counts = np.unique(np.floor(colors * 16), axis=0, return_inverse=True, return_counts=True)
    main = np.median(colors[which.ravel() == counts.argmax()], axis=0)

    def hue(color):
        # A dark color has hardly any hue, so near black all of them become alike.
        return (color + 0.02) / (color + 0.02).sum(axis=-1, keepdims=True)

    light, bright = colors.max(axis=1), main.max()
    alike = np.abs(hue(colors) - hue(main)).max(axis=1) < SAME_HUE
    return float((alike & (np.abs(light - bright) > max(LIGHTER * bright, STEP))).mean())


# The bones.


def bones_used(context, rig: str, name: str, least: int) -> Result:
    """At least so many bones of the rig hold a part of the body."""
    armature = context.scene.objects.get(rig)
    if armature is None or armature.type != "ARMATURE":
        return False, f'No armature named "{rig}" in this scene'
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        layer = bm.verts.layers.deform.active
        deform = {bone.name for bone in armature.data.bones if bone.use_deform}
        groups = {group.index: group.name for group in obj.vertex_groups if group.name in deform}
        held = {groups[number] for vert in bm.verts for number, weight in vert[layer].items() if number in groups and weight > 0.1} if layer else set()
    if len(held) >= least:
        return OK
    what = "1 bone moves" if len(held) == 1 else f"{len(held)} bones move"
    return Fault(f'Only {what} a part of "{name}", needs {least}', bones_at(armature, sorted(deform - held)) or objects_at(armature))


# The file for the game.


def fbx_has_clips(context, file: str, rig: str, actions: list[str]) -> Result:
    """The file holds these clips, each as long as now. It may hold more clips of the fighter, and nothing that moves a camera."""
    found, problem = fbx_rules._file(context, file)
    if problem:
        return problem
    clips = {name.removeprefix(f"{rig}|") for name in found.clips}
    known = context.blend_data.actions
    others = [name for name in sorted(clips - set(actions)) if name in known]
    strange = next((name for name in others if not _moves_bones(known[name])), None)
    if strange:
        return False, f'"{file}" has the clip "{strange}", which moves no bone. It is not one of the fighter'
    return fbx_rules.fbx_clips(context, file, rig, [*actions, *others])


def fbx_same_body(context, file: str, name: str, tolerance: float = 0.02) -> Result:
    """A body on bones is as big in the file as it is now without its pose, with as many triangles, its points in the same places,
    the same UV map and its bones.

    `fbx_same_size` measures what you see, and the file holds the body as it was built, whatever clip plays.
    """
    found, problem = fbx_rules._file(context, file)
    if problem:
        return problem
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    thing = found.objects.get(name)
    if thing is None or thing["size"] is None:
        return False, f'"{name}" is not in "{file}"'
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        now = rules._triangles(bm)
    if thing["triangles"] != now:
        return False, f'"{name}" has {thing["triangles"]} triangles in "{file}", and {now} now. Export it again'
    if thing["loose"] and any(modifier.type == "ARMATURE" and modifier.object for modifier in context.scene.objects[name].modifiers):
        return False, f'{thing["loose"]} point{"" if thing["loose"] == 1 else "s"} of "{name}" follow{"s" if thing["loose"] == 1 else ""} no bone in "{file}". Bind it, and export it again'
    if any(modifier.show_viewport and modifier.type != "ARMATURE" for modifier in context.scene.objects[name].modifiers):
        return OK  # what it adds can't be told from the pose
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        size = obj.matrix_world.to_scale()
        places = [vert.co * size for vert in bm.verts]
        # The file has the corners in the same order. A game takes the first map.
        layer = next(iter(bm.loops.layers.uv.values()), None)
        corners = [loop[layer].uv.copy() for face in bm.faces for loop in face.loops] if layer else None
    # Sorted, because the axes in the file are others.
    here = sorted(max(place[axis] for place in places) - min(place[axis] for place in places) for axis in range(3))
    if any(abs(there - one) > max(tolerance * one, 0.001) for there, one in zip(sorted(thing["size"]), here)):
        return False, f'"{name}" has another size in "{file}" than now. Export it again'
    far = fbx_rules.from_middle(np.array(places, dtype=float).reshape(-1, 3))
    if len(far) != len(thing["far"]) or (np.abs(far - thing["far"]) > MOVED).any():
        return False, f'"{name}" has another shape in "{file}" than now. Export it again'
    if corners and _other_map(thing["map"], corners):
        return False, f'"{name}" has another UV map in "{file}" than now, so the paint would lie in wrong places. Export it again'
    return OK


def _other_map(there: list | None, here: list) -> bool:
    """Do more than a few corners lie in another place of the picture?"""
    if there is None or len(there) != len(here):
        return True
    return sum(math.dist(one, other) > 0.005 for one, other in zip(there, here)) > 0.01 * len(here)


def _moves_bones(action) -> bool:
    curves = (curve for layer in action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves)
    return any(curve.data_path.startswith("pose.bones[") for curve in curves)


# The place.


def _own(context, name: str) -> list:
    """The fighter and all that hangs on its rig."""
    obj = context.scene.objects[name]
    top = obj.parent if obj.parent and obj.parent.type == "ARMATURE" else obj
    return [obj, top, *top.children_recursive]


def _first_hit(context, graph, start: Vector, way: Vector, far: float, own: set) -> tuple:
    """The first place on a line that is not a part of the fighter and that a render shows, and what is there."""
    gone = 0.0
    for _step in range(60):
        hit, place, normal, _index, other, _matrix = context.scene.ray_cast(graph, start + way * gone, way, distance=far - gone)
        if not hit:
            return None, None, None
        if other.original not in own and not other.original.hide_render:
            return place, normal, other.original
        gone = (place - start).length + 0.002
    return None, None, None


def stands_in_arena(context, name: str, closed: float = 0.3) -> Result:
    """The fighter stands on a ground, and walls, pillars or hills close this part of the way round it.

    How the place was built, how large it is and what its parts are called does not matter.
    """
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    obj = context.scene.objects[name]
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        points = [obj.matrix_world @ vert.co for vert in bm.verts]
    if not points:
        return False, f'"{name}" has no surface'
    own, graph = set(_own(context, name)), context.evaluated_depsgraph_get()
    low, high = (Vector(pick(point[axis] for point in points) for axis in range(3)) for pick in (min, max))
    tall = high.z - low.z
    if tall < 1e-3:
        return False, f'"{name}" is flat'
    # Under each foot, from a little above the sole. One of the feet may be in the air.
    feet = sorted(points, key=lambda point: point.z)[: max(4, len(points) // 12)]
    gaps, under = [], None
    for foot in feet:
        place, _normal, other = _first_hit(context, graph, Vector((foot.x, foot.y, low.z + 0.4 * tall)), Vector((0, 0, -1)), 0.4 * tall + FAR, own)
        if place is not None:
            under = under or other
            gaps.append(foot.z - place.z)
    if not gaps:
        return Fault(f'There is no ground under "{name}"', objects_at(obj))
    gap = min(gaps)
    if gap > ON_GROUND:
        return Fault(f'"{name}" hangs {gap * 100:.0f} cm above "{under.name}"', objects_at(obj))
    if gap < -ON_GROUND:
        return Fault(f'"{name}" stands {-gap * 100:.0f} cm deep in "{under.name}"', objects_at(obj))
    chest = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z + 0.5 * tall))
    met = 0
    for number in range(WAYS):
        angle = 2 * math.pi * (number + 0.5) / WAYS
        met += _first_hit(context, graph, chest, Vector((math.cos(angle), math.sin(angle), 0)), FAR, own)[0] is not None
    if met / WAYS < closed - 1e-6:
        return Fault(f'Walls or hills close {met / WAYS * 100:.0f}% of the way round "{name}", needs {closed * 100:.0f}%', objects_at(obj))
    return OK


# The picture.


def still_picture(context, long: int) -> Result:
    """A .png that is this many pixels or more along its longer side lies beside the open file.

    A picture that the scene itself uses, such as the paint of the fighter, is no picture of it.
    """
    path = context.blend_data.filepath
    if not path:
        return False, rules._NEVER_SAVED
    folder = os.path.dirname(path)
    try:
        files = sorted(file for file in os.listdir(folder) if file.casefold().endswith(".png"))
    except OSError:
        return False, f'The folder "{os.path.basename(folder) or folder}" of this file is not there any more. Save the file again'
    used = {os.path.realpath(bpy.path.abspath(image.filepath, library=image.library)) for image in context.blend_data.images if image.users and image.filepath and image.source == "FILE"}
    small = None
    for file in files:
        whole = os.path.join(folder, file)
        size = None if os.path.realpath(whole) in used else rules._png_size(whole)
        if size and max(size[:2]) >= long:
            return OK
        small = small or (size and f'"{file}" is {size[0]} x {size[1]} pixels, and one side needs {long} or more')
    return False, small or f'There is no rendered .png in the folder "{os.path.basename(folder) or folder}", where the open file is'


fbx_rules.FBX_RULES |= {"fbx_has_clips": fbx_has_clips, "fbx_same_body": fbx_same_body}
FINISH_RULES = {"all_of": all_of, "shaded": shaded, "bones_used": bones_used, "fbx_has_clips": fbx_has_clips, "fbx_same_body": fbx_same_body, "stands_in_arena": stands_in_arena, "still_picture": still_picture}
rules.RULES |= FINISH_RULES
