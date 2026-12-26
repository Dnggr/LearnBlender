"""The rule of lesson 10-02: a hand that was joined to an arm, compared with the hand on the other arm.

The other hand is already where it belongs. So the rule needs no measures of its own: it mirrors what is past the one
wrist and looks how far what is past the other one is from it in size, in direction and in the side of the thumb.
"""

from math import cos, radians

from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

from . import rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result, _open_shown

LEAST_POINTS = 24  # a box with two cuts is no hand
OUTER = 0.75  # from this share of the way to the wrist on, a point belongs to the arm or the hand and not to the body
BRIDGE = 0.03  # how far past the wrist the ring of the hand may lie
SAME = 0.004
WRIST = 0.08  # the ring of a wrist lies within this far of its middle
SIZE = (0.65, 1.5)
TURN = cos(radians(30))


def _hand(points, wrist: Vector) -> tuple:
    """How long it is from the wrist, which way it goes, and how far its width reaches out more to the back than to the front."""
    middle = sum(points, Vector()) / len(points) - wrist
    low, high = min(point.y for point in points), max(point.y for point in points)
    return max((point - wrist).length for point in points), middle.normalized(), (low + high) / 2 - wrist.y


def _has_wrist(points, wrist: Vector, side: str) -> bool:
    """Whether the other arm, which nobody works on, has the ring of its wrist at the place it should have."""
    mirrored = Vector((wrist.x if side == "right" else -wrist.x, wrist.y, wrist.z))
    return sum((point - mirrored).length < WRIST for point in points) >= 4


def hand_like_other(context, name: str, wrist: list, side: str = "right") -> Result:
    """Past the wrist of `side` there must be a hand like the one on the other arm.

    `wrist` is the middle of the wrist on the left side of the body, which is at X above 0. The body looks along -Y
    and its middle is at X 0 of the object. When its origin came from another part, it is where that body stands in the world.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        wrist = Vector(wrist)
        # The part that was clicked last gives the origin. After a join with the hand last, the points count from the hand.
        places = {vert: vert.co for vert in bm.verts}
        if not _has_wrist(places.values(), wrist, side):
            world = {vert: obj.matrix_world @ vert.co for vert in bm.verts}
            places = world if _has_wrist(world.values(), wrist, side) else places

        def outer(sign: int) -> dict:
            """The end of the arm on one side with its hand, each point at its place on the left side."""
            return {vert: Vector((point.x * sign, point.y, point.z)) for vert, point in places.items() if point.x * sign > wrist.x * OUTER}

        sign = 1 if side == "left" else -1
        own, other = outer(sign), outer(-sign)
        far = [point for point in other.values() if point.x > wrist.x + BRIDGE]
        if not far:
            return Fault(f'There is no hand on the other arm of "{name}" to compare with', objects_at(obj))
        way = (sum(far, Vector()) / len(far) - wrist).normalized()
        arm = [point for point in other.values() if (point - wrist).dot(way) <= BRIDGE]
        other = {vert: point for vert, point in other.items() if (point - wrist).dot(way) > BRIDGE}
        # Both arms are alike, so what is not on the other arm is the hand. It is found where it hangs down or stands up too.
        tree = KDTree(len(arm))
        for number, place in enumerate(arm):
            tree.insert(place, number)
        tree.balance()
        own = {vert: point for vert, point in own.items() if not arm or tree.find(point)[2] > SAME}
        if len(own) < LEAST_POINTS:
            return Fault(f'There is no hand on the {side} arm of "{name}"', objects_at(obj))
        long, along, thumb = _hand(list(own.values()), wrist)
        long_other, along_other, thumb_other = _hand(list(other.values()), wrist)
        place = mesh_at(obj, bm, list(own), shown=True)
        share = long / long_other
        if not SIZE[0] <= share <= SIZE[1]:
            word = "longer" if share > 1 else "shorter"
            return Fault(f"The {side} hand reaches {long * 100:.0f} cm past the wrist and the other one {long_other * 100:.0f} cm, so it is much {word}", place)
        # A thumb on the wrong side pulls the middle to that side. That has its own message.
        if max(along.dot(along_other), along.dot(along_other @ Matrix.Diagonal((1, -1, 1)))) < TURN:
            return Fault(f"The {side} hand points another way than its arm", place)
        if thumb * thumb_other < 0 and abs(thumb) > 0.35 * abs(thumb_other):
            return Fault(f"The thumb of the {side} hand is at the back", place)
        if abs(thumb) < 0.35 * abs(thumb_other):
            return Fault(f"The thumb of the {side} hand does not point to the front", place)
    return OK


JOIN_RULES = {"hand_like_other": hand_like_other}
rules.RULES |= JOIN_RULES
