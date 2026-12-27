"""The rules of level 6: bones, what hangs on them and how the mesh follows.

Bones are judged in their rest pose, as Edit Mode shows them, except by the rules that are about a pose. In Edit Mode
of the armature the new bones are only in `edit_bones`, so they are read from there.
"""

import math

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, bones_at, objects_at, points_at
from .press import kept
from .rules import OK, Result


# What Blender makes of a typed number is a little off: 10 degrees become 9.9999.
DEGREES_OFF, METERS_OFF = 0.1, 1e-4


class _Bone:
    """A bone in its rest pose, with its two ends in the world, and `root` and `tip` as the armature sees them."""

    def __init__(self, obj, bone, head, tail):
        self.name = bone.name
        self.parent = bone.parent.name if bone.parent else None
        self.root, self.tip = head.copy(), tail.copy()
        self.head, self.tail = obj.matrix_world @ head, obj.matrix_world @ tail
        # The same two ends when the armature stands in the middle and is not turned.
        size = obj.matrix_world.to_scale()
        self.own_head, self.own_tail = head * size, tail * size
        self.deforms = bone.use_deform


def _bones(context, name: str) -> tuple[dict, Result | None]:
    """The bones of an armature by name, and why there are none."""
    obj = context.scene.objects.get(name)
    if obj is None:
        return {}, rules.object_exists(context, name)
    if obj.type != "ARMATURE":
        return {}, Fault(f'"{name}" is not an armature', objects_at(obj))
    problem = rules.no_place(obj)
    if problem:
        return {}, (False, problem)
    if min(abs(size) for size in obj.matrix_world.to_scale()) < 1e-6:
        return {}, (False, f'The scale of "{name}" is 0, so it has no size. Press Alt + S in Object Mode')
    # Ask the armature and not the object: a linked duplicate may be the one in Edit Mode.
    if obj.data.is_editmode:
        found = {bone.name: _Bone(obj, bone, bone.head, bone.tail) for bone in obj.data.edit_bones}
    else:
        found = {bone.name: _Bone(obj, bone, bone.head_local, bone.tail_local) for bone in obj.data.bones}
    return found, None if found else (False, f'"{name}" has no bones')


def _listed(names: list, most: int = 3) -> str:
    """Some names, and how many more there are."""
    shown = ", ".join(f'"{name}"' for name in names[:most])
    return f"{shown} and {len(names) - most} more" if len(names) > most else shown


def armature_exists(context, rig: str) -> Result:
    """An armature with this name must be in the scene."""
    return _bones(context, rig)[1] or OK


def bones_exist(context, rig: str, bones: list[str]) -> Result:
    """The armature must have a bone with each of these names. It may have others."""
    found, problem = _bones(context, rig)
    if problem:
        return problem
    missing = [bone for bone in bones if bone not in found]
    if not missing:
        return OK

    def plain(text: str) -> str:
        return "".join(letter for letter in text.lower() if letter.isalnum())

    detail = f"There is no bone named {_listed(missing)}"
    near = next((other for other in found if plain(other) == plain(missing[0])), None)
    if near:
        detail += f'. There is one named "{near}". The name must be the same letter for letter'
    return Fault(detail, bones_at(context.scene.objects[rig], [near] if near else []))


def _bones_with_a_pose(context, rig: str, bones: list[str]) -> Result:
    """Like `bones_exist`, for the rules that look at the pose. A bone that was just made in Edit Mode has none yet."""
    problem = bones_exist(context, rig, bones)
    if not problem[0]:
        return problem
    new = [bone for bone in bones if bone not in context.scene.objects[rig].pose.bones]
    if not new:
        return OK
    return False, f"{_listed(new)} {'is' if len(new) == 1 else 'are'} new. Press Tab to leave Edit Mode, then check again"


