"""Does in Blender what the steps of a lesson tell the learner to press, and compares each step with its picture.

The keys and numbers come from the text of the lesson, so the text itself is what is proven. What a learner does with
the mouse, such as a click on a face, is given by the solution script. The keys run Blender's own operators on the
real object, with its real modifiers: a Mirror modifier with Clipping on holds the points here as it does for the
learner.
"""

import math
import re

import bmesh
import bpy
from mathutils import Vector

import common
import facts
import panels

# "Press S, then X, type 0.8", "Press E, 0.04", "press Shift + D, then Z, type -0.385", "Shift + A, then Cube", and
# "Press I. If … press I once more. Type 0.02".
TYPED = re.compile(
    r"[Pp]ress (?P<key>Shift \+ D|Shift \+ Alt \+ S|[SGREI])(?:, then (?P<axis>[XYZ]))?,? (?:type )?(?P<by>-?\d+(?:\.\d+)?)"
    r"|[Pp]ress I\. .*?\bType (?P<late>\d+(?:\.\d+)?)"
    r"|(?P<cube>Shift \+ A,[^.]*\bCube\b)"
)
MODES = {"vertex": "VERT", "edge": "EDGE", "face": "FACE"}


def press(key, axis, by, **inset):
    """One key with its axis and its number, in Edit Mode or in Object Mode. `inset` are settings in the panel of Inset."""
    if key in ("G", "R", "Shift + D") and axis is None:
        common.fail(f"{key} with the number {by:g} needs an axis")
    along = [by if letter == axis else 0 for letter in "XYZ"]
    if key == "S":
        bpy.ops.transform.resize(value=[by if axis in (None, letter) else 1 for letter in "XYZ"])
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


def cut(lines: int, test):
    """Ctrl + R with the mouse over an edge for which `test` is true, the wheel, a click and a right-click.

    With a window, Blender writes the select mode of before into the tool. It decides which mode is on after the cut:
    one line leaves vertex select on, and more than one, or a cut in face select, turns edge select on.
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
    """

    def __init__(self, lesson: dict, build: dict | None, leave=(), then=None):
        self.steps = {step["id"]: step for step in lesson["steps"]}
        self.build, self.leave, self.then, self.seen, self.rows = build, set(leave), then, [], 0

    def step(self, number: int | str, before=None, after=None, doubled=False, inset=None, shown=None):
        """Runs `before`, the typed keys of the text and `after`, and then compares the shape and the selection.

        `shown` runs after that and before the panel is compared, for a setting that the picture of the model leaves out.

        `doubled` is for a moment in which two faces lie in one place and look like one.
        `inset` are the settings of Inset that the text names.
        """
        step = self.steps[f"s{number}"]
        early = step.get("panel", {}).get("before")
        if self.build and early:
            self.rows += panels.assert_panel(step, step["id"])
        if before:
            before()
        for found in TYPED.finditer(step["text"]):
            if found["cube"]:
                bpy.ops.mesh.primitive_cube_add()
            else:
                key = found["key"] or "I"
                press(key, found["axis"], float(found["by"] or found["late"]), **(inset if inset and key == "I" else {}))
        if after:
            after()
        if self.then:
            self.then(step)
        if self.build:
            self.compare(step, doubled)
            if shown:
                shown()
            self.rows += 0 if early else panels.assert_panel(step, step["id"])
        self.seen.append(number)
        return self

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
        if not same(drawn, set(made), once=not doubled) or len(made) != len(set(made)):
            common.fail(f"{name}: the shape {shape} draws {len(drawn)} faces and Blender has {len(made)}\n  only on the page: {sorted(drawn - set(made))[:4]}\n  only in Blender: {sorted(set(made) - drawn)[:4]}")
        if mode == "edit":
            self.compare_selection(step, obj)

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
            verts = self.build.get("vertexGroups", {}).get(group) or [vert for face in faces for vert in face]
            for part in {"face": faces, "edge": edges, "vertex": [[vert] for vert in verts]}[kind]:
                shown.add(common._face_corners(flat[3 * vert : 3 * vert + 3] for vert in part))
        # What is folded has no area or no length, and nothing of it shows.
        least = {"face": 3, "edge": 2, "vertex": 1}[kind]
        shown = {part for part in shown if len(part) >= least}
        if not same(shown, picked):
            common.fail(f"{name}: the page shows {len(shown)} selected {kind} parts and Blender has {len(picked)}\n  only on the page: {sorted(shown - picked)[:4]}\n  only in Blender: {sorted(picked - shown)[:4]}")

    def line(self) -> str:
        return f"the keys of steps {self.seen}, done in Blender, give the shape and the selection of each picture{f', and the {self.rows} rows of its panels' if self.rows else ''}"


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
