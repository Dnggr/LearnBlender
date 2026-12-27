"""Does in Blender what the steps of a lesson tell the learner to press, and compares each step with its picture.

The keys and numbers come from the text of the lesson, so the text itself is what is proven. What a learner does with
the mouse, such as a click on a face, is given by the solution script. The keys run Blender's own operators on the
real object, with its real modifiers: a Mirror modifier with Clipping on holds the points here as it does for the
learner.
"""

import json
import math
import re

import bmesh
import bpy
from mathutils import Vector

import common
import facts
import panels

# "Press S, then X, type 0.8", "Press S, X, 0.8", "Press E, 0.04", "press Shift + D, then Z, type -0.385", "Shift + A, then Cube", and
# "Press I. If … press I once more. Type 0.02".
TYPED = re.compile(
    r"[Pp]ress (?P<key>Shift \+ D|Shift \+ Alt \+ S|[SGREI])(?:, (?:then )?(?P<axis>Shift \+ Z|[XYZ]))?,? (?:type )?(?P<by>-?\d+(?:\.\d+)?)"
    r"|[Pp]ress I\. .*?\bType (?P<late>\d+(?:\.\d+)?)"
    r"|(?P<cube>Shift \+ A,[^.]*\bCube\b)"
)
# The keys without a number, for a lesson that says each of them: "Press Tab for Edit Mode", "press Tab, then A",
# "Press 3 on the number row", "Hold Ctrl and press 2", "Press F2, type Urn" and "Press Ctrl + B again and type 0.05".
PLAIN = re.compile(
    r"Hold Ctrl and press (?P<level>[0-5])\b"
    r"|[Pp]ress F2, type (?P<name>[A-Z][A-Za-z ]*?) and press Enter"
    r"|[Pp]ress Ctrl \+ B(?: again)?(?:,| and) type (?P<bevel>\d+(?:\.\d+)?)"
    r"|[Pp]ress (?P<plain>Tab|Ctrl \+ Z|Alt \+ A|Shift \+ N|A|J|[123])\b(?! \+)(?:, then (?P<then>[A123])\b)?"
)
# "No dots? Press 1." and "If one border runs around both, press I": only for a learner to whom that happened.
ONLY_IF = re.compile(r"(?<=\?) [A-Z][^.?]*(?:\.|$)|(?:^|(?<=[.?] ))If [^.]*\.")
MODES = {"vertex": "VERT", "edge": "EDGE", "face": "FACE"}


def press(key, axis, by, **inset):
    """One key with its axis and its number, in Edit Mode or in Object Mode. `inset` are settings in the panel of Inset."""
    if key in ("G", "R", "Shift + D") and axis is None:
        common.fail(f"{key} with the number {by:g} needs an axis")
    along = [by if letter == axis else 0 for letter in "XYZ"]
    if key == "S":
        # Shift + Z is the lock that leaves the height alone.
        bpy.ops.transform.resize(value=[by, by, 1] if axis == "Shift + Z" else [by if axis in (None, letter) else 1 for letter in "XYZ"])
    elif key == "G":
        bpy.ops.transform.translate(value=along)
    elif key == "R":
        # As when it is typed, a positive number turns an axis by the right-hand rule.
        bpy.ops.transform.rotate(value=math.radians(by), orient_axis=axis)
    elif key == "I":
        bpy.ops.mesh.inset(thickness=by, **inset)
    elif key == "Shift + Alt + S":
        bpy.ops.transform.tosphere(value=by)
    elif key == "Shift + D" and bpy.context.mode == "OBJECT":
        bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={"value": along})
    elif key == "Shift + D":
        bpy.ops.mesh.duplicate_move(TRANSFORM_OT_translate={"value": along})
    elif key == "E":
        if axis is None:
            bm = bmesh.from_edit_mesh(bpy.context.object.data)
            along = sum((face.normal * face.calc_area() for face in bm.faces if face.select), Vector()).normalized() * by
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": along})


