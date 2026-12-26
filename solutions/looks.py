"""The brazier and the crate of lesson 10-05: both cut open for a picture, each with all its nodes in one node group.

A group has the outputs Color, Metallic, Roughness and Normal. That of the brazier has Glow too.
"""

import math

import bpy

import common

MODELS_OF = common.repo_root() / "lessons" / "assets" / "3-01-material-nodes" / "starter.blend"
IRON, RUST, EMBERS, GLOW = "#8C9099", "#A5552A", "#5A2412", "#FF7A28"
DARK, LIGHT, FRAME = "#5E3A1C", "#A2703F", "#7F848C"
# How metallic and how rough each part is.
BARE, RUSTY, WOODEN = (1.0, 0.3), (0.0, 0.85), (0.0, 0.8)


class Group:
    """A node group, and short ways to put nodes in it. Each node stands right of the one before."""

    def __init__(self, name: str, outputs: dict):
        self.tree = bpy.data.node_groups.new(name, "ShaderNodeTree")
        for title, kind in outputs.items():
            self.tree.interface.new_socket(title, in_out="OUTPUT", socket_type=f"NodeSocket{kind}")
        self.end = self.add("NodeGroupOutput")

    def add(self, kind: str, **settings):
        node = self.tree.nodes.new(kind)
        node.location = ((len(self.tree.nodes) - 1) % 6 * 220 - 1200, (len(self.tree.nodes) - 1) // 6 * -320)
        for name, value in settings.items():
            setattr(node, name, value)
        return node

    def math(self, what: str, *values):
        """The result of a Math node. A value is a number or a socket."""
        node = self.add("ShaderNodeMath", operation=what)
        for socket, value in zip(node.inputs, values):
            self.put(value, socket)
        return node.outputs["Value"]

    def put(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = common.linear_of(value) if isinstance(value, str) else value

    def mix(self, factor, one, two, kind="RGBA"):
        node = self.add("ShaderNodeMix", data_type=kind)
        inputs = [socket for socket in node.inputs if socket.enabled]
        for socket, value in zip(inputs, (factor, one, two)):
            self.put(value, socket)
        return next(socket for socket in node.outputs if socket.enabled)

    def places(self):
        """Where a point is on the model: X, Y and Z."""
        where = self.add("ShaderNodeTexCoord")
        parts = self.add("ShaderNodeSeparateXYZ")
        self.put(where.outputs["Object"], parts.inputs[0])
        return where.outputs["Object"], parts.outputs

    def step(self, value, low: float, high: float):
        """0 below `low`, 1 above `high`, and a soft way between them."""
        node = self.add("ShaderNodeMapRange")
        self.put(value, node.inputs["Value"])
        node.inputs["From Min"].default_value, node.inputs["From Max"].default_value = low, high
        return node.outputs["Result"]

    def bump(self, height, strength: float, distance: float):
        node = self.add("ShaderNodeBump")
        node.inputs["Strength"].default_value, node.inputs["Distance"].default_value = strength, distance
        self.put(height, node.inputs["Height"])
        return node.outputs["Normal"]


def rusty_iron():
    group = Group("Rusty iron", {"Color": "Color", "Metallic": "Float", "Roughness": "Float", "Normal": "Vector", "Glow": "Color"})
    where, at = group.places()
    clouds = group.add("ShaderNodeTexNoise")
    group.put(where, clouds.inputs["Vector"])
    clouds.inputs["Scale"].default_value, clouds.inputs["Detail"].default_value = 4.0, 6.0
    rust = group.step(clouds.outputs["Factor" if "Factor" in clouds.outputs else 0], 0.49, 0.53)
    # The floor of the bowl.
    wide = group.math("SQRT", group.math("ADD", group.math("POWER", at["X"], 2.0), group.math("POWER", at["Y"], 2.0)))
    hot = group.math("MULTIPLY", group.math("LESS_THAN", wide, 0.245), group.math("COMPARE", at["Z"], 0.84, 0.002))
    dull = group.math("MAXIMUM", rust, hot)
    grains = group.add("ShaderNodeTexNoise")
    group.put(where, grains.inputs["Vector"])
    grains.inputs["Scale"].default_value = 40.0
    lit = group.step(clouds.outputs[0], 0.4, 0.6)
    group.put(group.mix(hot, group.mix(rust, IRON, RUST), EMBERS), group.end.inputs["Color"])
    group.put(group.mix(dull, BARE[0], RUSTY[0], "FLOAT"), group.end.inputs["Metallic"])
    group.put(group.mix(dull, BARE[1], RUSTY[1], "FLOAT"), group.end.inputs["Roughness"])
    group.put(group.bump(group.math("MULTIPLY", grains.outputs[0], rust), 0.6, 0.02), group.end.inputs["Normal"])
    group.put(group.mix(group.math("MULTIPLY", hot, lit), "#000000", GLOW), group.end.inputs["Glow"])
    return group.tree


def old_crate():
    group = Group("Old crate", {"Color": "Color", "Metallic": "Float", "Roughness": "Float", "Normal": "Vector"})
    where, at = group.places()
    x, y, z = (group.math("ABSOLUTE", part) for part in (at["X"], at["Y"], group.math("SUBTRACT", at["Z"], 0.4)))
    # The frame is where the point is far out along two of the three axes: the second largest of the numbers.
    most, least = group.math("MAXIMUM", group.math("MAXIMUM", x, y), z), group.math("MINIMUM", group.math("MINIMUM", x, y), z)
    second = group.math("SUBTRACT", group.math("SUBTRACT", group.math("ADD", group.math("ADD", x, y), z), most), least)
    iron = group.math("GREATER_THAN", second, 0.302)
    grain = group.add("ShaderNodeTexWave", bands_direction="Z")
    group.put(where, grain.inputs["Vector"])
    for name, value in (("Scale", 3.0), ("Distortion", 6.0), ("Detail", 3.0)):
        grain.inputs[name].default_value = value
    lines = grain.outputs["Factor" if "Factor" in grain.outputs else 1]
    group.put(group.mix(iron, group.mix(lines, DARK, LIGHT), FRAME), group.end.inputs["Color"])
    group.put(group.mix(iron, WOODEN[0], BARE[0], "FLOAT"), group.end.inputs["Metallic"])
    group.put(group.mix(iron, WOODEN[1], BARE[1], "FLOAT"), group.end.inputs["Roughness"])
    group.put(group.bump(group.mix(iron, lines, 0.5, "FLOAT"), 0.5, 0.01), group.end.inputs["Normal"])
    return group.tree


def cut_open(obj):
    """A UV map without overlaps, by Smart UV Project."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0.02)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")


def dress(obj, name: str, tree):
    """A new material with the group wired into Principled BSDF, as a learner would do it."""
    material = bpy.data.materials.new(name)
    obj.data.materials.append(material)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    group = nodes.new("ShaderNodeGroup")
    # With room for the two nodes that the lesson adds, and for a picture under the group.
    group.node_tree, group.location, group.width = tree, (-640, 300), 180
    shader.location, nodes["Material Output"].location = (-380, 40), (160, 300)
    links.new(group.outputs["Color"], shader.inputs["Base Color"])
    for title in ("Metallic", "Roughness", "Normal"):
        links.new(group.outputs[title], shader.inputs[title])
    if "Glow" in group.outputs:
        links.new(group.outputs["Glow"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 3.0
    for node in nodes:
        node.select = node is shader
    nodes.active = shader


def models() -> list:
    """The brazier in the middle and the crate beside it."""
    with bpy.data.libraries.load(str(MODELS_OF)) as (_there, here):
        here.objects = ["Brazier", "Crate"]
    made = here.objects
    for obj, name, tree in zip(made, ("Rusty brazier", "Old crate"), (rusty_iron(), old_crate())):
        bpy.context.scene.collection.objects.link(obj)
        obj.data.materials.clear()
        cut_open(obj)
        dress(obj, name, tree)
    made[1].location = (1.3, 0.0, 0.0)
    return made
