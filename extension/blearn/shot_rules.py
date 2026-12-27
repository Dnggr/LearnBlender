"""The rules of lesson 12-05: three simulations in one shot, and the moment of it that the learner chose for the picture.

They look at the frame that the learner is at and never leave it. The shot itself is judged by the rules of the lessons
before, in physics_rules and fluid_rules.
"""

import math

import numpy as np
from mathutils import Vector

from . import fluid_rules, physics_rules, rules
from .places import Fault, objects_at
from .physics_rules import NOT_YET, _cloth, _from_pole, _gone, _Move, _named, _pole, _saved, _sheet, _size, _skins, _start, _world_points
from .rules import OK, Result

# A piece that has moved this far, in parts of its size, is broken out of the wall. Everybody sees that.
OUT = 0.25
# Less of an object than this on the picture is cut off, and with more of its points behind something it is hidden.
ON_PICTURE, HIDDEN = 0.6, 0.75
# So many points of each object are looked at.
POINTS = 40


def sims_fit(context, name: str) -> Result:
    """The cloth is baked, and both the cloth and the fire go on until the last frame of the shot."""
    obj, cloth, problem = _cloth(context, name)
    if problem:
        return problem
    scene, cache = context.scene, cloth.point_cache
    if not cache.is_baked:
        return Fault(f'"{name}" is not baked yet, so its movement is lost as soon as you change something', objects_at(obj))
    if cache.frame_start > scene.frame_start or cache.frame_end < scene.frame_end:
        return Fault(f'"{name}" moves from frame {cache.frame_start} to {cache.frame_end}, and the shot goes from {scene.frame_start} to {scene.frame_end}', objects_at(obj))
    domain, settings, problem = fluid_rules._domain(context)
    if problem:
        return problem
    if settings.cache_frame_start > scene.frame_start or settings.cache_frame_end < scene.frame_end:
        return Fault(f"The fire burns from frame {settings.cache_frame_start} to {settings.cache_frame_end}, and the shot goes from {scene.frame_start} to {scene.frame_end}", objects_at(domain))
    return OK


def breaks_now(context, pieces: str, name: str, least: int, part: float = 0.2) -> Result:
    """In the frame that the learner is at, enough pieces are out of their place."""
    moves, hitter, problem = _saved(context, pieces, name, least)
    skins, failure = _skins(context, moves) if not problem else ({}, None)
    if problem or failure:
        return failure or (False, NOT_YET)
    start, now = _start(context, moves.values()), context.scene.frame_current_final
    stones = [obj for obj in moves if obj is not hitter]
    rest = {obj: moves[obj].at(start) for obj in stones}
    out = sum(_gone(rest[obj], moves[obj].at(now), _size(skins[obj], rest[obj])) > OUT for obj in stones)
    needed = math.ceil(part * len(stones))
    if out < needed:
        what = "the wall still stands" if not out else f"only {out} of {len(stones)} pieces have left their place"
        return Fault(f"You are at frame {now:g}, and there {what}. Go to a frame in which it breaks, {needed} pieces or more", objects_at(*stones))
    return OK


def flies_now(context, name: str, to: str, part: float = 0.38) -> Result:
    """In the frame that the learner is at, the wind carries the cloth."""
    obj, _modifier, problem = _cloth(context, name)
    pole, missing = _pole(context, to) if not problem else (None, None)
    sheet, failure = _sheet(context, name, to) if not problem and not missing else (None, None)
    if problem or missing or failure:
        return problem or missing or failure
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        points = _world_points(obj, [vert.co for vert in bm.verts])
    now = context.scene.frame_current
    if _from_pole(pole, points).mean() < part * sheet[3]:
        return Fault(f'You are at frame {now}, and there "{name}" hangs down beside "{to}". The wind does not carry it', objects_at(obj))
    before, way = sheet[0], pole[1]
    if abs((points.mean(axis=0) - before.mean(axis=0)) @ way) > 0.75 * sheet[4]:
        return Fault(f'You are at frame {now}, and "{name}" has left "{to}"', objects_at(obj))
    if len(before) == len(points) and np.abs(points - before).max() < physics_rules.FLAT * sheet[3]:
        return Fault(f'You are at frame {now}, and there "{name}" is as flat as a board, without one fold', objects_at(obj))
    return OK


def _some_points(context, name: str) -> np.ndarray | None:
    obj = context.scene.objects[name]
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure or not bm.verts:
            return None
        points = _world_points(obj, [vert.co for vert in bm.verts])
    return points[np.unique(np.linspace(0, len(points) - 1, min(POINTS, len(points))).round().astype(int))]


def _covered(context, eye: Vector, point: Vector, own, clear) -> bool:
    """Whether something that the picture shows stands between the camera and a point. The box of the fire doesn't count."""
    graph = context.evaluated_depsgraph_get()
    way = point - eye
    far, way, start = way.length - 0.01, way.normalized(), eye
    for _times in range(20):
        left = far - (start - eye).length
        if left <= 0:
            return False
        hit, place, _normal, _index, obj, _matrix = context.scene.ray_cast(graph, start, way, distance=left)
        if not hit:
            return False
        if obj.original not in own and obj.original not in clear and not obj.original.hide_render:
            return True
        start = place + way * 0.002
    return False


def shot_sees(context, pieces: str, names: list[str], wide: float = 0.12) -> Result:
    """The active camera has the pieces and the named objects on its picture in this frame. None is cut off, hidden or tiny."""
    camera, problem = rules._active_camera(context)
    if problem:
        return False, problem
    stones = physics_rules._pieces(context, pieces)
    if not stones:
        return False, f'There is no object with a name that starts with "{pieces}"'
    for name in names:
        _obj, problem = _named(context, name)
        if problem:
            return problem
    scene, at = context.scene, objects_at(camera)
    frame = camera.data.view_frame(scene=scene)
    left, right = min(corner.x for corner in frame), max(corner.x for corner in frame)
    low, top = min(corner.y for corner in frame), max(corner.y for corner in frame)
    depth, flat = -frame[0].z, camera.data.type != "PERSP"
    place = camera.matrix_world.normalized()
    to_camera = np.array(place.inverted())
    clear = {obj for obj in scene.objects if fluid_rules._part(obj, "DOMAIN")}
    eye = place.translation
    for objects, called in ((stones, "the wall"), *(([scene.objects[name]], f'"{name}"') for name in names)):
        why = next((why for obj in objects if (why := rules._why_not_rendered(context, obj))), None)
        if why:
            return Fault(why, objects_at(*objects))
        found = [points for obj in objects if (points := _some_points(context, obj.name)) is not None]
        if not found:
            return Fault(f"There is nothing of {called}", objects_at(*objects))
        points = np.concatenate(found)
        seen = points @ to_camera[:3, :3].T + to_camera[:3, 3]
        ahead = seen[:, 2] < -1e-3
        if not ahead.any():
            return Fault(f"The camera looks away from {called}", at)
        spots = (seen[ahead][:, :2] * (1 if flat else -depth / seen[ahead][:, 2:]) - (left, low)) / (right - left, top - low)
        inside = ((spots > -0.002) & (spots < 1.002)).all(axis=1)
        if inside.sum() < ON_PICTURE * len(points):
            side = "not on the picture" if not inside.any() else "cut off at the edge of the picture"
            return Fault(f"In this frame {called} is {side}", at)
        if objects is stones and np.ptp(spots[inside], axis=0).max() < wide:
            return Fault(f"The wall is only {np.ptp(spots[inside], axis=0).max() * 100:.0f}% of the picture, needs {wide * 100:.0f}% or more. Move the camera closer", at)
        if flat:
            continue
        few = points[ahead][inside]
        few = few[np.unique(np.linspace(0, len(few) - 1, min(POINTS, len(few))).round().astype(int))]
        if np.mean([_covered(context, eye, Vector(point), set(objects), clear) for point in few]) > HIDDEN:
            return Fault(f"Something stands between the camera and {called}", at)
    return OK


SHOT_RULES = {"sims_fit": sims_fit, "breaks_now": breaks_now, "flies_now": flies_now, "shot_sees": shot_sees}
rules.RULES |= SHOT_RULES