def bone_parents(context, rig: str, parents: dict[str, str]) -> Result:
    """Each bone in `parents` must hang on the bone it names."""
    found, problem = _bones(context, rig)
    if problem:
        return problem
    problem = bones_exist(context, rig, list(dict.fromkeys([*parents, *parents.values()])))
    if not problem[0]:
        return problem
    wrong = [bone for bone, parent in parents.items() if found[bone].parent != parent]
    if not wrong:
        return OK
    first = found[wrong[0]]
    has = f'hangs on "{first.parent}"' if first.parent else "hangs on no bone"
    more = f". {len(wrong) - 1} more {'is' if len(wrong) == 2 else 'are'} wrong" if len(wrong) > 1 else ""
    return Fault(f'"{first.name}" {has}, needs "{parents[first.name]}"{more}', bones_at(context.scene.objects[rig], wrong))


def bones_mirrored(context, rig: str, tolerance: float = 0.01) -> Result:
    """Each bone with .L at the end of its name must have one with .R that is its mirror image, left and right of the middle."""
    found, problem = _bones(context, rig)
    if problem:
        return problem
    obj = context.scene.objects[rig]
    ends = {".L": ".R", ".R": ".L"}
    sided = [bone for bone in found.values() if bone.name[-2:] in ends]
    if not sided:
        return False, "No bone has .L or .R at the end of its name"
    alone = [bone.name for bone in sided if bone.name[:-2] + ends[bone.name[-2:]] not in found]
    if alone:
        return Fault(f"{_listed(alone)} {'has' if len(alone) == 1 else 'have'} no partner on the other side", bones_at(obj, alone))
    # Symmetrize has its mirror in the armature, so a rig that was moved aside is as good as one in the middle.
    problem = _not_mirrored(obj, sided, found, "head", "tail", tolerance)
    return OK if problem is None or _not_mirrored(obj, sided, found, "own_head", "own_tail", tolerance) is None else problem


def _not_mirrored(obj, sided: list, found: dict, head: str, tail: str, tolerance: float) -> Result | None:
    """What is wrong with the two sides, where `head` and `tail` say which ends of the bones count. None when they are right."""
    for bone in sided:
        other = found[bone.name[:-2] + {".L": ".R", ".R": ".L"}[bone.name[-2:]]]
        for end in (head, tail):
            one, two = getattr(bone, end), getattr(other, end)
            if (Vector((-one.x, one.y, one.z)) - two).length > tolerance:
                return Fault(f'"{bone.name}" and "{other.name}" are not mirror images of each other', bones_at(obj, [bone.name, other.name]))
    # The front of a character looks along -Y, so its own left is on the side of +X.
    swapped = [bone.name for bone in sided if bone.name.endswith(".L") and (getattr(bone, head) + getattr(bone, tail)).x < 0]
    if swapped:
        return Fault(f"{_listed(swapped)} {'is' if len(swapped) == 1 else 'are'} on the right side of the character", bones_at(obj, swapped))
    return None


def _body(context, name: str) -> tuple:
    """The surface of a mesh in the world as it is before an armature bends it, and why there is none."""
    problem = rules.not_a_mesh(context, name)
    if problem:
        return None, (False, problem)
    obj = context.scene.objects[name]
    bent = any(modifier.type == "ARMATURE" for modifier in obj.modifiers)
    with (rules._open_mesh if bent else rules._open_shown)(context, name) as (obj, bm, failure):
        if failure:
            return None, failure
        points = [obj.matrix_world @ vert.co for vert in bm.verts]
        return (points, [[vert.index for vert in face.verts] for face in bm.faces]), None


def bones_inside(context, rig: str, name: str, bones: list[str] | None = None, within: float = 0.01) -> Result:
    """Both ends of each bone must be inside the mesh, or at most `within` meters outside. Without `bones`, of all that deform it."""
    found, problem = _bones(context, rig)
    if problem:
        return problem
    body, problem = _body(context, name)
    if problem:
        return problem
    tree = BVHTree.FromPolygons(*body)
    if bones:
        problem = bones_exist(context, rig, bones)
        if not problem[0]:
            return problem
    outside = [
        bone.name
        for bone in found.values()
        if (bone.name in bones if bones else bone.deforms)
        and any(tree.find_nearest(end)[3] > within and not rules._is_inside(end, tree) for end in (bone.head, bone.tail))
    ]
    if not outside:
        return OK
    return Fault(f'{_listed(outside)} {"reaches" if len(outside) == 1 else "reach"} out of "{name}"', bones_at(context.scene.objects[rig], outside))


