"""Shared by the solution scripts: scene setup, exports, and proof that a lesson works.

Every assert_* function ends the run with exit code 1 and a readable report.
"""

import base64
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

EXTENSION = Path(__file__).resolve().parent.parent / "extension"
if str(EXTENSION) not in sys.path:
    sys.path.insert(0, str(EXTENSION))

from blearn.checker import run_checks, summarize  # noqa: E402


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_lesson(lesson_id: str) -> dict:
    path = repo_root() / "lessons" / f"{lesson_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def fail(message: str):
    print(f"FAILED: {message}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def reset_scene():
    """Start from an empty scene, in Object Mode."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _grouped(kind: str, groups: dict, items) -> dict:
    """The named `items` of a mesh. Every group has some, each once, and each one is part of a face."""
    for name, numbers in groups.items():
        wrong = [number for number in numbers if not 0 <= number < len(items)]
        if wrong or not numbers or len(set(numbers)) != len(numbers):
            fail(f"{kind} group {name} is {numbers}, expected different numbers below {len(items)}")
    return {name: [items[number] for number in numbers] for name, numbers in groups.items()}


def export_build(
    path: Path,
    mesh,
    shapes: dict,
    groups: dict,
    edge_groups: dict | None = None,
    vertex_groups: dict | None = None,
    by_modifier: dict | None = None,
    objects: list | dict | None = None,
    paints: dict | None = None,
    cage: dict | None = None,
    cage_in_front: bool = False,
    smooth: list | None = None,
    clay: list | None = None,
    clay_groups: list | None = None,
    wire: dict | None = None,
    seams: dict | None = None,
    between: dict | None = None,
    images: dict | None = None,
    uvs: dict | None = None,
    rig: dict | None = None,
    weights: dict | None = None,
    clips: dict | None = None,
    apart: list | None = None,
    moved: dict | None = None,
    bends: bool = False,
):
    """Write the build.json that the site draws: the faces of `mesh`, and named shapes and groups.

    `shapes` maps a name to one position for each vertex of `mesh`. `groups` maps a
    name to face numbers. Every face must be in exactly one group.

    `edge_groups` and `vertex_groups` map a name to edge numbers and vertex numbers of
    `mesh`. They may overlap and leave parts out. A name can be used only once among all
    the groups. An edge is written as its two vertices, so the order in which Blender
    keeps the edges doesn't matter. Sort the vertices first, as for the faces.

    `by_modifier` maps the name of a shape to the groups of faces that a modifier makes
    in it, such as the other half behind a Mirror modifier. The site draws them without
    lines and points in Edit Mode. Leave out a shape in which they are mesh, as after
    Apply. Prove each shape with assert_modifier_faces.

    `objects` is for a model of several objects, joined into `mesh`: the names of the groups
    that are one object each, or a dict from the name of an object to its groups. In Object Mode the site then draws the outline around the
    objects a step selects, and not around the whole model. An object shares no vertex with
    faces outside it. Prove what a step selects with `assert_objects_selected`.

    `paints` maps the name of a shape to what its faces look like: a paint from `paint_of`
    for a group of faces, or for `*`, which is every face whose group has none. The site
    draws a face without a paint in its plain gray.

    `cage` maps the name of a shape to the groups of faces that are the mesh itself, where a
    modifier makes a whole new surface of it, as Subdivision Surface does. `by_modifier`
    names that surface for the same shape. The site fills only the surface, and draws the
    cage as lines and points over it in Edit Mode. Prove each shape with assert_cage_faces.
    With `cage_in_front` nothing hides these lines and points, as with the points of a curve.

    `smooth` lists the shapes that are shaded smooth, as after Shade Smooth. `clay` lists those with a mesh so dense
    that its lines would hide the form. `clay_groups` names groups of faces that are so in every shape, such as a
    sculpt under a light mesh. `wire` maps the name of a shape to the groups of faces of objects that show only their
    lines in it, as with Display As on Wire.
    `seams` maps the name of a shape to the edge groups that are marked as a seam in it. The
    site draws them in red in Edit Mode. Prove each shape with `assert_seams`.

    `between` maps the name of a shape to the shapes a blend can go to from there, and each of
    those to the shapes on the way: `{"closed": {"flat": ["half_open"]}}`. A blend moves every
    corner straight, so a part that turns far needs some.

    `images` maps a name to a picture from `picture_of`, and `uvs` maps a name to a UV map: for
    each face of `mesh` the places of its corners, in the order of its vertices, as `uvs_of`
    gives them. A paint of `paint_of` with an image names one of each.

    `rig` is for a model with bones: `object` and `body` are the names of the armature and of the mesh in Object Mode,
    and `bones` lists the groups of faces that are bones. The site draws them in front of all other faces. `roots` maps
    each bone to the ball at its root, and `rootsIn` a shape to those that are another one there. `weights`
    maps the name of a shape to how much each vertex follows the selected bone, which Weight Paint shows.

    `clips` maps a name to an animation, as `animating.clip_of` gives it: `frames` with a shape for each, `keys`, and
    `curves` for the lessons that show the Graph Editor. `apart` lists the shapes of a second scene, such as the exercise,
    which the camera gives room of its own.

    `moved` maps the name of a shape to another one, in which every object has the same form and only stands elsewhere, such as
    stones that fall. The file then holds seven numbers for each object, and not all its points. For the frames of a clip.
    With `bends` an object may change its form too, as cloth does. Then the file has the millimeters from each of its points to the next.
    """
    edge_groups, vertex_groups = edge_groups or {}, vertex_groups or {}
    names = [*groups, *edge_groups, *vertex_groups]
    if len(set(names)) != len(names):
        fail(f"a name is used for more than one group: {sorted(names)}")
    for face in mesh.polygons:
        inside = [name for name, faces in groups.items() if face.index in faces]
        if len(inside) != 1:
            fail(f"face {face.index} at {tuple(face.center)} is in groups {inside}, expected one")

    def from_lowest(corners):
        # Blender may start a face at any corner. The order around the face stays.
        start = corners.index(min(corners))
        return corners[start:] + corners[:start]

    build = {
        "v": 1,
        "faces": [from_lowest(list(face.vertices)) for face in mesh.polygons],
        "groups": {name: sorted(faces) for name, faces in groups.items()},
        # Adding 0.0 turns -0.0 into 0.0.
        "shapes": {
            name: [round(value, 4) + 0.0 for position in positions for value in position]
            for name, positions in shapes.items()
        },
    }
    # A lesson without these keeps the file it had.
    if edge_groups:
        ends = _grouped("edge", edge_groups, [sorted(edge.vertices) for edge in mesh.edges])
        build["edgeGroups"] = {name: sorted(edges) for name, edges in ends.items()}
    if vertex_groups:
        numbers = _grouped("vertex", vertex_groups, range(len(mesh.vertices)))
        build["vertexGroups"] = {name: sorted(verts) for name, verts in numbers.items()}
    for shape, made in (by_modifier or {}).items():
        unknown = sorted(set(made) - set(groups))
        if shape not in shapes or not made or unknown or len(set(made)) != len(made):
            fail(
                f"by_modifier of {shape} is {list(made)}, "
                "expected different groups of faces, for a shape that is exported"
            )
        build.setdefault("byModifier", {})[shape] = sorted(made)
    if objects:
        made = dict(objects) if isinstance(objects, dict) else {name: [name] for name in objects}
        parts = [group for names in made.values() for group in names]
        wrong = [group for group in parts if group not in groups]
        wrong += [name for name, names in made.items() if not names or (name in groups and list(names) != [name])]
        if wrong or len(made) != len(objects) or len(set(parts)) != len(parts):
            fail(f"objects is {objects}, expected different names, and different groups of faces for each")
        owner = {group: name for name, names in made.items() for group in names}
        users = {}
        for name, faces in groups.items():
            for face in faces:
                for vertex in mesh.polygons[face].vertices:
                    users.setdefault(vertex, set()).add(owner.get(name))
        joined = sorted({name for names in users.values() if len(names) > 1 for name in names if name})
        if joined:
            fail(f"objects {joined} share vertices with faces of another group")
        build["objects"] = list(made)
        if several := {name: list(names) for name, names in made.items() if list(names) != [name]}:
            build["objectGroups"] = several
    for shape, names in (cage or {}).items():
        made = build.get("byModifier", {}).get(shape, [])
        unknown = sorted(set(names) - set(groups))
        if shape not in shapes or not names or unknown or len(set(names)) != len(names) or not made or set(names) & set(made):
            fail(
                f"cage of {shape} is {list(names)}, expected different groups of faces, for a shape "
                "that is exported and that has other groups in by_modifier"
            )
        build.setdefault("cage", {})[shape] = sorted(names)
    if cage_in_front:
        if not cage:
            fail("cage_in_front is for a build with a cage")
        build["cageInFront"] = True
    for shape, names in (wire or {}).items():
        if shape not in shapes or not names or set(names) - set(groups):
            fail(f"wire of {shape} is {list(names)}, expected groups of faces, for a shape that is exported")
        build.setdefault("wire", {})[shape] = sorted(names)
    if clay_groups:
        if any(name not in groups for name in clay_groups):
            fail(f"clay_groups is {list(clay_groups)}, expected groups of faces")
        build["clayGroups"] = sorted(clay_groups)
    for key, listed in (("smooth", smooth), ("clay", clay)):
        if listed:
            if any(shape not in shapes for shape in listed) or len(set(listed)) != len(listed):
                fail(f"{key} is {list(listed)}, expected different shapes that are exported")
            build[key] = sorted(listed)
    if rig:
        taken = set(groups) & {rig["object"], rig["body"]}
        if taken or rig["object"] == rig["body"] or not rig["bones"] or set(rig["bones"]) - set(groups):
            fail(f"rig is {rig}, expected two names that no group has, and bones that are groups of faces")
        roots, changed = rig["roots"], rig.get("rootsIn") or {}
        named = {name for own in (roots, *changed.values()) for pair in own.items() for name in pair} | {f"{bone}_tip" for bone in roots}
        if named - set(rig["bones"]) or set(changed) - set(shapes):
            fail(f"roots of the rig names {sorted(named - set(rig['bones']))}, expected bones and their balls, and shapes that are exported")
        build["rig"] = {"object": rig["object"], "body": rig["body"], "bones": sorted(rig["bones"]), "roots": roots, **({"rootsIn": changed} if changed else {})}
    for shape, listed in (weights or {}).items():
        if shape not in shapes or len(listed) != len(mesh.vertices) or not all(0 <= weight <= 1 for weight in listed):
            fail(f"weights of {shape} is not a number from 0 to 1 for each vertex, for a shape that is exported")
        build.setdefault("weights", {})[shape] = [round(weight, 2) + 0.0 for weight in listed]
    if images:
        if len({image["size"] for image in images.values()}) != 1:
            fail(f"the images {sorted(images)} are not all of the same size")
        build["images"] = dict(images)
    for name, places in (uvs or {}).items():
        if [len(face) for face in places] != [len(face.vertices) for face in mesh.polygons]:
            fail(f"the UV map {name} does not have a place for each corner of each face")
        turned = []
        for face, corners in zip(mesh.polygons, places):
            start = list(face.vertices).index(min(face.vertices))  # as `from_lowest` turns the face itself
            turned.append([round(value, 4) + 0.0 for corner in (*corners[start:], *corners[:start]) for value in corner])
        build.setdefault("uvs", {})[name] = turned
    for shape, coats in (paints or {}).items():
        lost = sorted(
            f"{key} {paint[key]}"
            for paint in coats.values()
            for key, known in (("image", images), ("normals", images), ("uv", uvs))
            if isinstance(paint, dict) and key in paint and paint[key] not in (known or {})
        )
        if lost:
            fail(f"paints of {shape} name {', '.join(lost)}, which is not exported")
        unknown = sorted(set(coats) - set(groups) - {"*"})
        wrong = [f"{name}: {problem}" for name, paint in coats.items() if (problem := _paint_problem(paint))]
        if shape not in shapes or not coats or unknown or wrong:
            fail(
                f"paints of {shape} is for {sorted(coats)}, expected paints from paint_of for groups of faces "
                f"or *, for a shape that is exported{'. ' + '; '.join(wrong) if wrong else ''}"
            )
        build.setdefault("paints", {})[shape] = {name: dict(paint) for name, paint in coats.items()}
        _check_paint_boxes(build, shape)
    for shape, names in (seams or {}).items():
        unknown = sorted(set(names) - set(edge_groups))
        if shape not in shapes or not names or unknown or len(set(names)) != len(names):
            fail(f"seams of {shape} is {list(names)}, expected different groups of edges, for a shape that is exported")
        build.setdefault("seams", {})[shape] = sorted(names)
    for start, ways in (between or {}).items():
        for end, stops in ways.items():
            if not stops or set((start, end, *stops)) - set(shapes):
                fail(f"between {start} and {end} is {list(stops)}, expected shapes that are exported")
            build.setdefault("between", {}).setdefault(start, {})[end] = list(stops)
    if apart:
        if not set(apart) < set(shapes) or len(set(apart)) != len(apart):
            fail(f"apart is {apart}, expected some of the shapes that are exported")
        build["apart"] = sorted(apart)
    for name, clip in (clips or {}).items():
        numbers = [frame for frame, _shape in clip["frames"]]
        lost = [shape for _frame, shape in clip["frames"] if shape not in shapes]
        if len(numbers) < 2 or numbers != sorted(set(numbers)) or lost:
            fail(f"clip {name} has the frames {numbers}, the keys {clip['keys']} and lacks the shapes {lost}")
        build.setdefault("clips", {})[name] = clip
    in_faces = {key for face in mesh.polygons for key in face.edge_keys}
    for name, edges in build.get("edgeGroups", {}).items():
        loose = [edge for edge in edges if tuple(edge) not in in_faces]
        if loose:
            fail(f"edge group {name} has edges that no face has: {loose}")
    for name, start in (moved or {}).items():
        if start in moved or build.get("paints", {}).get(name) != build.get("paints", {}).get(start):
            fail(f"{name} is made of {start}, which must be written out and have the same paints")
        build.setdefault("moved", {})[name] = {"from": start, "to": _moves(build, shapes[start], shapes[name], bends)}
        del build["shapes"][name]
        build.get("paints", {}).pop(name, None)
    text = json.dumps(build, sort_keys=True, separators=(",", ":"), allow_nan=False)
    path.write_bytes(f"{text}\n".encode())


def corners_of(build: dict, name: str) -> list[int]:
    """The numbers of the points of an object of a build, in order."""
    own = build.get("objectGroups", {}).get(name, [name])
    return sorted({corner for group in own for face in build["groups"][group] for corner in build["faces"][face]})


def _moves(build: dict, start: list, end: list, bends: bool, exact: float = 2e-3) -> dict:
    """How each object of a build gets from one shape to another: its middle and its turn as a quaternion, or its points when it changes its form."""
    found = {}
    for name in build["objects"]:
        corners = corners_of(build, name)
        before, after = (np.array([points[corner] for corner in corners], dtype=float) for points in (start, end))
        if np.abs(before - after).max() < 5e-4:
            continue
        if bends and np.ptp(after, axis=0).max() < 1e-6:
            found[name] = [round(float(value), 3) + 0.0 for value in after[0]]
            continue
        middle, there = before.mean(axis=0), after.mean(axis=0)
        left, _sizes, right = np.linalg.svd((before - middle).T @ (after - there))
        turn = right.T @ np.diag([1, 1, np.sign(np.linalg.det(right.T @ left.T))]) @ left.T
        off = np.abs((before - middle) @ turn.T + there - after).max()
        if off > exact:
            if not bends:
                fail(f"{name} changes its form by {off * 100:.1f} cm, so it did not only move")
            found[name] = np.diff(np.rint(after * 1000).astype(int), axis=0, prepend=0).reshape(-1).tolist()
            continue
        found[name] = [round(float(value), places) + 0.0 for values, places in ((there, 3), (Matrix(turn.tolist()).to_quaternion(), 4)) for value in values]
    return found


def shorten(path: Path, start: str):
    """Writes build.json again with every shape but `start` as what moves from it, one group of faces at a time.

    So a part that a shape does not have costs one point, and one that is as in `start` costs nothing. It is for a build
    in which most shapes show only a few of many layers. Places are in whole millimeters. No two groups may share points.
    """
    build = json.loads(path.read_text(encoding="utf-8"))
    base = np.array(build["shapes"][start]).reshape(-1, 3)
    apart = {"objects": list(build["groups"]), "groups": build["groups"], "faces": build["faces"]}
    if len({corner for name in build["groups"] for corner in corners_of(apart, name)}) != sum(len(corners_of(apart, name)) for name in build["groups"]):
        fail("two groups share points, so they can't move on their own")
    paints = build.get("paints", {})
    # A shape may leave out the paint of a part that it does not show. `start` then gets it for all.
    every = {group: paint for own in paints.values() for group, paint in own.items()}
    for name in [name for name in build["shapes"] if name != start]:
        if any(every[group] != paint for own in (paints.get(name, {}), paints.get(start, {})) for group, paint in own.items()):
            fail(f"{name} has other paints than {start}")
        build.setdefault("moved", {})[name] = {"from": start, "to": _moves(apart, base, np.array(build["shapes"].pop(name)).reshape(-1, 3), True)}
        paints.pop(name, None)
    if every:
        paints[start] = every
    text = json.dumps(build, sort_keys=True, separators=(",", ":"), allow_nan=False)
    path.write_bytes(re.sub(r"(\d)\.0(?=[,\]])", r"\1", text).encode() + b"\n")


def shape_of(build: dict, name: str) -> list[float]:
    """The points of a shape of a build.json one after another, also when `moved` holds it, as `expandMoved` in the site makes them."""
    if name in build["shapes"]:
        return build["shapes"][name]
    move = build["moved"][name]
    flat = np.array(build["shapes"][move["from"]], dtype=float).reshape(-1, 3)
    for obj, place in move["to"].items():
        corners = corners_of(build, obj)
        if len(place) == 7:
            own = flat[corners]
            flat[corners] = (own - own.mean(axis=0)) @ np.array(Quaternion(place[3:]).to_matrix()).T + place[:3]
        else:
            flat[corners] = place if len(place) == 3 else np.array(place).reshape(-1, 3).cumsum(axis=0) / 1000
    return flat.reshape(-1).tolist()


def linear_of(code: str) -> tuple:
    """The color that Blender keeps for a Hex code, with an alpha of 1."""
    channels = [int(code[start : start + 2], 16) / 255 for start in (1, 3, 5)]
    return (*(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels), 1.0)


def hex_of(color) -> str:
    """The Hex code that Blender's color picker shows for a color it keeps."""
    channels = [12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055 for value in color[:3]]
    return "#" + "".join(f"{round(min(1, max(0, value)) * 255):02X}" for value in channels)


PAINT_NUMBERS = ("metallic", "roughness")
PAINT_KEYS = {
    None: {"color", "normals", "uv", *PAINT_NUMBERS},
    "noise": {"pattern", "scale", "box", "ramp", *PAINT_NUMBERS},
    "wave": {"pattern", "scale", "box", "ramp", "distortion", "along", *PAINT_NUMBERS},
    "image": {"image", "uv", "normals", *PAINT_NUMBERS},
}


def uvs_of(mesh, layer: str | None = None) -> list:
    """The place of each corner of each face in a UV map of a mesh: the active one, or the one named `layer`."""
    data = (mesh.uv_layers[layer] if layer else mesh.uv_layers.active).data
    return [[tuple(data[loop].uv) for loop in face.loop_indices] for face in mesh.polygons]


def pixels_of(image) -> np.ndarray:
    """The pixels of an image in Blender as rows from the bottom up, each with red, green and blue from 0 to 255."""
    width, height = image.size
    values = np.empty(width * height * image.channels, dtype=np.float32)
    image.pixels.foreach_get(values)
    return np.rint(np.clip(values.reshape(height, width, image.channels)[:, :, :3], 0, 1) * 255).astype(np.uint8)


def picture_of(pixels: np.ndarray, size: int = 64, runs: bool = False) -> dict:
    """A picture as the site draws it: made smaller to `size` pixels each way, with at most 256 colors.

    `pixels` is what `pixels_of` gives, and square. A pixel of the small one is the mean of those it stands for.
    With `runs` it says how often a color comes in a row. For a drawing with flat colors that is far shorter than a byte for each
    pixel, and for a photo it is longer.
    """
    large = len(pixels)
    if pixels.shape != (large, large, 3) or large % size:
        fail(f"a picture of {pixels.shape} can't be made into one of {size} pixels each way")
    step = large // size
    small = pixels.reshape(size, step, size, step, 3).mean(axis=(1, 3))
    # Coarser colors until a byte can name them all. The eye does not see it on a small picture.
    for coarse in (1, 2, 4, 6, 8, 12, 16, 24, 32, 52):
        colors, numbers = np.unique(
            np.clip(np.rint(small / coarse) * coarse, 0, 255).astype(np.uint8).reshape(-1, 3), axis=0, return_inverse=True
        )
        if len(colors) <= 256:
            break
    written = {"size": size, "colors": ["#" + "".join(f"{value:02X}" for value in color) for color in colors]}
    numbers = numbers.reshape(-1).astype(np.uint8)
    if not runs:
        return {**written, "pixels": base64.b64encode(numbers.tobytes()).decode()}
    starts = np.concatenate([[0], np.flatnonzero(np.diff(numbers.astype(int))) + 1, [len(numbers)]])
    pairs = bytearray()
    for start, end in zip(starts[:-1].tolist(), starts[1:].tolist()):
        for first in range(start, end, 256):
            pairs += bytes((int(numbers[start]), min(end - first, 256) - 1))
    return {**written, "runs": base64.b64encode(bytes(pairs)).decode()}


def colors_of(pixels: np.ndarray) -> list[str]:
    """What the rule image_on_color knows a picture by: the mean colors of its 4 by 4 parts."""
    parts = pixels.reshape(4, len(pixels) // 4, 4, len(pixels) // 4, 3).mean(axis=(1, 3)).reshape(-1, 3)
    return ["#" + "".join(f"{round(value):02X}" for value in color) for color in parts]


def write_png(path: Path, pixels: np.ndarray, few: bool = False) -> bool:
    """Write a picture as a PNG file, unless the file there has the same pixels already. Returns whether it wrote it.

    The file has nothing but the picture, so it does not say on which computer or when it was made. With `few`, for a
    drawing of at most 256 colors, it has a list of them and one byte for each pixel, which makes it much smaller.
    """
    height, width, _channels = pixels.shape
    colors = b""
    if few:
        listed, numbers = np.unique(pixels.reshape(-1, 3), axis=0, return_inverse=True)
        if len(listed) > 256:
            fail(f"{path.name} has {len(listed)} colors, and a list has room for 256")
        colors, pixels = listed.tobytes(), numbers.astype(np.uint8).reshape(height, width, 1)
    lines = b"".join(b"\0" + row.tobytes() for row in pixels[::-1])  # a PNG starts at the top

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    if path.exists():
        old, at, packed, header = path.read_bytes(), 8, b"", b""
        while at < len(old):
            length = struct.unpack(">I", old[at : at + 4])[0]
            kind, data = old[at + 4 : at + 8], old[at + 8 : at + 8 + length]
            packed, header = packed + data * (kind == b"IDAT"), data if kind == b"IHDR" else header
            at += length + 12
        if header[:8] == struct.pack(">II", width, height) and zlib.decompress(packed) == lines and colors in old:
            return False
    header = struct.pack(">IIBBBBB", width, height, 8, 3 if few else 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + (chunk(b"PLTE", colors) if few else b"") + chunk(b"IDAT", zlib.compress(lines, 9)) + chunk(b"IEND", b""))
    return True


def _paint_problem(paint) -> str | None:
    """Why the site could not draw a paint, or None. The same rules as `paintProblem` of the sync."""

    def is_number(value, low=float("-inf"), high=float("inf")):
        return not isinstance(value, bool) and isinstance(value, (int, float)) and low <= value <= high

    def is_hex(value):
        return isinstance(value, str) and re.fullmatch(r"#[0-9A-F]{6}", value) is not None

    if not isinstance(paint, dict):
        return "it is not a paint"
    pattern = "image" if "image" in paint else paint.get("pattern")
    if pattern not in PAINT_KEYS:
        return f"the site can't draw the pattern {pattern!r}"
    unknown = sorted(set(paint) - PAINT_KEYS[pattern])
    if unknown:
        return f"the site can't draw {', '.join(unknown)}"
    for name in PAINT_NUMBERS:
        if not is_number(paint.get(name), 0, 1):
            return f"{name} is {paint.get(name)!r}, expected a number from 0 to 1"
    if "normals" in paint and not (isinstance(paint["normals"], str) and paint["normals"]):
        return "it needs the name of the picture of its normals"
    if pattern is None and ("normals" in paint) != ("uv" in paint):
        return "it needs normals and uv together"
    if pattern == "image":
        return None if all(isinstance(paint.get(key), str) and paint[key] for key in ("image", "uv")) else "it needs the names of its image and of its uv"
    if pattern is None:
        return None if is_hex(paint.get("color")) else f"color is {paint.get('color')!r}, expected a Hex code such as #7A7D82"
    if not is_number(paint.get("scale")):
        return "it needs a scale"
    box = paint.get("box")
    if not isinstance(box, list) or len(box) != 6 or not all(map(is_number, box)) or min(box[3:]) <= 0:
        return f"box is {box!r}, expected the lowest corner and the size of what the pattern lies on"
    if "ramp" in paint:
        ramp = paint["ramp"]
        if (
            not isinstance(ramp, list)
            or len(ramp) != 2
            or not all(isinstance(stop, list) and len(stop) == 2 and is_number(stop[0], 0, 1) and is_hex(stop[1]) for stop in ramp)
            or ramp[0][0] > ramp[1][0]
        ):
            return f"ramp is {ramp!r}, expected 2 stops from left to right"
    if pattern == "wave" and (not is_number(paint.get("distortion")) or paint.get("along") not in ("x", "y", "z")):
        return "a wave needs a distortion, and along: x, y or z"
    return None


def _check_paint_boxes(build: dict, shape: str):
    """The box of every pattern must go around the faces that wear it, or the pattern is taken from a wrong place."""
    flat, coats = build["shapes"][shape], build["paints"][shape]
    for name, paint in coats.items():
        if "box" not in paint:
            continue
        low, size = paint["box"][:3], paint["box"][3:]
        for group, faces in build["groups"].items():
            if name != group and (name != "*" or group in coats):
                continue
            for vertex in {vertex for face in faces for vertex in build["faces"][face]}:
                at = flat[3 * vertex : 3 * vertex + 3]
                if any(not start - 1e-3 <= value <= start + length + 1e-3 for value, start, length in zip(at, low, size)):
                    fail(
                        f"the paint of {name} in {shape} has the box {paint['box']}, and {group} has a corner outside it "
                        f"at {at}. The box and the shape have to be in the same coordinates: see `local` of paint_of"
                    )


def _settings(node) -> dict:
    """Every value of a node that changes what it does: its inputs without a wire, and its own menus and switches."""
    every_node = {prop.identifier for prop in bpy.types.ShaderNode.bl_rna.properties}
    found = {}
    for prop in node.bl_rna.properties:
        if prop.identifier not in every_node and prop.type in ("BOOLEAN", "INT", "FLOAT", "ENUM", "STRING"):
            value = getattr(node, prop.identifier)
            found[prop.identifier] = value if isinstance(value, (bool, int, float, str)) else tuple(value)
    for socket in node.inputs:
        if socket.is_linked:
            found[socket.name] = "a wire"
        elif hasattr(socket, "default_value"):
            value = socket.default_value
            found[socket.name] = (
                round(value, 5) if isinstance(value, (int, float)) else tuple(round(part, 5) for part in value)
            )
    return found


def _changed(node, free: tuple) -> list:
    """The settings of a node that are not as on a new node of its kind, apart from the `free` ones."""
    scratch = bpy.data.node_groups.new("Blearn paint", "ShaderNodeTree")
    try:
        fresh = _settings(scratch.nodes.new(node.bl_idname))
    finally:
        bpy.data.node_groups.remove(scratch)
    return sorted(name for name, value in _settings(node).items() if name not in free and fresh.get(name) != value)


def _wire_into(socket, what: str):
    """The node and the output that a socket gets its value from, through its one wire."""
    wires = socket.links
    if len(wires) != 1 or wires[0].is_muted or wires[0].from_node.mute:
        fail(f"{what} has a wire into {socket.name} on {socket.node.bl_label} that is switched off")
    return wires[0].from_node, wires[0].from_socket.name


def _texture_box(obj, what: str, local: bool) -> list:
    """Where a texture without a wire into Vector lies on an object: the lowest corner of its box and its size.

    Blender lays such a texture across the box around the mesh, from 0 to 1 on each side.
    The box has to be in the coordinates of the shapes that wear the paint. Most are in those of
    the world. `local` is for a shape in the object's own.
    """
    matrix = Matrix.Identity(4) if local else obj.matrix_world
    askew = [matrix[row][column] for row in range(3) for column in range(3) if row != column]
    if any(abs(value) > 1e-6 for value in askew) or min(matrix[axis][axis] for axis in range(3)) <= 0:
        fail(f"{obj.name} is turned or mirrored, so the site can't say where a texture of {what} lies on it")
    if not obj.data.use_auto_texspace:
        fail(f"{obj.name} has a texture space of its own, which the site can't draw")
    corners = [matrix @ Vector(corner) for corner in obj.bound_box]
    low = [min(corner[axis] for corner in corners) for axis in range(3)]
    size = [max(corner[axis] for corner in corners) - low[axis] for axis in range(3)]
    if min(size) <= 1e-6:
        fail(f"{obj.name} is flat, so a texture has no box to lie in")
    return [round(value, 4) + 0.0 for value in (*low, *size)]


def paint_of(material, obj=None, local: bool = False, image: str | None = None, uv: str | None = None, normals: str | None = None) -> dict:
    """What a material looks like, in the form the site can draw.

    That is Metallic and Roughness of its Principled BSDF with either Base Color, or the
    texture that is wired to Base Color: a Noise Texture from its Color, or a Wave Texture
    with bands, each straight or through a Color Ramp with two stops. A texture needs `obj`,
    the object that has the material, because the pattern lies across that object. With `local`
    it lies there in the object's own coordinates, for a shape that is exported in those.

    An Image Texture lies on the UV map of `obj`. `image` and `uv` are what the build calls its
    picture and that map: see `images` and `uvs` of export_build.

    A Normal Map with an Image Texture may be wired to Normal, if the color is one color or a picture.
    `normals` is what the build calls that picture. It lies on `uv` too.

    Read from the node tree, so the picture on the site is the material that the steps make. It
    ends the run when the material has anything the site would not show: another node, a wire
    to another socket, or a setting it does not know that is not as on a new node.
    """
    what = f'the material "{material.name}"'
    output = material.node_tree.get_output_node("ALL")
    wires = [found for found in output.inputs["Surface"].links if not found.is_muted] if output else []
    if not wires:
        fail(f"{what} has no wire to Surface on a Material Output, so there is nothing to draw")
    shader = wires[0].from_node
    if shader.bl_idname != "ShaderNodeBsdfPrincipled":
        fail(f"{what} uses {shader.bl_label}, and the site can only draw Principled BSDF")
    if shader.mute:
        fail(f"{what} has its Principled BSDF switched off")

    def unchanged(node, free):
        changed = _changed(node, free)
        if changed:
            fail(f"{what} changes {', '.join(changed)} on {node.bl_label}, which the site can't draw")

    tilt = shader.inputs["Normal"].is_linked
    unchanged(shader, ("Base Color", "Metallic", "Roughness", *(("Normal",) if tilt else ())))
    wired = [name for name in ("Metallic", "Roughness") if shader.inputs[name].is_linked]
    if wired:
        fail(f"{what} has a wire into {', '.join(wired)}, which the site can't draw")
    finish = {name: round(shader.inputs[name.capitalize()].default_value, 4) + 0.0 for name in PAINT_NUMBERS}
    base = shader.inputs["Base Color"]
    if tilt:
        if obj is None or not obj.data.uv_layers or not normals or not uv:
            fail(f"{what} has a normal map, so paint_of needs an object with a UV map, and names for the picture and the map")
        node, _output = _wire_into(shader.inputs["Normal"], what)
        if node.bl_idname != "ShaderNodeNormalMap":
            fail(f"{what} gets its Normal from {node.bl_label}, and the site can only draw a Normal Map")
        unchanged(node, ("Color",))
        picture, output = _wire_into(node.inputs["Color"], what)
        if picture.bl_idname != "ShaderNodeTexImage" or output != "Color":
            fail(f"{what} has a Normal Map that gets {output} from {picture.bl_label}, and the site needs the Color of an Image Texture")
        unchanged(picture, ())
        if picture.image is None or picture.image.colorspace_settings.name != "Non-Color":
            fail(f"{what} has no image in the Image Texture of its Normal Map, or one that is not set to Non-Color")
        finish = {"normals": normals, "uv": uv, **finish}
    if not base.is_linked:
        return {"color": hex_of(base.default_value), **finish}

    paint = {}
    node, output = _wire_into(base, what)
    if node.bl_idname == "ShaderNodeValToRGB":
        ramp = node.color_ramp
        stops = [(round(stop.position, 4) + 0.0, hex_of(stop.color), stop.color[3]) for stop in ramp.elements]
        plain = (ramp.interpolation, ramp.color_mode) == ("LINEAR", "RGB") and all(alpha == 1 for *_stop, alpha in stops)
        if output != "Color" or len(stops) != 2 or not plain:
            fail(
                f"{what} has a Color Ramp that the site can't draw. It draws the Color of one with "
                f"two solid stops, Linear and RGB, and this one gives {output} from {stops}, "
                f"{ramp.interpolation} and {ramp.color_mode}"
            )
        paint["ramp"] = [[position, color] for position, color, _alpha in stops]
        node, output = _wire_into(node.inputs["Factor"], what)
    if node.bl_idname == "ShaderNodeTexImage":
        if output != "Color" or paint:
            fail(f"{what} takes {output} from the Image Texture{' through a Color Ramp' if paint else ''}, and the site can only draw its Color")
        unchanged(node, ())
        if node.image is None or node.image.colorspace_settings.name != "sRGB":
            fail(f"{what} has no image in its Image Texture, or one that is not a picture of colors")
        if obj is None or not obj.data.uv_layers or not image or not uv:
            fail(f"{what} has an image, so paint_of needs an object with a UV map, and names for the image and the map")
        return {**finish, "image": image, "uv": uv}
    if tilt:
        fail(f"{what} has a normal map and {node.bl_label}, and the site draws a normal map only with one color or a picture")
    if node.bl_idname == "ShaderNodeTexNoise":
        # Color and Factor differ: Factor is the first of the three clouds that Color is made of.
        if output != "Color":
            fail(f"{what} takes {output} from the Noise Texture, and the site can only draw its Color")
        unchanged(node, ("Scale",))
        paint.update(pattern="noise", scale=round(node.inputs["Scale"].default_value, 4) + 0.0)
    elif node.bl_idname == "ShaderNodeTexWave":
        unchanged(node, ("Scale", "Distortion", "bands_direction"))
        if node.bands_direction not in ("X", "Y", "Z"):
            fail(f"{what} has a Wave Texture with {node.bands_direction} bands, and the site draws X, Y or Z")
        paint.update(
            pattern="wave",
            scale=round(node.inputs["Scale"].default_value, 4) + 0.0,
            distortion=round(node.inputs["Distortion"].default_value, 4) + 0.0,
            along=node.bands_direction.lower(),
        )
    else:
        fail(f"{what} gets its color from {node.bl_label}, which the site can't draw")
    if obj is None:
        fail(f"{what} has a texture, so paint_of needs the object it is on")
    return {**paint, "box": _texture_box(obj, what, local), **finish}


def _face_corners(positions) -> tuple:
    """The corners of a face in a form that doesn't depend on where the face starts.

    Each place counts once: beside a folded part, such as a bevel, a face has several there.
    """
    return tuple(sorted({tuple(round(value, 4) + 0.0 for value in at) for at in positions}))


def assert_shape_matches(build: dict, shape: str, mesh) -> int:
    """The faces of a shape that have an area must be exactly the faces of `mesh`. Returns how many."""
    flat = build["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    drawn = []
    for face in build["faces"]:
        first, *rest = (points[index] for index in face)
        area = sum(
            ((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector((0, 0, 0))
        ).length / 2
        if area > 1e-8:
            drawn.append(_face_corners(points[index] for index in face))
    expected = [
        _face_corners(mesh.vertices[index].co for index in face.vertices)
        for face in mesh.polygons
    ]
    if sorted(drawn) != sorted(expected):
        extra, missing = set(drawn) - set(expected), set(expected) - set(drawn)
        fail(
            f"shape {shape} draws {len(drawn)} faces and Blender builds {len(expected)}\n"
            f"  only in the shape: {sorted(extra)}\n  only in Blender: {sorted(missing)}"
        )
    return len(drawn)


def _drawn_faces(build: dict, shape: str, numbers) -> set:
    """The corners of each of these faces that has an area in the shape."""
    flat = build["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    found = set()
    for number in numbers:
        first, *rest = (points[index] for index in build["faces"][number])
        normal = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector((0, 0, 0)))
        if normal.length / 2 > 1e-8:
            found.add(_face_corners(points[index] for index in build["faces"][number]))
    return found


def assert_modifier_faces(build: dict, shape: str, obj) -> int:
    """What the build says a modifier makes in a shape must be what `obj`'s modifiers add. Returns how many faces.

    `obj` has the shape. The faces that Blender shows of it and that are not in its
    own mesh are the ones its modifiers make. They are compared by position, with the
    faces of the shape's groups in `byModifier` that have an area. A shape without an
    entry must show the mesh as it is, as an object without modifiers does.
    """
    if obj.data.is_editmode:
        fail(f"{obj.name} is in Edit Mode, so its mesh is not up to date")
    shown = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    own, made = (
        {_face_corners(mesh.vertices[index].co for index in face.vertices) for face in mesh.polygons}
        for mesh in (obj.data, shown)
    )
    bpy.data.meshes.remove(shown)
    made -= own
    names = build.get("byModifier", {}).get(shape, [])
    said = _drawn_faces(build, shape, [face for name in names for face in build["groups"][name]])
    if said != made:
        fail(
            f"byModifier is not what the modifiers make on {shape}\n"
            f"  only in the build: {sorted(said - made)}\n"
            f"  only made in Blender: {sorted(made - said)}"
        )
    return len(said)


def assert_cage_faces(build: dict, shape: str, obj) -> int:
    """What the build says is a cage in a shape must be the mesh of `obj`, with none of its faces left showing.

    `obj` has the shape. A cage is the mesh under a modifier that makes a whole new surface
    of it: Blender shows that surface, and not one face of the mesh as it is. The faces of
    the shape's groups in `cage` that have an area are compared by position with the faces
    of the mesh. A shape without an entry must be one whose mesh still shows, at least in
    part. Returns how many faces the cage has.
    """
    if obj.data.is_editmode:
        fail(f"{obj.name} is in Edit Mode, so its mesh is not up to date")
    shown = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    own, seen = (
        {_face_corners(mesh.vertices[index].co for index in face.vertices) for face in mesh.polygons}
        for mesh in (obj.data, shown)
    )
    bpy.data.meshes.remove(shown)
    names = build.get("cage", {}).get(shape, [])
    said = _drawn_faces(build, shape, [face for name in names for face in build["groups"][name]])
    if not names:
        if own and not own & seen:
            fail(f"no face of the mesh shows on {shape}, so its faces are a cage, and the build does not say so")
        return 0
    if own & seen:
        fail(f"cage of {shape}: {len(own & seen)} faces of the mesh still show, so it is no cage")
    if said != own:
        fail(
            f"cage is not the mesh of {shape}\n"
            f"  only in the build: {sorted(said - own)}\n"
            f"  only in Blender: {sorted(own - said)}"
        )
    return len(said)


def assert_group_selected(build: dict, name: str, shape: str, mesh) -> int:
    """A group must be exactly what is selected in `mesh`, which has the shape. Returns how many parts.

    Select in `mesh` the way the lesson says, with Blender's own operators, and leave Edit
    Mode before this. Parts are compared by position, so the meshes may order them differently.

    Prove each group on a shape where its parts are unfolded. Where a part is folded, two
    edges can lie in one place, and there the wrong one of the two would pass. A group that
    is selected before a bevel has to be proved on the folded shape too, because only that
    one has the edge the learner clicks. Edges folded to a point are left out.
    """
    if mesh.is_editmode:
        fail(f"{mesh.name} is in Edit Mode, so what is selected in it is not up to date")
    flat = build["shapes"][shape]
    points = [flat[start : start + 3] for start in range(0, len(flat), 3)]
    if name in build["groups"]:
        parts = [build["faces"][face] for face in build["groups"][name]]
        items = mesh.polygons
    elif name in build.get("edgeGroups", {}):
        parts, items = build["edgeGroups"][name], mesh.edges
    elif name in build.get("vertexGroups", {}):
        parts = [[vertex] for vertex in build["vertexGroups"][name]]
        items = mesh.vertices
    else:
        fail(f"there is no group {name}")

    # In a shape where a part is folded, two edges or vertices may lie in one place.
    grouped = {_face_corners(points[vertex] for vertex in part) for part in parts}
    if name in build.get("edgeGroups", {}):
        grouped = {ends for ends in grouped if len(ends) == 2}
    if not grouped:
        fail(f"group {name} is folded away on {shape}, so there is nothing to select")
    selected = {
        # Edges and faces know their vertices. A vertex has only itself.
        _face_corners(
            mesh.vertices[vertex].co for vertex in getattr(item, "vertices", [item.index])
        )
        for item in items
        if item.select
    }
    if grouped != selected:
        fail(
            f"group {name} is not what is selected on {shape}\n"
            f"  only in the group: {sorted(grouped - selected)}\n"
            f"  only selected in Blender: {sorted(selected - grouped)}"
        )
    return len(grouped)


def assert_seams(build: dict, shape: str, mesh) -> int:
    """The red edges of a shape must be exactly the seams of `mesh`, which has the shape. Returns how many.

    Compared by position: where the export split the mesh along a seam, two edges lie in one place.
    """
    flat = build["shapes"][shape]
    points = [flat[start : start + 3] for start in range(0, len(flat), 3)]
    names = build.get("seams", {}).get(shape, [])
    said = {_face_corners(points[vertex] for vertex in edge) for name in names for edge in build["edgeGroups"][name]}
    marked = {_face_corners(mesh.vertices[vertex].co for vertex in edge.vertices) for edge in mesh.edges if edge.use_seam}
    if said != marked:
        fail(
            f"the seams of {shape} are not the ones in Blender\n"
            f"  only in the build: {sorted(said - marked)}\n  only in Blender: {sorted(marked - said)}"
        )
    return len(said)


def assert_objects_selected(shown: dict, names: dict, what: str = "it") -> str:
    """A step or an action must select exactly the objects that are selected in Blender now.

    `shown` is the step or action of the lesson, with `select` and maybe `active`. `names`
    maps each object of the build to the name of its Blender object. One that is not in the
    scene, because it was deleted or not added yet, is not selected. `active` is the active
    object only while that is selected: Blender draws the lighter outline only then.
    Returns a summary line.
    """
    scene = bpy.context.view_layer.objects
    selected = [group for group, name in names.items() if name in scene and scene[name].select_get()]
    active = next((group for group in selected if scene[names[group]] == scene.active), None)
    wanted = (sorted(shown.get("select", [])), shown.get("active"))
    if wanted != (sorted(selected), active):
        fail(
            f"{what} selects {wanted[0]} with {wanted[1]} active, "
            f"and in Blender {sorted(selected)} are selected with {active} active"
        )
    return f"{what} selects what is selected in Blender: {sorted(selected)}, active {active}"


def outliner_rows(folded=()) -> list[dict]:
    """The lines of the Outliner for the scene as it is now, as a step's `outliner` has them.

    Blender puts the collections inside a collection first and then its objects by name, with
    the children of an object under it. A collection without its tick shows no objects. Which
    lines are folded belongs to the window, so `folded` names those collections.
    """
    layer = bpy.context.view_layer
    rows = [{"name": bpy.context.scene.collection.name, "kind": "scene", "depth": 0}]

    def add_objects(objects, depth):
        for obj in sorted(objects, key=lambda obj: obj.name.casefold()):
            row = {"name": obj.name, "kind": obj.type.lower(), "depth": depth}
            if obj.select_get():
                row["selected"] = True
                if obj == layer.objects.active:
                    row["active"] = True
            if obj.hide_get():
                row["hidden"] = "eye"
            rows.append(row)
            add_objects(obj.children, depth + 1)

    def add_collections(line, depth):
        for child in line.children:
            row = {"name": child.collection.name, "kind": "collection", "depth": depth}
            rows.append(row)
            if child.exclude or child.hide_viewport:
                row["hidden"] = "tick" if child.exclude else "eye"
            if child.collection.name in folded:
                row["folded"] = True
                continue
            add_collections(child, depth + 1)
            if not child.exclude:
                add_objects([obj for obj in child.collection.objects if obj.parent is None], depth + 1)

    add_collections(layer.layer_collection, 1)
    add_objects([obj for obj in bpy.context.scene.collection.objects if obj.parent is None], 1)
    return rows


def assert_outliner(step: dict, what: str = "it") -> int:
    """A step with an `outliner` must show the lines that Blender has now. Returns how many there are."""
    said = step.get("outliner")
    if said is None:
        return 0
    found = outliner_rows([row["name"] for row in said if row.get("folded")])
    plain = [{key: value for key, value in row.items() if key != "point"} for row in said]
    if plain != found:
        wrong = next((pair for pair in zip(plain, found) if pair[0] != pair[1]), None)
        fail(f"the Outliner of {what} has {len(plain)} lines and Blender has {len(found)}. The first that differs: {wrong}")
    return len(found)


SOCKET_TYPES = {"RGBA": "color", "VALUE": "value", "VECTOR": "vector", "SHADER": "shader"}
SOCKET_TYPES |= {"GEOMETRY": "geometry", "ROTATION": "rotation", "BOOLEAN": "boolean", "INT": "integer", "OBJECT": "object", "STRING": "text"}
# What the outline of a dot says in the Geometry Node Editor. A circle can be either.
SOCKET_SHAPES = {"LINE": "bar", "DIAMOND": "diamond"}


def _names_of(sockets) -> dict:
    """The sockets of a node that show, by name. Mix Shader has Shader twice, and the second one gets a blank more, which nobody sees."""
    found = {}
    for socket in sockets:
        if socket.enabled:
            name = socket.name
            while name in found:
                name += "\u00a0"
            found[name] = socket
    return found


def _node_row(node, row: dict) -> dict:
    """A row of a node as it is in Blender now. `row` says which one: its name and side, or the stops of a ramp."""
    if "stops" in row:
        stops = [[round(stop.position, 4), hex_of(stop.color)] for stop in node.color_ramp.elements]
        return {"name": row["name"], "stops": stops}
    if "side" not in row:
        if row["name"] != "Color Space":
            fail(f"no way is known to read the setting {row['name']} of {node.bl_label}")
        return {"name": row["name"], "value": node.image.colorspace_settings.name}
    sockets = node.outputs if row["side"] == "out" else node.inputs
    socket = _names_of(sockets).get(row["name"])
    if socket is None:
        fail(f"{node.bl_label} has no {row['name']} on the side {row['side']}")
    found = {"name": row["name"], "side": row["side"], "type": SOCKET_TYPES[socket.type]}
    if row["side"] == "in" and not socket.is_linked:
        if socket.type == "VALUE":
            found["value"] = f"{socket.default_value:.3f}"
        elif socket.type == "RGBA":
            found["color"] = hex_of(socket.default_value)
    return found


def _geometry_row(node, row: dict) -> dict:
    """The same for a node of a Geometry Nodes modifier. `bare` says that Blender shows no name beside a value."""
    from panels import number_text

    if "side" not in row:
        setting = next((prop.identifier for prop in node.bl_rna.properties if prop.name == row["name"] and prop.type == "ENUM"), None)
        if setting is None:
            fail(f"{node.bl_label} has no setting {row['name']}")
        return {"name": row["name"], "value": next(item.name for item in node.bl_rna.properties[setting].enum_items if item.identifier == getattr(node, setting)), "bare": True}
    sides = {side: next((one for one in sockets if one.enabled and one.name == row["name"]), None) for side, sockets in (("in", node.inputs), ("out", node.outputs))}
    # Join Geometry and Realize Instances have both dots of Geometry on one row.
    shared = node.bl_idname in ("GeometryNodeJoinGeometry", "GeometryNodeRealizeInstances") and row["name"] == "Geometry"
    socket = sides["out" if row["side"] == "out" else "in"]
    if socket is None or shared != (row["side"] == "both"):
        fail(f"{node.bl_label} has no {row['name']} on the side {row['side']}")
    found = {"name": socket.name, "side": row["side"], "type": SOCKET_TYPES[socket.type]}
    if socket.display_shape in SOCKET_SHAPES:
        found["shape"] = SOCKET_SHAPES[socket.display_shape]
    if row["side"] == "out" and socket.inferred_structure_type == "FIELD":
        found["field"] = True
    if row["side"] != "out" and socket.is_multi_input:
        found["many"] = True
    if row["side"] == "in" and not socket.is_linked and hasattr(socket, "default_value"):
        value, prop = socket.default_value, socket.bl_rna.properties["default_value"]
        if socket.type in ("OBJECT", "STRING"):
            found |= {"value": getattr(value, "name", value), "bare": True} if value else {}
        elif socket.type in ("VECTOR", "ROTATION"):
            found["numbers"] = [number_text(prop, one) for one in value]
        elif not socket.hide_value:
            found["value"] = number_text(prop, value)
    return found


TINTS = {"GEOMETRY": "geometry", "INPUT": "input", "CONVERTER": "converter"}


def geometry_nodes_of(obj, shown: list[dict]) -> dict:
    """The nodes of the last Geometry Nodes modifier of an object as a step's `nodes` has them. See `nodes_of`.

    A node has here its name in the file, because two of one kind can be there, and its title is what Blender writes on it.
    """
    modifier = [one for one in obj.modifiers if one.type == "NODES"][-1]
    tree = modifier.node_group
    tree.interface_update(bpy.context)
    bpy.context.view_layer.update()
    if sorted(node.name for node in tree.nodes) != sorted(node["name"] for node in shown):
        fail(f"{tree.name} has the nodes {sorted(node.name for node in tree.nodes)}, and the picture {[node['name'] for node in shown]}")
    nodes = []
    for plan in shown:
        node = tree.nodes[plan["name"]]
        made = {"name": node.name, "at": plan["at"], "rows": [_geometry_row(node, row) for row in plan["rows"]]}
        if node.bl_label != node.name:
            made["title"] = node.bl_label
        if node.color_tag in TINTS:
            made["tint"] = TINTS[node.color_tag]
        dots = [one for one in (*node.inputs, *node.outputs) if one.enabled and one.name]
        if len(dots) > sum({"both": 2}.get(row.get("side"), 1) for row in plan["rows"] if "side" in row):
            made["more"] = True
        nodes.append(made)
    wires = [[one.from_node.name, one.from_socket.name, one.to_node.name, one.to_socket.name] for one in tree.links]
    return {"path": [obj.name, modifier.name, tree.name], "nodes": nodes, "wires": sorted(wires)}


def nodes_of(material, shown: list[dict]) -> dict:
    """The nodes of a material as a step's `nodes` has them.

    `shown` has for each node its `name`, where it is drawn (`at`) and which rows the picture
    shows. The names, the values, the wires and whether there is more come from Blender. An
    Image Texture has the name of its picture as its title, and a group that of its nodes.
    """
    tree = material.node_tree
    found = {node.bl_label: node for node in tree.nodes}
    if len(found) != len(tree.nodes) or sorted(found) != sorted(node["name"] for node in shown):
        fail(f"{material.name} has the nodes {sorted(node.bl_label for node in tree.nodes)}, and the picture {[node['name'] for node in shown]}")
    nodes = []
    for plan in shown:
        node = found[plan["name"]]
        made = {"name": plan["name"], "at": plan["at"], "rows": [_node_row(node, row) for row in plan["rows"]]}
        if getattr(node, "image", None):
            made["title"] = node.image.name
        elif node.bl_idname == "ShaderNodeGroup":
            made["title"] = node.node_tree.name
        sockets = [("in", one.name) for one in node.inputs if one.enabled] + [("out", one.name) for one in node.outputs if one.enabled]
        if len(sockets) > sum("side" in row for row in plan["rows"]):
            made["more"] = True
        nodes.append(made)
    names = {socket: name for node in tree.nodes for sockets in (node.inputs, node.outputs) for name, socket in _names_of(sockets).items()}
    wires = [[one.from_node.bl_label, names[one.from_socket], one.to_node.bl_label, names[one.to_socket]] for one in tree.links]
    return {"nodes": nodes, "wires": sorted(wires)}


def assert_nodes(step: dict, material, what: str = "it") -> int:
    """A step with `nodes` must show the nodes that the material has now. Returns how many there are.

    For the Geometry Node Editor, `material` is the object with the modifier.

    Which stop of a ramp is chosen can't be read from Blender, so that and the ring are not compared.
    """
    said = step.get("nodes")
    if said is None:
        return 0
    geometry = isinstance(material, bpy.types.Object)
    found = (geometry_nodes_of if geometry else nodes_of)(material, said["nodes"])
    if said.get("path") != found.get("path"):
        fail(f"{what} shows the nodes of {said.get('path')}, and in Blender they are in {found.get('path')}")
    active = (bpy.data.node_groups[found["path"][2]] if geometry else material.node_tree).nodes.active
    plain = []
    for node in said["nodes"]:
        if node.get("selected") and (active is None or (active.name if geometry else active.bl_label) != node["name"]):
            fail(f"{what} shows {node['name']} as the active node, and in Blender that is {active and active.bl_label}")
        rows = [{key: value for key, value in row.items() if key != "chosen"} for row in node["rows"]]
        plain.append({**{key: value for key, value in node.items() if key != "selected"}, "rows": rows})
    for mine, theirs in zip(plain, found["nodes"]):
        if mine != theirs:
            fail(f"{what} shows the node\n  {mine}\nand Blender has\n  {theirs}")
    if sorted(said["wires"]) != found["wires"]:
        fail(f"{what} shows the wires\n  {sorted(said['wires'])}\nand Blender has\n  {found['wires']}")
    return len(plain)


def _flags(bm, matrix) -> list[set]:
    """What is selected in a bmesh: its corners, edges and faces, each by position."""
    return [
        {_face_corners(matrix @ vert.co for vert in getattr(item, "verts", [item])) for item in items if item.select}
        for items in (bm.verts, bm.edges, bm.faces)
    ]


def _angles(points) -> list[float]:
    """The angle at each corner of a face, in degrees."""
    count = len(points)
    return [math.degrees((points[i - 1] - points[i]).angle(points[(i + 1) % count] - points[i])) for i in range(count)]


def assert_uv(build: dict, step: dict, obj, what: str = "it", chosen=None) -> int:
    """A step with `uv` must show the UV map, the selection and the picture that Blender's UV Editor has now.

    `obj` is the edited object, or the selected one in Object Mode. Returns how many faces the map shows.
    `chosen` is the picture that the step chooses by hand, in place of the one that the editor opens.

    The page draws the faces that are not selected too. Blender does so only while UV Sync Selection is on, as in a new
    file. A script can't read which picture the editor opens by itself, or the colors of UV Stretch. So this compares
    what they come from: the active Image Texture node, and the angles of the faces.
    """
    said = step.get("uv")
    if said is None:
        return 0
    editing = obj.mode == "EDIT"
    if step["mode"] != ("edit" if editing else "object"):
        fail(f"{what} is in {step['mode']} mode, and in Blender {obj.name} is in {obj.mode}")
    tools = bpy.context.scene.tool_settings
    if editing and not tools.use_uv_select_sync:
        fail(f"{what} shows the UV Editor, which leaves out what is not selected while UV Sync Selection is off")
    # What is on the corners of a mesh in Edit Mode can only be read from a copy.
    obj.update_from_editmode()
    mesh, matrix = obj.data.copy(), obj.matrix_world

    # The picture. In Edit Mode the editor opens the one of the active node, and in Object Mode it keeps what it has.
    nodes = obj.active_material.node_tree.nodes if obj.active_material else []
    # `show_texture` stays on the last texture node that was active, also while another kind of node is.
    image = next((node.image for node in nodes if node.type == "TEX_IMAGE" and node.show_texture), None)
    image = chosen or image
    name = said.get("image")
    if name is None and editing and image is not None:
        fail(f"{what} has no picture in the UV Editor, and Blender opens {image.name} there")
    if name is not None:
        shown = build["images"][name]
        if image is None or picture_of(pixels_of(image), shown["size"]) != shown:
            fail(f"{what} has the picture {name} in the UV Editor, and the active node has {image and image.name}")

    if ("map" in said) != bool(mesh.uv_layers):
        fail(f"{what} shows {'a' if 'map' in said else 'no'} UV map, and {obj.name} has {len(mesh.uv_layers)}")
    flat = build["shapes"][step["model"]]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]

    if "map" in said:
        layer = mesh.uv_layers.active.data
        theirs = {
            _face_corners(matrix @ mesh.vertices[vertex].co for vertex in face.vertices): {
                _face_corners([matrix @ mesh.vertices[mesh.loops[loop].vertex_index].co]): Vector(layer[loop].uv) for loop in face.loop_indices
            }
            for face in mesh.polygons
        }
        numbers = _object_faces(build, step)
        mine = {_face_corners(points[vertex] for vertex in build["faces"][number]): number for number in numbers}
        mine = {corners: number for corners, number in mine.items() if len(corners) > 2}  # what is folded away does not show
        if set(mine) != set(theirs):
            fail(f"{what} shows a UV map of {len(mine)} faces that are not the {len(theirs)} of {obj.name}")
        for corners, number in mine.items():
            places = build["uvs"][said["map"]][number]
            for vertex, place in zip(build["faces"][number], zip(places[::2], places[1::2])):
                at = theirs[corners][_face_corners([points[vertex]])]
                if (Vector(place) - at).length > 2e-3:
                    fail(f"{what} has a corner of the face {corners} at {place} on the UV map, and Blender has it at {tuple(at)}")
        if said.get("stretch"):
            for face in mesh.polygons:
                solid = _angles([matrix @ mesh.vertices[vertex].co for vertex in face.vertices])
                laid = _angles([layer[loop].uv for loop in face.loop_indices])
                if max(abs(a - b) for a, b in zip(solid, laid)) > 1:
                    fail(f"{what} says that nothing is stretched, and face {face.index} has the angles {laid} for {solid}")
    if editing:
        _assert_uv_selection(build, step, mesh, matrix, points, what)
    count = len(mesh.polygons) if "map" in said else 0
    bpy.data.meshes.remove(mesh)
    return count


def _object_faces(build: dict, step: dict) -> list[int]:
    """The faces of a build that are the edited object, or in Object Mode the selected ones. All of them for a build of one object."""
    names = [step["active"]] if step["mode"] == "edit" and "active" in step else step.get("select", [])
    if not build.get("objects") or (step["mode"] == "edit" and "active" not in step):
        return list(range(len(build["faces"])))
    groups = [group for name in names for group in build.get("objectGroups", {}).get(name, [name])]
    return [face for group in groups for face in build["groups"][group]]


def _assert_uv_selection(build: dict, step: dict, mesh, matrix, points: list, what: str):
    """The groups that a step selects, once Blender has them as the selection, must select what is selected in `mesh`."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.select_mode = {mode for mode, on in zip(("VERT", "EDGE", "FACE"), bpy.context.scene.tool_settings.mesh_select_mode) if on}
    found = _flags(bm, matrix)
    wanted = set()
    for name in step.get("select", []):
        if name in build["groups"]:
            wanted |= {_face_corners(points[vertex] for vertex in build["faces"][face]) for face in build["groups"][name]}
        elif name in build.get("edgeGroups", {}):
            wanted |= {_face_corners(points[vertex] for vertex in edge) for edge in build["edgeGroups"][name]}
        else:
            wanted |= {_face_corners([points[vertex]]) for vertex in build["vertexGroups"][name]}
    for items in (bm.faces, bm.edges, bm.verts):
        for item in items:
            item.select = False
    for items in (bm.verts, bm.edges, bm.faces):
        for item in items:
            if _face_corners(matrix @ vert.co for vert in getattr(item, "verts", [item])) in wanted:
                item.select_set(True)
    bm.select_flush_mode()
    mine = _flags(bm, matrix)
    bm.free()
    if mine != found:
        fail(f"{what} selects {step.get('select', [])}, which is {[len(part) for part in mine]} corners, edges and faces, and Blender has {[len(part) for part in found]}")


def _selected(mesh) -> list[int]:
    """How many vertices, edges and faces are selected."""
    return [
        sum(item.select for item in items) for items in (mesh.vertices, mesh.edges, mesh.polygons)
    ]


def save_starter(path: Path, objects: list):
    """Write a .blend holding only the given objects and the data they use.

    Nothing is selected in their meshes, as the first Edit Mode step shows. The file has
    no scene, so the extension appends the objects from it. Writing it as a library
    also leaves no .blend1 backup behind.
    """
    for obj in (obj for obj in objects if obj.type == "MESH"):
        for items in (obj.data.vertices, obj.data.edges, obj.data.polygons):
            items.foreach_set("select", [False] * len(items))
        if any(_selected(obj.data)):
            fail(f"{obj.name} has selected vertices, edges or faces: {_selected(obj.data)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    # An action that nothing plays is not part of any object.
    bpy.data.libraries.write(str(path), {*objects, *bpy.data.actions}, compress=True)


def keep_if_same(path: Path, old: bytes | None) -> bool:
    """Put the old starter file back when the new one holds the same objects.

    Blender writes different bytes on every run, which would make the extension
    zip look out of date after a run that changed nothing. An old file that this
    Blender can't read, because a newer one saved it, counts as different.
    """
    if old is None:
        return False
    new = path.read_bytes()
    described = _describe_starter(path)
    path.write_bytes(old)
    try:
        same = _describe_starter(path) == described
    except (OSError, AttributeError, KeyError) as error:
        print(f"Can't read the old {path.name}, so it is replaced: {error}")
        same = False
    if not same:
        path.write_bytes(new)
    return same


def _describe_starter(path: Path) -> list:
    """The names, shapes, selection and materials in a starter file, in a form that can be compared.

    Leaves out everything that depends on the Blender version, such as the order
    in which it stores the points and faces.
    """
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
        target.actions = source.actions
        names_in_file = list(source.objects)
        material_names = list(source.materials)
        action_names = list(source.actions)

    def rounded(values):
        # Adding 0.0 turns -0.0 into 0.0.
        return tuple(round(value, 5) + 0.0 for value in values)

    def described_face(mesh, face):
        corners = sorted(rounded(mesh.vertices[index].co) for index in face.vertices)
        return corners, rounded(face.normal), face.material_index

    def described_material(material):
        inputs = material.node_tree.nodes["Principled BSDF"].inputs
        return (
            rounded(material.diffuse_color),
            rounded(inputs["Base Color"].default_value),
            rounded([inputs["Roughness"].default_value]),
        )

    def described_binding(obj):
        """What an armature does with a mesh: its modifiers, and how much each point follows each bone."""
        names = [group.name for group in obj.vertex_groups]
        weights = sorted((rounded(vert.co), sorted((names[entry.group], round(entry.weight, 4)) for entry in vert.groups)) for vert in obj.data.vertices) if names else []
        # Blender may add a number to the name of an object that it loads. The name in the file has none.
        parent = next((name for name, other in zip(names_in_file, target.objects) if other == obj.parent), None) if obj.parent else None
        return [(modifier.type, modifier.name) for modifier in obj.modifiers], parent, obj.parent_bone, weights

    def described_curves(bags):
        return [
            (curve.data_path, curve.array_index, [(rounded((*key.co, *key.handle_left, *key.handle_right)), key.interpolation, key.handle_left_type, key.handle_right_type) for key in curve.keyframe_points])
            for bag in bags
            if bag
            for curve in bag.fcurves
        ]

    def described_keyframes(obj):
        data = obj.animation_data
        if not (data and data.action and data.action_slot):
            return []
        return described_curves(strip.channelbag(data.action_slot) for layer in data.action.layers for strip in layer.strips)

    def described_clip(action):
        """An action that nothing plays has its keyframes too."""
        return described_curves(bag for layer in action.layers for strip in layer.strips for bag in strip.channelbags)

    def described_other(obj):
        """A light, a camera or an armature."""
        data = obj.data
        if obj.type == "ARMATURE":
            bones = [(bone.name, bone.parent.name if bone.parent else None, rounded((*bone.head_local, *bone.tail_local)), bone.use_deform) for bone in data.bones]
            bound = [(bone.name, limit.type, getattr(limit, "subtarget", "")) for bone in obj.pose.bones for limit in bone.constraints]
            return [bones, bound, obj.show_in_front, data.show_names, [bone.name for bone in obj.pose.bones if bone.select]]
        if obj.type == "CAMERA":
            return [rounded([data.lens, data.sensor_width, data.clip_end, data.dof.aperture_fstop]), data.type, data.dof.use_dof]
        return [data.type, rounded([data.energy, getattr(data, "size", 0), data.temperature]), rounded(data.color), data.use_temperature]

    objects = [
        (name, [rounded(row) for row in obj.matrix_basis], described_other(obj), described_keyframes(obj))
        if obj.type != "MESH"
        else (
            name,
            [rounded(row) for row in obj.matrix_basis],
            sorted(rounded(vert.co) for vert in obj.data.vertices),
            sorted(described_face(obj.data, face) for face in obj.data.polygons),
            _selected(obj.data),
            [described_material(material) for material in obj.data.materials],
            described_binding(obj),
            described_keyframes(obj),
        )
        for name, obj in zip(names_in_file, target.objects, strict=True)
    ]
    return [material_names, action_names, [described_clip(action) for action in target.actions], objects]


def lesson_models(lesson: dict) -> set[str]:
    """Every shape with hotspots: those of the steps and the goal, and those a hotspot says it is on."""
    named = {model for hotspot in lesson["hotspots"] for model in hotspot.get("models", [])}
    return {lesson["goal"]["model"], *(step["model"] for step in lesson["steps"]), *named}


def assert_select_modes(lesson: dict) -> str:
    """Every step and action in Edit Mode must show the select mode that Blender is in there. Returns a summary line.

    Starts as a new file does and presses 1, 2 and 3 where the lesson says so. A step's `key` or an
    action's `keys` name them. For a lesson in which nothing else changes the select mode.
    """
    numbers = {"1": "VERT", "2": "EDGE", "3": "FACE"}
    modes = {"vertex": (True, False, False), "edge": (False, True, False), "face": (False, False, True)}

    def follow(what, moments):
        reset_scene()
        mesh = bpy.data.meshes.new("Modes")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        obj = bpy.data.objects.new("Modes", mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        seen, mode, select_mode = 0, "object", None
        for where, keys, shown in moments:
            for key in keys:
                if key in numbers:
                    bpy.ops.mesh.select_mode(type=numbers[key])
            mode, select_mode = shown.get("mode", mode), shown.get("selectMode", select_mode)
            found = tuple(bpy.context.tool_settings.mesh_select_mode)
            if mode == "edit" and modes.get(select_mode) != found:
                fail(f"{what} {where} shows {select_mode} select, and Blender is in {found}")
            seen += mode == "edit"
        bpy.ops.object.mode_set(mode="OBJECT")
        return seen

    seen = follow("step", [(step["id"], re.split(r", ", step.get("key", "")), step) for step in lesson["steps"]])
    for hotspot in lesson["hotspots"]:
        seen += follow(hotspot["id"], [(f"action {i}", action.get("keys", []), action) for i, action in enumerate(hotspot.get("make", []), 1)])
    return f"the select mode is Blender's in {seen} steps and actions"


def assert_checks(lesson: dict, expect_failed: list[str]) -> list[dict]:
    """Run the lesson's checks. Exactly the rules in `expect_failed` must fail."""
    results = run_checks(bpy.context, lesson)
    failed = [result["rule"] for result in results if not result["ok"]]
    if sorted(failed) != sorted(expect_failed):
        passed, total = summarize(results)
        lines = [f"{passed}/{total} checks passed, expected to fail: {expect_failed or 'none'}"]
        for result in results:
            mark = "ok  " if result["ok"] else "FAIL"
            lines.append(f"  {mark} {result['rule']}: {result['detail'] or result['label']}")
        fail("\n".join(lines))
    return results


def assert_only_failure(lesson: dict, what: str, rule: str, detail: str) -> str:
    """The scene must fail exactly `rule`, with exactly `detail`. Returns a summary line."""
    results = assert_checks(lesson, expect_failed=[rule])
    found = next(result["detail"] for result in results if result["rule"] == rule)
    if found != detail:
        fail(f'{what} says "{found}", expected "{detail}"')
    passed, total = summarize(results)
    return f"{what}: {passed}/{total} checks pass, {rule} fails ({detail})"


def assert_hotspots_on_surface(lesson: dict, model: str, obj, max_distance: float = 0.05) -> int:
    """Check the hotspots that claim `model`, the shape that `obj` has. Returns how many.

    Each one and its extra pick points must sit on `obj`, or markers float and clicks miss.
    """
    # A hotspot that names no models belongs to the finished one.
    default = [lesson["goal"]["model"]]
    hotspots = [h for h in lesson["hotspots"] if model in h.get("models", default)]
    to_world = obj.matrix_world
    to_local = to_world.inverted()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    problems = []
    for hotspot in hotspots:
        for at in [hotspot["at"], *hotspot.get("also", [])]:
            point = Vector(at)
            found, nearest, _normal, _index = evaluated.closest_point_on_mesh(to_local @ point)
            distance = (to_world @ nearest - point).length if found else float("inf")
            if distance > max_distance:
                problems.append(f"  {hotspot['id']} at {at} is {distance:.3f} m away")
    if problems:
        fail(f"hotspots further than {max_distance} m from the surface of {model}:\n" + "\n".join(problems))
    return len(hotspots)
