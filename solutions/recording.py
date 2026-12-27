"""Does the steps of a lesson in Blender once, and keeps what Blender shows after each of them as a shape for the site.

So the picture of a step is always what its text makes: the numbers come from the text with `says`, and the keys run
Blender's own operators. `step` compares what the text of the lesson does not give by itself, which is the mode, the
selection and the rows of the panels. An object can have another mesh after a step, such as one with more loops. Each
such mesh is a layer. A layer that a shape does not have is folded to a point in the middle of its object. But where
the later mesh is the earlier one with more loops, the loops are folded onto its edges, and no second layer is needed.
"""

import re
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

import common
import facts
import panels

MODES = {"OBJECT": "object", "EDIT_MESH": "edit"}


class _Layer:
    def __init__(self, owner, faces, looks, kind):
        self.owner, self.faces, self.looks, self.kind = owner, faces, looks, kind
        self.places = {}  # the shape to the places of the points
        self.base = None  # where the points are without the modifiers, in the axes of the object


class Recorder:
    """`names` maps each object of the page to its name in Blender. `digits` is how exact a place is, in digits after the point.

    `rest_digits` is the same for the place where a missing part is folded. With 0 a build with many layers is smaller.
    """

    def __init__(self, lesson: dict, names: dict, digits=3, rest_digits=1):
        self.steps = {step["id"]: step for step in lesson["steps"]}
        self.names, self.digits, self.rest_digits = names, digits, rest_digits
        self.layers, self.shapes, self.done, self.rows = [], {}, [], 0
        self.picked, self.wire, self.cage, self.made, self.paints = {}, {}, {}, {}, {}
        self.shown = {}  # the shape to the layers in it

    def says(self, name: str, *patterns: str) -> list[float]:
        """The numbers in the text of a step for which the patterns have a group."""
        text = self.steps[name]["text"]
        found = [re.search(pattern, text) for pattern in patterns]
        if not all(found):
            common.fail(f"{name} does not say {[pattern for pattern, one in zip(patterns, found) if not one]}")
        return [float(one[1]) for one in found]

    def number(self, name: str, pattern: str) -> float:
        return self.says(name, pattern)[0]

    def step(self, *names: str, again: bool = False):
        """The scene is now as these steps say. With `again` a shape that is there already must be the same once more."""
        for name in names:
            step = self.steps[name]
            mode = MODES[bpy.context.mode]
            if step["mode"] != mode:
                common.fail(f"{name} shows {step['mode']} mode, and Blender is in {bpy.context.mode}")
            self.keep(step["model"])
            if mode == "edit":
                self._select(step)
            else:
                common.assert_objects_selected(step, self.names, name)
            self.rows += panels.assert_panel(step, name)
            self.done.append(name)
        return self

    def skip(self, name: str):
        """A step that has nothing to compare, such as the first one, whose picture is the starter that comes later."""
        self.done.append(name)
        return self

    def keep(self, shape: str):
        """What Blender shows now is this shape. Kept a second time, it must be the same."""
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        there = {}
        for part, name in self.names.items():
            obj = bpy.context.scene.objects.get(name)
            if obj is None or obj.hide_get() or obj.type not in ("MESH", "CURVE"):
                continue
            editing = obj.mode == "EDIT"
            if editing:
                obj.update_from_editmode()
            over = editing and any(modifier.show_viewport and modifier.show_in_editmode for modifier in obj.modifiers)
            surface = obj.evaluated_get(graph).to_mesh() if not editing or over else obj.data
            there[part, "surface"] = self._look(obj, surface)
            if over:
                there[part, "cage"] = self._look(obj, obj.data)
        found = {}
        for (part, kind), (faces, looks, places, bare) in there.items():
            layer = next((layer for layer in self.layers if (layer.owner, layer.kind, layer.faces) == (part, kind, faces)), None)
            if layer is None:
                layer = _Layer(part, faces, looks, kind)
                self.layers.append(layer)
            found[id(layer)] = places
            if shape in self.shown and shape not in layer.places:
                common.fail(f"{shape} had other faces of {part} before")
            if shape in layer.places and any(abs(a - b) > 0.0011 for one, two in zip(places, layer.places[shape]) for a, b in zip(one, two)):
                common.fail(f"{shape} had {part} in another place before")
            layer.places[shape] = places
            mesh = bpy.context.scene.objects[self.names[part]].data
            if layer.base is None and not bare and getattr(mesh, "vertices", None) and len(mesh.vertices) == len(places):
                layer.base = [tuple(vert.co) for vert in mesh.vertices]
            layer.looks = looks
            if bare:
                self.wire.setdefault(shape, set()).add(id(layer))
            if (part, "cage") in there:
                (self.cage if kind == "cage" else self.made).setdefault(shape, set()).add(id(layer))
        if shape in self.shown and self.shown[shape] != set(found):
            common.fail(f"{shape} had other objects before")
        self.shown[shape] = set(found)

    def _look(self, obj, mesh) -> tuple:
        """The faces of a mesh, their materials and its points in the world. A mesh of edges alone gets a very thin face on each."""
        faces = [tuple(face.vertices) for face in mesh.polygons]
        looks = [obj.material_slots[face.material_index].name if obj.material_slots else None for face in mesh.polygons]
        places = [tuple(round(value, self.digits) + 0.0 for value in obj.matrix_world @ vert.co) for vert in mesh.vertices]
        bare = not faces and bool(places)
        if bare:
            count = len(places)
            # The site draws no face without an area, and so none of its lines. Two millimeters are enough and don't show.
            places += [(round(x + 0.001, 4), round(y - 0.002, 4), round(z + 0.001, 4)) for x, y, z in places]
            faces = [(*edge.vertices, edge.vertices[1] + count, edge.vertices[0] + count) for edge in mesh.edges]
            # One point alone is a face of that point.
            if not faces:
                places += places[:1]
                faces = [(0, 1, 2)]
            looks = [None] * len(faces)
        return faces, looks, places, bare

    def _select(self, step):
        """Names the selected points for the page, or compares them when the name was used before."""
        obj = bpy.context.object
        part = next(part for part, name in self.names.items() if name == obj.name)
        if step.get("active") not in (None, part):
            common.fail(f"{step['id']}: {part} is in Edit Mode, and the page shows {step['active']}")
        kind = step["selectMode"]
        now = tuple(bpy.context.tool_settings.mesh_select_mode)
        if now != tuple(kind == other for other in ("vertex", "edge", "face")):
            common.fail(f"{step['id']} shows {kind} select, and Blender is in {now}")
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.index_update()
        picked = {vert.index for vert in bm.verts if vert.select}
        wanted = step.get("select", [])
        if len(wanted) > 1 or bool(wanted) != bool(picked):
            common.fail(f"{step['id']} selects {wanted}, and in Blender {len(picked)} points are selected")
        if wanted:
            layer = next(layer for layer in reversed(self.layers) if layer.owner == part and step["model"] in layer.places and layer.kind == ("cage" if step["model"] in self.cage else "surface"))
            edges = {tuple(sorted(vert.index for vert in edge.verts)) for edge in bm.edges if edge.select}
            new = (id(layer), kind, frozenset(picked), frozenset(edges))
            if self.picked.setdefault(wanted[0], new) != new:
                common.fail(f"{step['id']}: {wanted[0]} was another selection before")

    def _folds(self, late: _Layer, early: _Layer) -> dict | None:
        """Where the points of a later mesh lie on an earlier one, for each of its shapes, when it is that one with more loops."""
        if not (late.base and early.base) or len(late.faces) <= len(early.faces):
            return None
        near = KDTree(len(early.base))
        for number, corner in enumerate(early.base):
            near.insert(corner, number)
        near.balance()
        # A loop in the very middle is as near to one end as to the other. A little push makes all of it go to the same one.
        home = [near.find(Vector(place) + Vector((1e-4, 2e-4, 3e-4)))[1] for place in late.base]
        faces = {frozenset(home[vert] for vert in face) for face in late.faces}
        if {face for face in faces if len(face) > 2} != {frozenset(face) for face in early.faces}:
            return None
        return {shape: [corners[number] for number in home] for shape, corners in early.places.items()}

    def export(self, path, colors: dict, smooth=(), apart=None, between=None, clay=None, cage_in_front=False):
        """Writes build.json. `colors` maps the name of a material to a color, or to a dict with color, metallic and roughness."""
        # A mesh that is the later one without its loops is drawn by the later one.
        moved = {}
        for early in list(self.layers):
            for late in self.layers[self.layers.index(early) + 1 :]:
                if late.owner == early.owner and late.kind == early.kind and (folded := self._folds(late, early)):
                    late.places |= folded
                    moved[id(early)] = late
                    for shapes in (self.wire, self.cage, self.made, self.shown):
                        for there in shapes.values():
                            if id(early) in there:
                                there.remove(id(early))
                                there.add(id(late))
                    self.layers.remove(early)
                    break
        order, groups, firsts, faces, count = self.layers, {}, {}, [], 0
        labels = {}
        numbers = {}
        for layer in order:
            tail = "" if layer.kind == "surface" else "_cage"
            numbers[layer.owner, tail] = numbers.get((layer.owner, tail), 0) + 1
            title = f"{layer.owner}{tail}_{numbers[layer.owner, tail]}"
            firsts[id(layer)] = count
            labels[id(layer)] = []
            for look in dict.fromkeys(layer.looks):
                name = title + (f"_{look.lower().replace(' ', '_')}" if look and len(set(layer.looks)) > 1 else "")
                groups[name] = (layer, look)
                labels[id(layer)].append(name)
            for face in layer.faces:
                faces.append(tuple(count + vert for vert in face))
            count += len(next(iter(layer.places.values())))
        number, sorted_groups = 0, {name: [] for name in groups}
        for layer in order:
            for look in layer.looks:
                sorted_groups[next(name for name in labels[id(layer)] if groups[name][1] == look)].append(number)
                number += 1
        shapes = {}
        for shape in self.shown:
            flat = []
            for layer in order:
                if shape in layer.places:
                    flat += layer.places[shape]
                    continue
                size = len(next(iter(layer.places.values())))
                flat += [self._rest(layer, shape)] * size
            shapes[shape] = flat
        common.reset_scene()
        mesh = bpy.data.meshes.new("Recorded")
        mesh.from_pydata(next(iter(shapes.values())), [], faces)
        objects = {part: [name for name, (layer, _look) in groups.items() if layer.owner == part] for part in self.names}
        objects = {part: own for part, own in objects.items() if own}
        paints = {}
        for name, (layer, look) in groups.items():
            paint = colors.get(look, colors.get(layer.owner))
            if paint is not None:
                paints[name] = {"metallic": 0, "roughness": 0.7} | (paint if isinstance(paint, dict) else {"color": paint})
        verts, edges = {}, {}
        for name, (owner, kind, picked, pairs) in self.picked.items():
            owner = id(moved.get(owner)) if owner in moved else owner
            if kind == "vertex":
                verts[name] = [firsts[owner] + vert for vert in picked]
            else:
                edges[name] = {tuple(sorted(firsts[owner] + vert for vert in pair)) for pair in pairs}
        named = {name: [edge.index for edge in mesh.edges if tuple(sorted(edge.vertices)) in pairs] for name, pairs in edges.items()}

        def of(shown):
            return {shape: [name for layer in there for name in labels[layer]] for shape, there in shown.items() if there}

        common.export_build(
            path, mesh, shapes, sorted_groups, objects=objects, paints={shape: {name: paint for name, paint in paints.items() if id(groups[name][0]) in self.shown[shape]} for shape in shapes}, vertex_groups=verts, edge_groups=named,
            by_modifier=of(self.made), cage=of(self.cage), wire=of(self.wire), smooth=list(smooth), apart=apart, between=between, clay=clay, cage_in_front=cage_in_front,
        )
        # 0 is the same number as 0.0 and shorter. A folded part is full of them.
        Path(path).write_text(re.sub(r"(\d)\.0(?=[,\]])", r"\1", Path(path).read_text(encoding="utf-8")), encoding="utf-8")

    def _rest(self, layer: _Layer, shape: str) -> tuple:
        """The point to which a layer is folded in a shape without it: in the middle of its object there, or where it will be."""
        same = [other for other in self.layers if other.owner == layer.owner and shape in other.places]
        places = same[0].places[shape] if same else next(iter(layer.places.values()))
        return tuple(round((min(place[axis] for place in places) + max(place[axis] for place in places)) / 2, self.rest_digits) + 0.0 for axis in range(3))

    def line(self) -> str:
        if self.done != list(self.steps):
            common.fail(f"the script did the steps {self.done}, and the lesson has {list(self.steps)}")
        return f"{len(self.done)} steps were done in Blender with the numbers of their texts. Their shapes, modes and selections are the pictures, and {self.rows} rows of panels are as Blender has them"


def edit(select=None, kind="VERT"):
    """Tab for Edit Mode, with nothing selected or what `select` says for a point, edge or face."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type=kind)
    bpy.ops.mesh.select_all(action="DESELECT")


def leave():
    bpy.ops.object.mode_set(mode="OBJECT")


def add_modifier(kind: str):
    """Add Modifier on the active object. It returns the new modifier."""
    with facts.in_viewport():
        bpy.ops.object.modifier_add(type=kind)
    return bpy.context.object.modifiers[-1]