def arms_in_given_body(context, rig: str, name: str, places: list, arms: list[str], share: float = 0.03) -> Result:
    """A body that the course hands out must not hang on the rig of a fighter with other proportions.

    `places` are corners of that body, and any other body passes: hands may hang there as objects, float or be
    missing, and then bones that stick out are right. In the known body, a bone of `arms` is wrong when its left and
    its right twin both reach out of it by more than `share` of its height. One alone can hold a weapon.
    """
    found, problem = _bones(context, rig)
    if problem:
        return problem
    body, problem = _body(context, name)
    if problem:
        return problem
    tree, heights = BVHTree.FromPolygons(*body), [point.z for point in body[0]]
    limit = share * (max(heights) - min(heights))
    far = {}
    for arm in arms:
        twins = [found.get(f"{arm}.{side}") for side in "LR"]
        if all(bone and bone.deforms for bone in twins):
            out = [max(0 if rules._is_inside(end, tree) else tree.find_nearest(end)[3] for end in (bone.head, bone.tail)) for bone in twins]
            if min(out) > limit:
                far |= {bone.name: by for bone, by in zip(twins, out)}
    if not far or not rules.corners_in_place(context, name, places)[0]:
        return OK
    # The pair that sticks out most says enough.
    worst = sorted(sorted(far, key=far.get, reverse=True)[:2])
    return Fault(f'"{worst[0]}" and "{worst[1]}" stick {max(far.values()) * 100:.0f} cm out of "{name}". This body does not fit this rig', bones_at(context.scene.objects[rig], worst))


def bone_ends(context, rig: str, name: str, ends: dict[str, list[float]]) -> Result:
    """The tip of each bone must be at a height of the mesh: from and to, as a part of its height from 0 to 1.

    A bone that is not there is left to `bones_exist`, unless none of them is.
    """
    found, problem = _bones(context, rig)
    if problem:
        return problem
    known = {bone: place for bone, place in ends.items() if bone in found}
    if not known:
        return bones_exist(context, rig, list(ends))
    body, problem = _body(context, name)
    if problem:
        return problem
    low, high = (pick(point.z for point in body[0]) for pick in (min, max))
    for bone, (lowest, highest) in known.items():
        up = (found[bone].tail.z - low) / max(high - low, 1e-6)
        if not lowest - METERS_OFF <= up <= highest + METERS_OFF:
            way = "low" if up < lowest else "high"
            return Fault(
                f'The tip of "{bone}" is too {way}: at {up:.0%} of the height, needs {lowest:.0%} to {highest:.0%}',
                bones_at(context.scene.objects[rig], [bone]),
            )
    return OK


def _deforming(context, rig: str) -> set:
    """The names of the bones that move a mesh."""
    return {bone.name for bone in _bones(context, rig)[0].values() if bone.deforms}


def follows_rig(context, rig: str, name: str) -> Result:
    """The mesh must have an Armature modifier for this armature, and every point must follow a bone of it at least a little."""
    _found, problem = _bones(context, rig)
    if problem:
        return problem
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    obj, armature = context.scene.objects[name], context.scene.objects[rig]
    modifiers = [modifier for modifier in obj.modifiers if modifier.type == "ARMATURE"]
    ours = [modifier for modifier in modifiers if modifier.object is armature]
    if not ours:
        if not modifiers:
            return False, f'"{name}" has no Armature modifier'
        other = modifiers[0].object
        return False, f'The Armature modifier of "{name}" is for {_listed([other.name]) if other else "no object"}, needs "{rig}"'
    if len(modifiers) > 1:
        return False, f'"{name}" has {len(modifiers)} Armature modifiers, needs 1'
    if not ours[0].show_viewport:
        return False, f'The Armature modifier of "{name}" is switched off'
    points = _weights(context, obj, rig)
    free = [number for number, follows in enumerate(points) if not follows]
    if free:
        loose = len(free)
        return Fault(f"{loose} point{'' if loose == 1 else 's'} of {len(points)} follow{'s' if loose == 1 else ''} no bone", points_at(obj, free))
    return OK


@kept
def _weights(context, obj, rig: str, least: float = 0.001) -> list[dict]:
    """For each point of a mesh, how much it follows each bone, by name."""
    bones = _deforming(context, rig)
    names = {group.index: group.name for group in obj.vertex_groups if group.name in bones}
    return [{names[group]: weight for group, weight in groups.items() if group in names and weight > least} for _place, groups in _points(obj)]


