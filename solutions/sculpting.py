"""Sculpt brushes for the solution scripts of level 5.

Blender can't draw a stroke without a window. So a stroke here moves the points that a brush would reach, with the
falloff that Blender's brushes have (Smooth), and on both sides of X when Symmetry is on. The names are those of the
brushes. It is not Blender's own code, so the result of a stroke in Blender looks a little different.
"""

import bpy
import numpy as np
from mathutils import Vector


class Clay:
    """The points of a mesh while it is sculpted. `put` writes them back."""

    def __init__(self, obj, mirror: bool = True):
        self.obj, self.mirror = obj, mirror
        mesh = obj.data
        self.points = np.zeros(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", self.points)
        self.points = self.points.reshape(-1, 3)
        edges = np.zeros(len(mesh.edges) * 2, dtype=int)
        mesh.edges.foreach_get("vertices", edges)
        self.edges = edges.reshape(-1, 2)

    def put(self) -> "Clay":
        self.obj.data.vertices.foreach_set("co", self.points.ravel())
        self.obj.data.update()
        return self

    def normals(self):
        self.put()
        found = np.zeros(len(self.points) * 3)
        self.obj.data.vertex_normals.foreach_get("vector", found)
        return found.reshape(-1, 3)

    def surface(self, x: float, z: float, front: float = -1.0):
        """The place on the front of the model that is drawn at x, z in the front view."""
        self.put()
        hit, place, _normal, _face = self.obj.ray_cast(Vector((x, 10 * front, z)), Vector((0, -front, 0)))
        if not hit:
            raise ValueError(f"no clay at {x}, {z}")
        return np.array(place)

    def _sides(self, at):
        at = np.array(at, dtype=float)
        # A brush on the middle line works once, not twice.
        return [at, at * (-1, 1, 1)] if self.mirror and abs(at[0]) > 1e-6 else [at]

    def _weight(self, at, radius):
        near = np.clip(1 - np.linalg.norm(self.points - at, axis=1) / radius, 0, 1)
        return (3 * near**2 - 2 * near**3)[:, None]

    def grab(self, at, move, radius):
        """Drags the clay under the brush along with the mouse."""
        moved = np.zeros_like(self.points)
        for number, side in enumerate(self._sides(at)):
            way = np.array(move, dtype=float) * ((-1, 1, 1) if number else (1, 1, 1))
            if len(self._sides(at)) == 1 and self.mirror:
                way[0] = 0
            moved += self._weight(side, radius) * way
        self.points += moved
        return self

    def draw(self, path, radius, height, dabs=8):
        """Lifts the clay along a line. A height below 0 is with Ctrl held."""
        path = [np.array(place, dtype=float) for place in path]
        for start, end in zip(path, path[1:] or path):
            for step in range(dabs):
                at = start + (end - start) * step / dabs
                for side in self._sides(at):
                    weight = self._weight(side, radius)
                    normal = (self.normals() * weight).sum(axis=0)
                    self.points += weight * normal / max(np.linalg.norm(normal), 1e-9) * height / dabs
        return self

    def inflate(self, at, radius, height):
        """Moves each point along its own normal."""
        for side in self._sides(at):
            self.points += self._weight(side, radius) * self.normals() * height
        return self

    def smooth(self, at=None, radius=1.0, strength=0.5, times=1):
        """Moves each point towards the mean of its neighbors. Without a place it is the whole model."""
        weights = [1.0] if at is None else [self._weight(side, radius) for side in self._sides(at)]
        for _ in range(times):
            for weight in weights:
                total, count = np.zeros_like(self.points), np.zeros((len(self.points), 1))
                for one, other in ((0, 1), (1, 0)):
                    np.add.at(total, self.edges[:, one], self.points[self.edges[:, other]])
                    np.add.at(count, self.edges[:, one], 1)
                self.points += (total / np.maximum(count, 1) - self.points) * weight * strength
        return self


def add_ball(name: str, cuts: int, radius: float = 0.5, middle=(0, 0, 0.6)):
    """A ball of square faces, all of about the same size, as clay needs it."""
    faces, points, known = [], [], {}

    def number(place):
        key = tuple(round(value, 6) for value in place)
        if key not in known:
            known[key] = len(points)
            # The tangent spreads the squares evenly.
            flat = Vector([np.tan(value * np.pi / 4) for value in place])
            points.append(flat.normalized() * radius + Vector(middle))
        return known[key]

    steps = [-1 + 2 * step / cuts for step in range(cuts + 1)]
    for axis in range(3):
        for side in (-1, 1):
            def corner(one, two):
                place = [0.0, 0.0, 0.0]
                place[axis], place[(axis + 1) % 3], place[(axis + 2) % 3] = side, one, two
                return number(place)
            for a, b in zip(steps, steps[1:]):
                for c, d in zip(steps, steps[1:]):
                    ring = [corner(a, c), corner(b, c), corner(b, d), corner(a, d)]
                    faces.append(ring if side > 0 else ring[::-1])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj
