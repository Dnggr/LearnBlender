"""A model that grows out of one cube with Blender's own tools, and still knows where each point came from.

The site needs the same faces in every shape of a lesson. So this file runs the real Inset, Extrude, Move, Rotate and
Scale in Edit Mode, and after each of them gives every new point a number and the number of the point it grew from.
An earlier step is then the finished mesh with the later points still in the place of their parents.
"""

import math

import bmesh
import bpy
from mathutils import Vector

import common
import facts


def sort_faces(bm, number=lambda vert: vert.index):
    """Puts the faces in the order of the numbers of their points.

    Blender gives the new faces of an inset or a sphere another order each time it runs, so an export would never be the
    same twice.
    """
    for place, face in enumerate(sorted(bm.faces, key=lambda face: sorted(number(vert) for vert in face.verts))):
        face.index = place
    bm.faces.sort()


def loops(grown, *lines) -> set:
    """Edges for a step with Ctrl + R, as pairs of points: those with both ends on one of the `lines`.

    A line is a test on the place of a point after the cuts. A point that is newer counts where it grew from, because
    it still lies there in the shapes of these steps. `grown` can be a hand too.
    """
    first = []
    for number, parent in enumerate(grown.parents):
        first.append(number if parent is None else first[parent])
    base, pairs = grown.stages["cuts"], set()
    for ring in grown.faces:
        for one, two in zip(ring, [*ring[1:], ring[0]]):
            a, b = Vector(base[first[one]]), Vector(base[first[two]])
            if (a - b).length > 1e-6 and any(on(a) and on(b) for on in lines):
                pairs.add((min(one, two), max(one, two)))
    return pairs


def edge_numbers(mesh, pairs) -> list:
    return [edge.index for edge in mesh.edges if tuple(sorted(edge.vertices)) in pairs]