def press_plain(found, **bevel):
    """One match of PLAIN. `bevel` are settings of Bevel, such as the number of its segments."""
    if found["level"]:
        bpy.ops.object.subdivision_set(level=int(found["level"]), relative=False)
    elif found["name"]:
        bpy.context.object.name = found["name"]
    elif found["bevel"]:
        bpy.ops.mesh.bevel(offset=float(found["bevel"]), affect="EDGES", **bevel)
    for key in (found["plain"], found["then"]):
        if key == "Tab":
            bpy.ops.object.mode_set(mode="EDIT", toggle=True)
        elif key == "Ctrl + Z":
            bpy.ops.ed.undo()
        elif key == "Shift + N":
            bpy.ops.mesh.normals_make_consistent(inside=False)
        elif key == "J":
            bpy.ops.mesh.vert_connect_path()
        elif key in ("A", "Alt + A"):
            bpy.ops.mesh.select_all(action="SELECT" if key == "A" else "DESELECT")
        elif key:
            bpy.ops.mesh.select_mode(type=list(MODES.values())[int(key) - 1])


def choose(test, kind="face"):
    """A click, and more with Shift: the faces, edges or points for which `test` is true. It gets the BMesh part."""
    mesh = bpy.context.object.data
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(mesh)
    found = [part for part in {"face": bm.faces, "edge": bm.edges, "vertex": bm.verts}[kind] if test(part)]
    if not found or not bpy.context.tool_settings.mesh_select_mode[["vertex", "edge", "face"].index(kind)]:
        common.fail(f"a click finds no {kind} in this select mode")
    for part in found:
        part.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(mesh)
    return len(found)


def click_at(kind: str, *places):
    """A click on the face, edge or point whose middle is at the first of `places`, and Shift + Click on the others."""

    def middle(part):
        corners = getattr(part, "verts", [part])
        return sum((corner.co for corner in corners), Vector()) / len(corners)

    def click():
        found = choose(lambda part: any((middle(part) - Vector(place)).length < 1e-4 for place in places), kind)
        if found != len(places):
            common.fail(f"a click on {len(places)} places selects {found} parts of the kind {kind}")

    return click


def cut(lines: int, test):
    """Ctrl + R with the mouse over an edge for which `test` is true, the wheel, a click and a right-click.

    One line leaves vertex select on. More than one, or a cut in face select, turns edge select on. With a window that
    lasts only as long as the lines slide when the cut started in vertex select: the click that ends the slide goes back
    to vertex select. Without a window Blender leaves that out, so the script of such a lesson presses 1 after this.
    """
    mesh = bpy.context.object.data
    bm = bmesh.from_edit_mesh(mesh)
    bm.edges.index_update()
    edge = next(edge.index for edge in bm.edges if test(edge))
    with facts.in_viewport():
        bpy.ops.mesh.loopcut_slide(
            MESH_OT_loopcut={"number_cuts": lines, "object_index": 0, "edge_index": edge, "mesh_select_mode_init": tuple(bpy.context.tool_settings.mesh_select_mode)},
            TRANSFORM_OT_edge_slide={"value": 0},
        )