@kept
def _points(obj) -> list[tuple]:
    """The place of each point of a mesh in its own axes, and its weights by the number of the group."""
    if not obj.data.is_editmode:
        return [(vert.co, {entry.group: entry.weight for entry in vert.groups}) for vert in obj.data.vertices]
    bm = bmesh.from_edit_mesh(obj.data)
    layer = bm.verts.layers.deform.active
    return [(vert.co.copy(), dict(vert[layer].items()) if layer else {}) for vert in bm.verts]


def _bound(context, rig: str, name: str) -> Result | None:
    """What is wrong when the weights of this mesh for this armature can't be read, or None."""
    _found, problem = _bones(context, rig)
    if problem:
        return problem
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    if not any(_weights(context, context.scene.objects[name], rig)):
        return False, f'No point of "{name}" follows a bone of "{rig}"'
    return None


def region_follows(context, rig: str, name: str, bone: str, low: list, high: list, least: float = 0.9) -> Result:
    """Every point in a box must follow one bone with at least this share of its weights, so that this part stays stiff.

    `low` and `high` are two corners of the box, in meters from the origin of the armature, in the rest pose.
    """
    problem = _bound(context, rig, name) or _no(bones_exist(context, rig, [bone]))
    if problem:
        return problem
    obj, armature = context.scene.objects[name], context.scene.objects[rig]
    place = armature.matrix_world.inverted() @ obj.matrix_world
    inside = [number for number, (at, _groups) in enumerate(_points(obj)) if all(a <= value <= b for a, value, b in zip(low, place @ at, high))]
    return _all_follow(context, rig, obj, bone, inside, least)


def below_follows(context, rig: str, name: str, bone: str, least: float = 0.9) -> Result:
    """Every point lower than the root of a bone, on its side of the body, must follow it. For the boots of a fighter of any size."""
    problem = _bound(context, rig, name) or _no(bones_exist(context, rig, [bone]))
    if problem:
        return problem
    obj, armature = context.scene.objects[name], context.scene.objects[rig]
    place = armature.matrix_world.inverted() @ obj.matrix_world
    root = _bones(context, rig)[0][bone].root
    points = [place @ at for at, _groups in _points(obj)]
    return _all_follow(context, rig, obj, bone, [index for index, point in enumerate(points) if point.z < root.z and point.x * root.x > 0], least)


def none_above_follow(context, rig: str, name: str, bones: list[str], above: str, most: float = 0.1) -> Result:
    """No point above the middle of the bone `above` may follow these bones with more than `most` of its weights.

    A brush that slips off a boot also paints what is behind it. The body looks right until the foot moves, and tears then.
    """
    problem = _bound(context, rig, name) or _no(bones_exist(context, rig, [*bones, above]))
    if problem:
        return problem
    obj, armature = context.scene.objects[name], context.scene.objects[rig]
    place = armature.matrix_world.inverted() @ obj.matrix_world
    bone = _bones(context, rig)[0][above]
    height = (bone.root.z + bone.tip.z) / 2
    wrong = {}
    for number, ((at, _groups), follows) in enumerate(zip(_points(obj), _weights(context, obj, rig))):
        pulls = [pull for pull in bones if follows.get(pull, 0) > (most + 0.005) * sum(follows.values())]
        if (place @ at).z > height and pulls:
            wrong[number] = pulls
    if not wrong:
        return OK
    found = [pull for pull in bones if any(pull in pulls for pulls in wrong.values())]
    one = len(wrong) == 1
    return Fault(f'{len(wrong)} point{"" if one else "s"} above the middle of "{above}" follow{"s" if one else ""} {_listed(found)}', points_at(obj, list(wrong)))


def only_modifiers(context, name: str, types: list[str]) -> Result:
    """The mesh must have no modifiers but these. For a rig, a Mirror has to be applied first. One for the shading may stay."""
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    others = [modifier.name for modifier in context.scene.objects[name].modifiers if modifier.type not in types and not rules.only_shades(modifier)]
    return (False, f'"{name}" still has {_listed(others)}') if others else OK


def _all_follow(context, rig: str, obj, bone: str, inside: list, least: float) -> Result:
    if not inside:
        return False, f'"{obj.name}" has no points where "{bone}" is, so it is not in its place'
    follows = _weights(context, obj, rig)
    shares = {index: follows[index].get(bone, 0) / (sum(follows[index].values()) or 1) for index in inside}
    soft = [index for index, share in shares.items() if share < least - 0.005]
    if not soft:
        return OK
    worst = min(soft, key=shares.get)
    other = max((follow for follow in follows[worst] if follow != bone), key=follows[worst].get, default=None)
    also = f', and one of them follows "{other}" with {follows[worst][other]:.2f}' if other else ""
    return Fault(f'{len(soft)} of {len(inside)} points there follow "{bone}" too little{also}', points_at(obj, soft))


def _no(result: Result) -> Result | None:
    """A result only when it is a failure."""
    return None if result[0] else result


def bones_per_point(context, rig: str, name: str, most: int = 4) -> Result:
    """No point may follow more bones than a game engine takes."""
    problem = _bound(context, rig, name)
    if problem:
        return problem
    obj = context.scene.objects[name]
    counts = [len(follows) for follows in _weights(context, obj, rig, 0)]
    over = [number for number, count in enumerate(counts) if count > most]
    if not over:
        return OK
    return Fault(
        f"{len(over)} point{' follows' if len(over) == 1 else 's follow'} more than {most} bones, the most is {max(counts)}",
        points_at(obj, over),
    )


def weights_add_up(context, rig: str, name: str, within: float = 0.01) -> Result:
    """The weights of each point must add up to 1."""
    problem = _bound(context, rig, name)
    if problem:
        return problem
    obj = context.scene.objects[name]
    sums = [sum(follows.values()) for follows in _weights(context, obj, rig, 0)]
    off = {number: total for number, total in enumerate(sums) if abs(total - 1) > within}
    if not off:
        return OK
    return Fault(
        f"The weights of {len(off)} point{'' if len(off) == 1 else 's'} do not add up to 1, one has {max(off.values(), key=lambda total: abs(total - 1)):.2f}",
        points_at(obj, off),
    )


def hangs_on_bone(context, rig: str, name: str, bone: str, within: float | None = None) -> Result:
    """The object must be the child of one bone. With `within`, some of it must be at most that many meters from the bone."""
    problem = bones_exist(context, rig, [bone])
    if not problem[0]:
        return problem
    obj = context.scene.objects.get(name)
    if obj is None:
        return rules.object_exists(context, name)
    armature = context.scene.objects[rig]
    if obj.parent is not armature:
        return False, f'"{name}" hangs on {_listed([obj.parent.name]) if obj.parent else "nothing"}, needs the bone "{bone}" of "{rig}"'
    if obj.parent_type != "BONE":
        return False, f'"{name}" hangs on all of "{rig}" and not on one bone'
    if obj.parent_bone != bone:
        return False, f'"{name}" hangs on the bone "{obj.parent_bone}", needs "{bone}"'
    if within is not None and obj.type == "MESH":
        problem = _bones_with_a_pose(context, rig, [bone])
        if not problem[0]:
            return problem
        posed = armature.pose.bones[bone]
        head, tail = (armature.matrix_world @ end for end in (posed.head, posed.tail))
        with rules._open_mesh(context, name) as (_obj, bm, failure):
            if failure:
                return failure
            bm.verts.index_update()
            tree, _low, _high = rules._world_tree(obj, bm)
        # Along the bone, so that a hand may hold a stick anywhere.
        off = min(tree.find_nearest(head.lerp(tail, step / 8))[3] for step in range(9))
        if off > within + METERS_OFF:
            return False, f'"{name}" is {off:.2f} m away from the bone "{bone}", needs at most {within:g} m'
    return OK


def bones_posed(context, rig: str, count: int, degrees: float = 10, bones: list[str] | None = None) -> Result:
    """At least `count` bones must be turned away from their rest pose by `degrees` or more. With `bones`, each of those."""
    problem = _no(_bones_with_a_pose(context, rig, bones)) if bones else _bones(context, rig)[1]
    if problem:
        return problem
    obj = context.scene.objects[rig]
    turned = [bone.name for bone in obj.pose.bones if math.degrees(bone.matrix_basis.to_quaternion().angle) % 360 >= degrees - DEGREES_OFF]
    if obj.data.pose_position == "REST":
        return False, f'"{rig}" shows its rest position, so nobody sees the pose'
    still = [bone for bone in bones or [] if bone not in turned]
    if still:
        return Fault(f"{_listed(still)} {'is' if len(still) == 1 else 'are'} not turned by {degrees:g} degrees or more", bones_at(obj, still))
    if len(turned) >= count:
        return OK
    return False, f"{len(turned) or 'No'} bone{' is' if len(turned) == 1 else 's are'} turned by {degrees:g} degrees or more, needs {count}"


def free_controls(context, rig: str, bones: list) -> Result:
    """These bones are handles for the hand of the animator: they have no parent, and Deform is off."""
    problem = _no(bones_exist(context, rig, bones))
    if problem:
        return problem
    found = _bones(context, rig)[0]
    for name in bones:
        place = bones_at(context.scene.objects[rig], [name])
        if found[name].parent:
            return Fault(f'"{name}" hangs on "{found[name].parent}", needs no parent', place)
        if found[name].deforms:
            return Fault(f'Deform is still on for "{name}"', place)
    return OK


def _constraint(context, rig: str, bone: str, kinds: dict, target: str | None = None, best=None):
    """The constraint of this kind on a bone that works fully, and what is wrong. `kinds` maps a type to its name on the screen.

    Of several, one that `best` says yes to comes first, and one that works.
    """
    problem = _no(_bones_with_a_pose(context, rig, [bone, *([target] if target else [])]))
    if problem:
        return None, problem
    armature = context.scene.objects[rig]
    shown = next(iter(kinds.values()))
    found = [limit for limit in armature.pose.bones[bone].constraints if limit.type in kinds]
    if not found:
        return None, (False, f'"{bone}" has no {shown} constraint')
    right = [limit for limit in found if not target or (limit.target is armature and limit.subtarget == target)]
    if not right:
        if found[0].subtarget == target:
            # The bone is right, but it is a bone of nothing, or of another armature.
            has = f'"{found[0].target.name}"' if found[0].target else "nothing"
            return None, (False, f'The {shown} of "{bone}" has {has} as its target, needs "{rig}" and then the bone "{target}"')
        aim = found[0].subtarget or (found[0].target.name if found[0].target else None)
        return None, (False, f'The {shown} of "{bone}" has {_listed([aim]) if aim else "nothing"} as its target, needs "{target}"')
    right.sort(key=lambda limit: (bool(best) and not best(limit), limit.mute or not limit.is_valid, limit.influence < 0.99))
    if right[0].mute or not right[0].is_valid:
        return None, (False, f'The {shown} of "{bone}" is switched off or not complete')
    if right[0].influence < 0.99:
        return None, (False, f'The Influence of {shown} on "{bone}" is {right[0].influence:.2f}, needs 1')
    return right[0], None


def bone_looks_at(context, rig: str, bone: str, target: str, front: list, degrees: float = 5) -> Result:
    """A bone must turn to a target with a Damped Track, and so that its front looks there.

    `front` is the direction of the front in the rest pose, as in [0, -1, 0].
    """
    _limit, problem = _constraint(context, rig, bone, {"DAMPED_TRACK": "Damped Track", "TRACK_TO": "Track To"}, target)
    if problem:
        return problem
    armature = context.scene.objects[rig]
    if armature.data.pose_position == "REST":
        return False, f'"{rig}" shows its rest position, so no constraint works'
    posed = armature.pose.bones[bone]
    turn = posed.matrix.to_3x3() @ armature.data.bones[bone].matrix_local.to_3x3().inverted()
    looks, aim = turn @ Vector(front), armature.pose.bones[target].head - posed.head
    if aim.length < 1e-4:
        return False, f'"{target}" is in the same place as "{bone}"'
    off = math.degrees(looks.angle(aim))
    if off <= degrees:
        return OK
    return False, f'The front of "{bone}" looks {off:.0f} degrees past "{target}"'


