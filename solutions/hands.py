"""A hand that grows out of one cube, for lesson 5-05 and the character after it.

Each step of the lesson adds points to the ones that are there. Every point knows the one it grew from, so an earlier
step is the finished mesh with the later points still in the place of their parents.
"""

import math

import bpy

import common
import facts

# The right hand, seen from its palm, ten times as large as life. All numbers are the ones that the steps type.
HAND = {
    "wide": 1.0, "deep": 0.3, "high": 1.0, "columns": 4, "rows": 3,
    # From the little finger to the index finger: how far the knuckle and the tip are moved up.
    "knuckles": [-0.12, 0, 0.06, 0], "tips": [-0.12, 0, 0, -0.04],
    "inset": 0.02, "bones": [0.35, 0.3, 0.25], "tip": 0.8,
    "thumb_row": 0, "thumb_inset": 0.03, "thumb_bones": [0.2, 0.35, 0.3], "thumb_turn": 45, "wrist": 0.7,
}
GLOVE = {
    "wide": 1.2, "deep": 0.5, "high": 1.0, "columns": 3, "rows": 3,
    "knuckles": [-0.08, 0.04, -0.02], "tips": [-0.05, 0, 0],
    "inset": 0.05, "bones": [0.25, 0.22, 0.2], "tip": 0.85,
    "thumb_row": 0, "thumb_inset": 0.03, "thumb_bones": [0.22, 0.25, 0.22], "thumb_turn": 45, "wrist": 0.8,
}


class Hand:
    def __init__(self, plan, name="Hand"):
        self.plan, self.name = plan, name
        self.points, self.parents, self.faces, self.groups = [], [], [], {}
        self.stages = {}
        self._palm()

    def _point(self, place, parent=None):
        self.points.append(list(place))
        self.parents.append(parent)
        return len(self.points) - 1

    def _face(self, group, *corners):
        self.faces.append(tuple(corners))
        self.groups.setdefault(group, []).append(len(self.faces) - 1)
        return len(self.faces) - 1

    def keep(self, stage):
        """Remember where every point is now."""
        self.stages[stage] = [list(point) for point in self.points]

    def positions(self, stage):
        """The whole finished mesh as it was at this stage."""
        kept = self.stages[stage]
        places = []
        for number in range(len(self.points)):
            while number >= len(kept):
                number = self.parents[number]
            places.append(tuple(kept[number]))
        return places

    def _palm(self):
        plan = self.plan
        columns, rows = plan["columns"], plan["rows"]
        across = [plan["wide"] * (column / columns - 0.5) for column in range(columns + 1)]
        up = [plan["high"] * row / rows for row in range(rows + 1)]
        grid = {}
        for side, y in ((0, -plan["deep"] / 2), (1, plan["deep"] / 2)):
            for row in range(rows + 1):
                for column in range(columns + 1):
                    grid[side, row, column] = self._point((across[column], y, up[row]))
        for row in range(rows):
            for column in range(columns):
                here = [(row, column), (row, column + 1), (row + 1, column + 1), (row + 1, column)]
                self._face("palm", *(grid[0, r, c] for r, c in here))
                self._face("palm", *(grid[1, r, c] for r, c in reversed(here)))
            self._face("palm", grid[1, row, 0], grid[0, row, 0], grid[0, row + 1, 0], grid[1, row + 1, 0])
        for column in range(columns):
            self._face("wrist", grid[1, 0, column], grid[1, 0, column + 1], grid[0, 0, column + 1], grid[0, 0, column])
        self.tops = [
            self._face(f"finger{column}", grid[0, rows, column], grid[0, rows, column + 1], grid[1, rows, column + 1], grid[1, rows, column])
            for column in range(columns)
        ]
        self.sides = [
            self._face("thumb" if row == plan["thumb_row"] else "palm", grid[0, row, columns], grid[1, row, columns], grid[1, row + 1, columns], grid[0, row + 1, columns])
            for row in range(rows)
        ]
        self.palm_points = len(self.points)
        full = [list(point) for point in self.points]
        # Before the cuts, the points of the lines are still at the border that they come from.
        for key, number in grid.items():
            _side, row, column = key
            self.points[number][0] = across[0 if column < columns else columns]
            self.points[number][2] = up[0 if row < rows else rows]
        self.keep("block")
        for key, number in grid.items():
            self.points[number][0] = full[number][0]
        self.keep("columns")
        self.points = full
        self.keep("cuts")

    def grow(self, face, group, places):
        """Put new points at `places` on a face, with a band of faces around it, as Inset and Extrude both do."""
        old = self.faces[face]
        new = [self._point(place, parent) for place, parent in zip(places, old)]
        self.faces[face] = tuple(new)
        for side in range(4):
            after = (side + 1) % 4
            self._face(group, old[side], old[after], new[after], new[side])

    def corners(self, face):
        return [self.points[number] for number in self.faces[face]]

    def middle(self, face):
        return [sum(corner[axis] for corner in self.corners(face)) / 4 for axis in range(3)]

    def inset(self, face, group, by):
        """Move every side of a rectangle inward by the same length."""
        corners, middle = self.corners(face), self.middle(face)
        sizes = [max(corner[axis] for corner in corners) - min(corner[axis] for corner in corners) for axis in range(3)]
        self.grow(face, group, [[middle[axis] + (corner[axis] - middle[axis]) * (1 - 2 * by / sizes[axis] if sizes[axis] > 2 * by else 1) for axis in range(3)] for corner in corners])

    def move(self, face, by):
        for number in self.faces[face]:
            self.points[number] = [self.points[number][axis] + by[axis] for axis in range(3)]

    def scale(self, face, by):
        middle = self.middle(face)
        for number in self.faces[face]:
            self.points[number] = [middle[axis] + (self.points[number][axis] - middle[axis]) * by for axis in range(3)]

    def build(self):
        plan = self.plan
        fingers = range(plan["columns"])
        for finger in fingers:
            self.inset(self.tops[finger], f"finger{finger}", plan["inset"])
        self.keep("inset")
        for finger in fingers:
            self.move(self.tops[finger], (0, 0, plan["knuckles"][finger]))
            if finger == 0:
                self.keep("knuckle_low")
        self.keep("knuckles")
        for number, bone in enumerate(plan["bones"]):
            for finger in fingers:
                face = self.tops[finger]
                self.grow(face, f"finger{finger}", [(x, y, z + bone) for x, y, z in self.corners(face)])
            self.keep(f"bone{number}")
        for finger in fingers:
            self.move(self.tops[finger], (0, 0, plan["tips"][finger]))
            if finger == 0:
                self.keep("tip_low")
        self.keep("tips")
        for finger in fingers:
            self.scale(self.tops[finger], plan["tip"])
        self.keep("fingers")
        thumb = self.sides[plan["thumb_row"]]
        self.inset(thumb, "thumb", plan["thumb_inset"])
        first, *others = plan["thumb_bones"]
        turn = math.radians(plan["thumb_turn"])
        self.grow(thumb, "thumb", [(x + first, y, z) for x, y, z in self.corners(thumb)])
        self.keep("thumb_out")
        middle = self.middle(thumb)
        for number in self.faces[thumb]:
            x, y, z = (self.points[number][axis] - middle[axis] for axis in range(3))
            self.points[number] = [middle[0] + x * math.cos(turn) - z * math.sin(turn), middle[1] + y, middle[2] + x * math.sin(turn) + z * math.cos(turn)]
        self.keep("thumb_turned")
        for bone in others:
            self.grow(thumb, "thumb", [(x + bone * math.cos(turn), y, z + bone * math.sin(turn)) for x, y, z in self.corners(thumb)])
        self.keep("thumb_long")
        self.scale(thumb, plan["tip"])
        self.keep("thumb")
        for number in range(self.palm_points):
            if abs(self.points[number][2]) < 1e-9:
                self.points[number][0] *= plan["wrist"]
        self.keep("done")
        # The faces that the steps click and pull. At each stage they are the end of what is there.
        for face, group, end in [(top, f"finger{number}", f"tip{number}") for number, top in enumerate(self.tops)] + [(thumb, "thumb", "thumb_tip")]:
            self.groups[group].remove(face)
            self.groups[end] = [face]
        return self

    def object(self, stage="done", at=(0, 0, 0)):
        """The mesh of a stage, as Blender has it then: without the points that do not exist yet."""
        places = self.positions(stage)
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(places, [], self.faces)
        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = at
        bpy.context.scene.collection.objects.link(obj)
        if stage != "done":
            common.fail("only the finished hand is a clean mesh")
        facts.click(obj)
        return obj