class Replay:
    """`leave` names objects and groups of faces that are not part of what is built, such as the sculpt or the ladder.

    Without a `build` nothing is compared. Then `then` gets each step when it is done, to take its shape from Blender.
    With `plain` the text also gives the keys without a number, such as Tab, 3 and A. `objects` then maps the objects
    of the build to their names in Blender, and what is selected in Object Mode is compared too. `shape` compares the
    shape in another way: it gets the build, the name of the shape and the object. That is for a model with a cage.
    `near` is how far a corner may be off, for a build that is rounded to save room.
    """

    def __init__(self, lesson: dict, build: dict | None, leave=(), then=None, plain=False, objects=None, shape=None, near=0.0003):
        self.steps = {step["id"]: step for step in lesson["steps"]}
        self.build, self.leave, self.then, self.seen, self.rows = build, set(leave), then, [], 0
        self.plain, self.objects, self.shape, self.near = plain, objects, shape, near
        if plain:
            # Without a window Blender keeps nothing for Ctrl + Z by itself.
            bpy.ops.ed.undo_push(message="Before")

    def step(self, number: int | str, before=None, after=None, doubled=False, inset=None, shown=None, bevel=None):
        """Runs `before`, the typed keys of the text and `after`, and then compares the shape and the selection.

        `shown` runs after that and before the panel is compared, for a setting that the picture of the model leaves out.

        `doubled` is for a moment in which two faces lie in one place and look like one.
        `inset` are the settings of Inset that the text names, and `bevel` those of Bevel.
        """
        step = self.steps[f"s{number}"]
        early = step.get("panel", {}).get("before")
        if self.build and early:
            self.rows += panels.assert_panel(step, step["id"])
        if before:
            before()
        text = ONLY_IF.sub("", step["text"]) if self.plain else step["text"]
        pressed = [*TYPED.finditer(text), *(PLAIN.finditer(text) if self.plain else ())]
        for found in sorted(pressed, key=lambda found: found.start()):
            if found.re is PLAIN:
                here = bpy.context.object.name
                press_plain(found, **(bevel or {}))
                if self.objects:
                    self.objects = {part: found["name"] if found["name"] and name == here else name for part, name in self.objects.items()}
            elif found["cube"]:
                bpy.ops.mesh.primitive_cube_add()
            else:
                key = found["key"] or "I"
                press(key, found["axis"], float(found["by"] or found["late"]), **(inset if inset and key == "I" else {}))
        if after:
            after()
        if self.plain and (before or pressed or after):
            bpy.ops.ed.undo_push(message=step["id"])
        if self.then:
            self.then(step)
        if self.build:
            self.compare(step, doubled)
            if shown:
                shown()
            self.rows += 0 if early else panels.assert_panel(step, step["id"])
        self.seen.append(number)
        return self

    def says(self, number: int, pattern: str) -> float:
        """The number in the text of a step for which `pattern` has a group, such as one typed into a panel."""
        found = re.search(pattern, self.steps[f"s{number}"]["text"])
        if not found:
            common.fail(f"step {number} does not say {pattern}")
        return float(found[1])

    def object_mode(self):
        """Tab, at the end."""
        bpy.ops.object.mode_set(mode="OBJECT")
        return self

    def compare(self, step, doubled=False):
        name, shape = step["id"], step["model"]
        obj = bpy.context.object
        mode = {"OBJECT": "object", "EDIT_MESH": "edit", "SCULPT": "sculpt"}[bpy.context.mode]
        if mode != step["mode"]:
            common.fail(f"{name} shows {step['mode']} mode, and Blender is in {mode} mode")
        if mode == "edit":
            obj.update_from_editmode()
        self.shape(self.build, shape, obj) if self.shape else self.compare_shape(name, shape, doubled)
        if mode == "edit":
            self.compare_selection(step, obj)
        elif self.objects:
            common.assert_objects_selected(step, self.objects, name)

    def compare_shape(self, name, shape, doubled):
        made, points = [], set()
        graph = bpy.context.evaluated_depsgraph_get()
        for other in bpy.context.scene.objects:
            if other.type != "MESH" or other.hide_get() or other.name in self.leave:
                continue
            mesh = other.evaluated_get(graph).to_mesh()
            points |= {tuple(other.matrix_world @ vert.co) for vert in mesh.vertices}
            made += [common._face_corners(other.matrix_world @ mesh.vertices[vert].co for vert in face.vertices) for face in mesh.polygons]
        numbers = [face for group, faces in self.build["groups"].items() if group not in self.leave for face in faces]
        drawn = common._drawn_faces(self.build, shape, numbers)
        if not made and drawn:
            # A circle has no faces. The page draws it as a band of some millimeters.
            made = [part for part in drawn if all(min((Vector(corner) - Vector(point)).length for point in points) < 0.005 for corner in part)]
        made = made if not doubled else list(set(made))
        if not same(drawn, set(made), self.near, once=not doubled) or len(made) != len(set(made)):
            common.fail(f"{name}: the shape {shape} draws {len(drawn)} faces and Blender has {len(made)}\n  only on the page: {sorted(drawn - set(made))[:4]}\n  only in Blender: {sorted(set(made) - drawn)[:4]}")

    def compare_selection(self, step, obj):
        name, kind = step["id"], step["selectMode"]
        if tuple(bpy.context.tool_settings.mesh_select_mode) != tuple(kind == other for other in MODES):
            common.fail(f"{name} shows {kind} select, and Blender is in {tuple(bpy.context.tool_settings.mesh_select_mode)}")
        bm = bmesh.from_edit_mesh(obj.data)
        parts = {"face": bm.faces, "edge": bm.edges, "vertex": bm.verts}[kind]
        # A modifier that only moves the points, such as Shrinkwrap with On Cage, shows them at their new place.
        moved = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().vertices
        if len(moved) != len(bm.verts):
            moved = bm.verts
            moved.ensure_lookup_table()
        picked = {common._face_corners(obj.matrix_world @ moved[vert.index].co for vert in getattr(part, "verts", [part])) for part in parts if part.select}
        flat = self.build["shapes"][step["model"]]
        shown = set()
        for group in step.get("select", []):
            faces = [self.build["faces"][face] for face in self.build["groups"].get(group, [])]
            edges = self.build.get("edgeGroups", {}).get(group) or [pair for face in faces for pair in zip(face, face[1:] + face[:1])]
            verts = self.build.get("vertexGroups", {}).get(group) or [vert for part in faces or edges for vert in part]
            for part in {"face": faces, "edge": edges, "vertex": [[vert] for vert in verts]}[kind]:
                shown.add(common._face_corners(flat[3 * vert : 3 * vert + 3] for vert in part))
        # What is folded has no area or no length, and nothing of it shows.
        least = {"face": 3, "edge": 2, "vertex": 1}[kind]
        shown = {part for part in shown if len(part) >= least}
        if not same(shown, picked, self.near):
            common.fail(f"{name}: the page shows {len(shown)} selected {kind} parts and Blender has {len(picked)}\n  only on the page: {sorted(shown - picked)[:4]}\n  only in Blender: {sorted(picked - shown)[:4]}")

    def all_after(self, first: int):
        """Every step after `first` must have been done, in order."""
        wanted = list(range(first + 1, len(self.steps) + 1))
        if self.seen != wanted:
            common.fail(f"the replay did steps {self.seen}, and the lesson has {wanted}")
        return self

    def line(self) -> str:
        return f"the keys of steps {self.seen}, done in Blender, give the shape and the selection of each picture{f', and the {self.rows} rows of its panels' if self.rows else ''}"


def from_starter(lesson: dict, **options) -> Replay:
    """A replay of a lesson of level 2 that starts with its starter file in Blender's own new file, as after step 2."""
    file = common.repo_root() / "lessons" / "assets" / lesson["id"] / "build.json"
    facts.load_starter(lesson)
    return Replay(lesson, json.loads(file.read_text()), plain=True, **options)


def same(one: set, other: set, near=0.0003, once=True) -> bool:
    """Whether two sets of parts are the same, but for the last decimal. Without `once`, two of one side may be one of the other."""
    def beside(part, there):
        # The last decimal can also change the order of the corners.
        return len(there) == len(part) and all(any(max(abs(a - b) for a, b in zip(p, q)) <= near for q in there) for p in part)

    only, left = sorted(one - other), sorted(other - one)
    if not once:
        return all(any(beside(part, there) for there in there_all) for part, there_all in [(part, other) for part in only] + [(part, one) for part in left])
    for part in only:
        match = next((there for there in left if beside(part, there)), None)
        if match is None:
            return False
        left.remove(match)
    return not left