def bone_copies(context, rig: str, bone: str, source: str, space: str = "LOCAL") -> Result:
    """A bone must turn as another one does: each from its own rest pose, or with `space` "WORLD" in the same direction."""
    limit, problem = _constraint(context, rig, bone, {"COPY_ROTATION": "Copy Rotation"}, source)
    if problem:
        return problem
    spaces = {"Target": limit.target_space, "Owner": limit.owner_space}
    # The two are the same for bones whose rest poses are the same, and Pose Space is the world of the armature.
    right = ("LOCAL", "LOCAL_OWNER_ORIENT") if space == "LOCAL" else ("WORLD", "POSE")
    wrong = [name for name, used in spaces.items() if used not in right]
    if wrong:
        return False, f'{" and ".join(wrong)} of the Copy Rotation on "{bone}" must be {"Local" if space == "LOCAL" else "World"} Space'
    if not (limit.use_x and limit.use_y and limit.use_z) or limit.invert_x or limit.invert_y or limit.invert_z:
        return False, f'The Copy Rotation of "{bone}" leaves out an axis or inverts one'
    return OK


def bone_has_ik(context, rig: str, bone: str, target: str, pole: str, chain: int = 2) -> Result:
    """The end of a leg or an arm must reach for a control with Inverse Kinematics, and its joint must point to a pole."""
    limit, problem = _constraint(context, rig, bone, {"IK": "Inverse Kinematics"}, target)
    if problem:
        return problem
    if limit.chain_count != chain:
        return False, f'Chain Length of the Inverse Kinematics on "{bone}" is {limit.chain_count}, needs {chain}'
    problem = _no(_bones_with_a_pose(context, rig, [pole]))
    if problem:
        return problem
    armature = context.scene.objects[rig]
    if limit.pole_target is not armature or limit.pole_subtarget != pole:
        return False, f'The Pole Target of the Inverse Kinematics on "{bone}" is not "{pole}"'
    if armature.data.pose_position == "REST":
        return False, f'"{rig}" shows its rest position, so no constraint works'
    bones = armature.pose.bones
    lower = bones[bone]
    upper = lower
    for _step in range(chain - 1):
        upper = upper.parent or upper
    away = (lower.tail - bones[target].head).length
    if away > 0.02:
        return False, f'"{bone}" ends {away:.2f} m away from "{target}", which is too far for it to reach'
    # How far the joint is off the straight line, and in which direction.
    line = lower.tail - upper.head
    if line.length < 1e-4:
        return OK

    def aside(point):
        offset = point - upper.head
        return offset - offset.project(line)

    joint, aim = aside(lower.head), aside(bones[pole].head)
    if joint.length < 0.004 or aim.length < 0.004:
        return OK  # A straight leg points nowhere.
    off = math.degrees(joint.angle(aim))
    if off > 20:
        return False, f'The joint above "{bone}" points {off:.0f} degrees past "{pole}", so change Pole Angle'
    return OK


def bones_front_back(context, rig: str, bones: list[str], least: float) -> Result:
    """In the pose, the first and the second bone must be at least this many meters apart, seen from the side. Either may be in front."""
    problem = _no(_bones_with_a_pose(context, rig, bones))
    if problem:
        return problem
    armature = context.scene.objects[rig]
    if armature.data.pose_position == "REST":
        return False, f'"{rig}" shows its rest position, so nobody sees the pose'
    one, two = (armature.pose.bones[bone].head.y for bone in bones)
    if abs(one - two) < least - 0.005:
        return False, f'"{bones[0]}" and "{bones[1]}" are {abs(one - two):.2f} m apart from front to back, needs {least:g} m or more'
    return OK


def bone_moved(context, rig: str, bone: str, direction: list, least: float) -> Result:
    """In the pose, the root of a bone must be at least this many meters from its rest place, in one direction."""
    problem = _no(_bones_with_a_pose(context, rig, [bone]))
    if problem:
        return problem
    armature = context.scene.objects[rig]
    if armature.data.pose_position == "REST":
        return False, f'"{rig}" shows its rest position, so nobody sees the pose'
    moved = (armature.pose.bones[bone].head - armature.data.bones[bone].head_local).dot(Vector(direction).normalized())
    if moved < least - 0.005:
        return False, f'"{bone}" is moved by {max(moved, 0):.2f} m, needs {least:g} m or more'
    return OK


def bones_in_place(context, rig: str, bones: list[str], within: float = 0.02) -> Result:
    """In the pose, none of these bones may be moved off the parent it hangs on. A bone that is connected can't be."""
    problem = _no(_bones_with_a_pose(context, rig, bones))
    if problem:
        return problem
    obj = context.scene.objects[rig]
    moved = {bone.name: bone.matrix_basis.to_translation().length for bone in obj.pose.bones if bone.name in bones and not bone.bone.use_connect}
    off = [name for name in bones if moved.get(name, 0) > within + METERS_OFF]
    if off:
        return Fault(f"{_listed(off)} {'was' if len(off) == 1 else 'were'} moved by {max(moved.values()):.2f} m, away from the body", bones_at(obj, off))
    return OK


def bone_limited(context, rig: str, bone: str, axis: str, low: list, high: list) -> Result:
    """A Limit Rotation in Local Space must hold one axis of a bone. `low` and `high` are the least and the most degrees for Min and for Max."""
    letter = axis.lower()
    limit, problem = _constraint(context, rig, bone, {"LIMIT_ROTATION": "Limit Rotation"}, best=lambda limit: getattr(limit, f"use_limit_{letter}"))
    if problem:
        return problem
    if not getattr(limit, f"use_limit_{letter}"):
        return False, f'Limit {axis} is off in the Limit Rotation of "{bone}"'
    if limit.owner_space != "LOCAL":
        return False, f'Owner of the Limit Rotation on "{bone}" must be Local Space'
    for name, value, (least, most) in (("Min", getattr(limit, f"min_{letter}"), low), ("Max", getattr(limit, f"max_{letter}"), high)):
        value = math.degrees(value)
        if not least - 0.5 <= value <= most + 0.5:
            return False, f'{name} of Limit {axis} on "{bone}" is {value:.0f} degrees, needs {f"{least:g} to {most:g}" if least != most else f"{least:g}"}'
    return OK


def joints_at(context, rig: str, places: dict[str, list[float]], within: float = 0.05) -> Result:
    """The root of each bone must be near a place, in meters from the origin of the armature, in the rest pose."""
    problem = _no(bones_exist(context, rig, list(places)))
    if problem:
        return problem
    found = _bones(context, rig)[0]
    # A rig that was moved aside with its body keeps its joints. One that was resized may fit only in the world.
    off = {name: min((end - Vector(place)).length for end in (found[name].head, found[name].own_head)) for name, place in places.items()}
    far = [name for name, distance in off.items() if distance > within]
    if not far:
        return OK
    worst = max(far, key=off.get)
    return Fault(
        f'{len(far)} of {len(places)} joints are not in their place, "{worst}" is {off[worst]:.2f} m off',
        bones_at(context.scene.objects[rig], sorted(far, key=off.get, reverse=True)),
    )


def no_armature(context, name: str) -> bool:
    """Whether there is no armature with this name and with bones. Then a rule for its bones has nothing to judge."""
    return _bones(context, name)[1] is not None


RIG_RULES = {
    "armature_exists": armature_exists,
    "bones_exist": bones_exist,
    "bone_parents": bone_parents,
    "bones_mirrored": bones_mirrored,
    "bones_inside": bones_inside,
    "bone_ends": bone_ends,
    "arms_in_given_body": arms_in_given_body,
    "follows_rig": follows_rig,
    "hangs_on_bone": hangs_on_bone,
    "bones_posed": bones_posed,
    "region_follows": region_follows,
    "below_follows": below_follows,
    "none_above_follow": none_above_follow,
    "only_modifiers": only_modifiers,
    "bones_per_point": bones_per_point,
    "weights_add_up": weights_add_up,
    "free_controls": free_controls,
    "bone_looks_at": bone_looks_at,
    "bone_copies": bone_copies,
    "bone_limited": bone_limited,
    "bone_has_ik": bone_has_ik,
    "bone_moved": bone_moved,
    "bones_in_place": bones_in_place,
    "bones_front_back": bones_front_back,
    "joints_at": joints_at,
}
rules.RULES |= RIG_RULES
