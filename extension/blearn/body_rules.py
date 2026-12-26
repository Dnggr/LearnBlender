"""Rules of level 5 about the parts of a body: arms on both sides, feet that point to the front, a jaw and a mouth.

Front is the side that Numpad 1 shows. Lengths are measured in the world, as shares of the height or the depth.
"""

from statistics import median

import numpy
from mathutils import Vector

from . import arrays, rules
from .places import Fault, mesh_at, objects_at
from .press import kept
from .rules import OK, Result


def sticks_out_both(context, name: str, by: float) -> Result:
    """Something reaches to the left and to the right of the trunk, on each side `by` times as far as to its front and back.

    The trunk is where the object stands: the lowest tenth of it.
    """
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points = _points(obj, bm)
        # Around the faces: a loose point far below would else be the foot.
        low, high = Vector(points.min(axis=0)), Vector(points.max(axis=0))
        foot = points[points[:, 2] <= low.z + (high.z - low.z) / 10, 0].tolist()
    middle, deep = (min(foot) + max(foot)) / 2, (high.y - low.y) / 2
    if deep < 1e-6:
        return False, f'"{name}" is flat'
    reach = {"left": middle - low.x, "right": high.x - middle}
    short = [side for side, far in reach.items() if far < (by - 0.005) * deep]
    if not short:
        return OK
    where = "the left and the right" if len(short) == 2 else f"the {short[0]}"
    return Fault(f"Nothing sticks out clearly to {where}, seen with Numpad 1", objects_at(obj))


@kept
def _points(obj, bm) -> numpy.ndarray:
    """The points of a mesh in the world, and more along its long edges, for a box has none between its ends. Some come twice."""
    mesh, world = arrays.of(bm), arrays.world(obj, bm)
    points = world[mesh.used]
    # Two faces share an edge, so its points come twice.
    one, other = world[mesh.corners], world[mesh.corners[mesh.following]]
    # A sculpt has a million edges, and none of them is longer than this.
    long = numpy.linalg.norm((other - one).astype(float), axis=1) > 0.01 * float(numpy.ptp(points, axis=0).max())
    steps = numpy.arange(1, 8, dtype=numpy.float32)[:, None, None] / 8
    return numpy.concatenate((points, (one[long] * (1 - steps) + other[long] * steps).reshape(-1, 3))).astype(float)


def feet_to_front(context, name: str) -> Result:
    """The feet don't point to the back: they reach further out before the leg than behind it, or as far."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points = _points(obj, bm)
    y, z = points[:, 1], points[:, 2]
    low, high = float(z.min()), float(z.max())
    height = high - low
    if height < 1e-6:
        return False, f'"{name}" is flat'
    foot = y[z <= low + 0.08 * height]
    leg = y[(low + 0.15 * height <= z) & (z <= low + 0.22 * height)]
    if not len(leg):
        return OK  # it has no legs, and the check of the legs says so
    front, back = (leg.min() - foot.min()) / height, (foot.max() - leg.max()) / height
    if back <= max(front, 0) + 0.02:
        return OK
    return Fault("Its feet point to the back. The front is the side you see with Numpad 1", objects_at(obj))


def tube_whole(context, name: str, ends: int = 2) -> Result:
    """A tube may be open at its ends and nowhere else, so it has as many open rings as `ends`, or fewer."""
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        loops = sorted(rules._open_loops(bm), key=len)
        if len(loops) <= ends:
            return OK
        extra = set().union(*loops[: len(loops) - ends])
        edges = [edge for edge in bm.edges if len(edge.link_faces) == 1 and set(edge.verts) <= extra]
        return Fault(f"It is open in {len(loops)} places, needs {ends} or fewer: its ends", mesh_at(obj, bm, edges))


def rings_round_one(context, name: str, across: list[float], up: list[float], count: int) -> Result:
    """As `rings_round`, and the rings run around one place. Inset faces with a border each are places of their own."""
    result = rules.rings_round(context, name, across, up, count)
    if not result[0]:
        return result
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        low, high = rules._world_box(obj, bm)
        height, turn = high.z - low.z, obj.matrix_world.to_3x3().inverted_safe().transposed()
        near = {}
        shares = (arrays.moved(obj.matrix_world, arrays.middles(bm))[:, 2].astype(float) - low.z) / height
        for face in arrays.picked(bm.faces, (up[0] <= shares) & (shares <= up[1])):
            if (turn @ face.normal).normalized().y < -0.3 and rules._rings({face}) >= count:
                near[face] = _with_rings(face, count)
        # Two nostrils can have rings of their own too, but those of one row share their points.
        beside = [one for one in near if any(one is not other and near[one] & near[other] for other in near)]
        if not beside:
            return OK
        return Fault(f"{len(beside)} faces have rings of their own there. The rings must go around all of them together", mesh_at(obj, bm, beside))


def _with_rings(face, count: int) -> set:
    """The points of a face and of this many rings around it."""
    verts = set(face.verts)
    for _ in range(count):
        verts |= {vert for one in verts for other in one.link_faces for vert in other.verts}
    return verts


def chin_forward(context, name: str, chin: list[float], forehead: list[float], slack: float = 0.01) -> Result:
    """In the middle of a face, some place between the heights `chin` lies as far forward as the forehead, or further."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        bm.verts.index_update()
        tree, low, high = rules._world_tree(obj, bm)
    height = high.z - low.z
    if height < 1e-6:
        return False, f'"{name}" is flat'
    middle = rules._middle_across(obj, low, high).x

    def fronts(part: list[float]) -> list[float]:
        """How far forward the surface lies at some heights, as a share of the height."""
        spots = (Vector((middle + 0.03 * height * side, low.y - 1, low.z + height * (part[0] + (part[1] - part[0]) * step / 8))) for step in range(9) for side in (-1, 1))
        hits = (tree.ray_cast(spot, Vector((0, 1, 0)))[0] for spot in spots)
        return [-hit.y / height for hit in hits if hit is not None]

    below, above = fronts(chin), fronts(forehead)
    if not below or not above:
        return False, f'"{name}" has no surface there'
    back = median(above) - max(below)
    if back <= slack:
        return OK
    return Fault(f"The chin lies {rules._percent(back)} of the height behind the forehead. It must come as far forward, or further", rules._part_seen(context, name, [-0.15, 0.15], chin, "front"))


BODY_RULES = {
    "sticks_out_both": sticks_out_both,
    "feet_to_front": feet_to_front,
    "tube_whole": tube_whole,
    "rings_round_one": rings_round_one,
    "chin_forward": chin_forward,
}
rules.RULES |= BODY_RULES