class Grown:
    def __init__(self, name: str, low, high, cuts, half=False):
        """A block between two corners. `cuts` is how many lines go across it on X, Y and Z.

        `half` is for a model with a Mirror modifier: the block begins at X 0 and is open there. The modifier has
        Clipping on, and then Blender's own Extrude makes no wall in the middle.
        """
        self.name, self.parents, self.stages = name, [], {}
        self.places, self.marks, self.points = [], {}, {}
        counts = [number + 1 for number in cuts]
        known, faces, sides = {}, [], []

        def point(*index):
            if index not in known:
                known[index] = len(known)
            return known[index]

        for axis in range(3):
            one, two = (axis + 1) % 3, (axis + 2) % 3
            for end in (0, counts[axis]):
                if half and axis == 0 and end == 0:
                    continue
                for a in range(counts[one]):
                    for b in range(counts[two]):
                        ring = []
                        for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            index = [0, 0, 0]
                            index[axis], index[one], index[two] = end, a + da, b + db
                            ring.append(point(*index))
                        faces.append(ring if end else ring[::-1])
                        sides.append((axis, 1 if end else -1, a, b))
        size = [top - bottom for bottom, top in zip(low, high)]

        def placed(done):
            """Where the points are when only the cuts on these axes are made. The others still lie at the border."""
            spots = []
            for index in known:
                spots.append([low[axis] + size[axis] * (index[axis] / counts[axis] if axis in done or index[axis] == counts[axis] else 0) for axis in range(3)])
            return spots

        self.stages["block"] = placed(())
        self.stages["columns"] = placed((0,))
        self.stages["rows"] = placed((0, 2))
        self.stages["cuts"] = placed((0, 1, 2))
        self.parents = [None] * len(known)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.stages["cuts"], [], faces)
        self.obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(self.obj)
        mesh.attributes.new("number", "INT", "POINT").data.foreach_set("value", range(len(known)))
        mesh.attributes.new("part", "INT", "FACE")
        self.parts = ["rest"]
        facts.click(self.obj)
        if half:
            modifier = self.obj.modifiers.new("Mirror", "MIRROR")
            modifier.use_clip = True
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        self.sides = sides
        self.placed = {number: Vector(place) for number, place in enumerate(self.stages["cuts"])}

    def edit(self):
        bm = bmesh.from_edit_mesh(self.obj.data)
        bm.faces.ensure_lookup_table()
        return bm

    def block_faces(self, axis: int, end: int, first, second):
        """Faces of the block by their place in the grid. Only before the first tool that adds faces."""
        return [number for number, side in enumerate(self.sides) if side[:2] == (axis, end) and side[2] in first and side[3] in second]

    def choose(self, faces=None, test=None, part=None, points=None):
        """Selects faces by number or by a test on the middle and the normal, or points by a test on their place."""
        bm = self.edit()
        bpy.ops.mesh.select_mode(type="VERT" if points else "FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bm = self.edit()
        layer = bm.faces.layers.int["part"]
        if points:
            for vert in bm.verts:
                vert.select = bool(points(vert.co))
        else:
            for face in bm.faces:
                wanted = face.index in faces if faces is not None else test(face.calc_center_median(), face.normal)
                face.select_set(bool(wanted))
                if wanted and part:
                    if part not in self.parts:
                        self.parts.append(part)
                    face[layer] = self.parts.index(part)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(self.obj.data)
        found = sum(vert.select for vert in bm.verts) if points else sum(face.select for face in bm.faces)
        if not found:
            common.fail(f"{self.name}: nothing to select")
        return found

    def _follow(self, grew=False):
        """After a tool: remember where the points are. When it `grew`, give the new points their numbers.

        The tools copy the number of some point near by, and not always the right one. But each new point is a corner of
        a selected face, and one edge joins it to the point outside that it grew from, which has not moved.
        """
        bm = self.edit()
        layer = bm.verts.layers.int["number"]
        if grew:
            top = {vert for face in bm.faces if face.select for vert in face.verts}
            below = {vert: [edge.other_vert(vert) for edge in vert.link_edges if edge.other_vert(vert) not in top] for vert in top}
            grown = []
            for vert, joined in below.items():
                if not joined:
                    continue
                if len(joined) != 1:
                    common.fail(f"{self.name}: a new point is joined to {len(joined)} old ones")
                number = min(self.placed, key=lambda known: (self.placed[known] - joined[0].co).length)
                if (self.placed[number] - joined[0].co).length > 1e-5:
                    common.fail(f"{self.name}: the point under a new one has moved")
                grown.append((number, tuple(round(value, 5) for value in vert.co), vert, joined[0]))
            # A set of points has another order each time Blender runs, so they are sorted: the export is then the same.
            for number, _place, vert, under in sorted(grown, key=lambda one: one[:2]):
                under[layer] = number
                vert[layer] = len(self.parents)
                self.parents.append(number)
        self.placed = {vert[layer]: vert.co.copy() for vert in bm.verts}
        if len(self.placed) != len(bm.verts) or len(self.parents) != len(bm.verts):
            common.fail(f"{self.name}: {len(bm.verts)} points have {len(self.placed)} numbers")
        bmesh.update_edit_mesh(self.obj.data)

    def inset(self, by, each=False, boundary=True):
        """`boundary` off is B during the inset: no border along the open side, where the mirror is."""
        bpy.ops.mesh.inset(thickness=by, use_individual=each, use_boundary=boundary)
        self._follow(grew=True)

    def paint(self, part, since):
        """All faces with a point that is newer than `since` belong to this part."""
        bm = self.edit()
        numbers, parts = bm.verts.layers.int["number"], bm.faces.layers.int["part"]
        if part not in self.parts:
            self.parts.append(part)
        for face in bm.faces:
            if any(vert[numbers] >= since for vert in face.verts):
                face[parts] = self.parts.index(part)
        bmesh.update_edit_mesh(self.obj.data)

    def extrude(self, by, part=None):
        """Along the normal of what is selected, as E does it. With `part`, all new faces belong to it."""
        since = len(self.parents)
        bm = self.edit()
        way = sum((face.normal * face.calc_area() for face in bm.faces if face.select), Vector()).normalized() * by
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": way})
        self._follow(grew=True)
        if part:
            self.paint(part, since)

    def extrude_each(self, by):
        """Extrude Faces Along Normals, from the menu of Alt + E."""
        bpy.ops.mesh.extrude_region_shrink_fatten(TRANSFORM_OT_shrink_fatten={"value": by})
        self._follow(grew=True)

    def move(self, *by):
        bpy.ops.transform.translate(value=by)
        self._follow()

    def scale(self, *by):
        bpy.ops.transform.resize(value=by)
        self._follow()

    def to_sphere(self, by):
        bpy.ops.transform.tosphere(value=by)
        self._follow()

    def turn(self, degrees, axis="Y"):
        """Counted so that a positive angle turns the end of an arm on the right down, in the front view."""
        bpy.ops.transform.rotate(value=math.radians(degrees), orient_axis=axis)
        self._follow()

    def mark(self, name: str, where=lambda at: True):
        """Names what is selected now, for a step that shows exactly that selected. `finish` leaves it in `ends`.

        Do this after the last tool on the part. At each earlier stage the same faces, or points, are the ones that
        are selected then, because later points lie on the ones they grow from. `where` takes only some of the faces.
        """
        bm = self.edit()
        layer = bm.verts.layers.int["number"]
        if bpy.context.tool_settings.mesh_select_mode[2]:
            self.marks[name] = {frozenset(vert[layer] for vert in face.verts) for face in bm.faces if face.select and where(face.calc_center_median())}
        else:
            self.points[name] = sorted(vert[layer] for vert in bm.verts if vert.select)

    def split_groups(self, prefix="") -> dict:
        """`groups`, with the marked faces taken out into groups of their own."""
        marked = {number for faces in self.ends.values() for number in faces}
        rest = {name: [number for number in faces if number not in marked] for name, faces in self.groups.items()}
        return {prefix + name: faces for name, faces in (rest | self.ends).items() if faces}

    def keep(self, stage: str):
        self.stages[stage] = [tuple(self.placed[number]) for number in range(len(self.parents))]

    def finish(self):
        """Back to Object Mode. `faces` and `groups` are those of the site, with the numbers of the points."""
        bm = self.edit()
        numbers, parts = bm.verts.layers.int["number"], bm.faces.layers.int["part"]
        sort_faces(bm, lambda vert: vert[numbers])
        bmesh.update_edit_mesh(self.obj.data)
        self.faces = []
        for face in bm.faces:
            ring = [vert[numbers] for vert in face.verts]
            first = ring.index(min(ring))
            self.faces.append(ring[first:] + ring[:first])
        self.groups = {}
        for number, face in enumerate(bm.faces):
            self.groups.setdefault(self.parts[face[parts]], []).append(number)
        rings = {frozenset(ring): number for number, ring in enumerate(self.faces)}
        self.ends = {name: sorted(rings[ring] for ring in faces) for name, faces in self.marks.items()}
        bpy.ops.object.mode_set(mode="OBJECT")
        for name in ("number", "part"):
            self.obj.data.attributes.remove(self.obj.data.attributes[name])
        return self

    def positions(self, stage: str):
        """The whole finished mesh as it was at this stage."""
        kept, places = self.stages[stage], []
        for number in range(len(self.parents)):
            while number >= len(kept):
                number = self.parents[number]
            places.append(tuple(kept[number]))
        return places

    def mesh(self, stage: str):
        """An object for `Layers`, with its points in the order of their numbers."""
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.positions(stage), [], self.faces)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj
