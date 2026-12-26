"""The painted fighter of lesson 10-04: his colors, and every stroke that the lesson asks for, in its order.

`paint(obj, size)` gives the finished picture. Later lessons can take it from here.
"""

from brushing import Brush

# One color, a darker and a lighter tone of it.
SHIRT, SHIRT_DARK, SHIRT_LIGHT = "#A33324", "#5C1518", "#DB5E38"
TROUSERS, TROUSERS_DARK, TROUSERS_LIGHT = "#37455F", "#1B2338", "#5F7497"
LEATHER, LEATHER_DARK, LEATHER_LIGHT = "#6B3F28", "#2E1A13", "#B4763F"
SKIN, SKIN_DARK, SKIN_LIGHT = "#D79A6E", "#9A5A3C", "#F2C091"
FIRE, FIRE_DARK, FIRE_LIGHT = "#EE6A1C", "#B5310F", "#FFC23A"
EYES, GOLD, CLOTH = "#FFD24A", "#F2B53C", "#E8DAB8"
BOTH = ("front", "back")
ROUND = ("front", "back", "right")


def parts_of(obj) -> dict:
    """The faces of each material, before all of them get one."""
    return {
        slot.material.name: {face.index for face in obj.data.polygons if face.material_index == number}
        for number, slot in enumerate(obj.material_slots)
    }


def base(brush: Brush, parts: dict, only=("Trousers", "Leather", "Skin", "Fire", "Eyes")):
    """Select on a material, and a click with Fill. The picture starts in the color of the shirt."""
    colors = {"Trousers": TROUSERS, "Leather": LEATHER, "Skin": SKIN, "Fire": FIRE, "Eyes": EYES}
    for name in only:
        brush.fill(colors[name], parts[name])


def shirt_dark(brush, parts, views=BOTH):
    shirt = parts["Shirt"]
    for view in views:
        brush.stroke(view, [(0.46, 1.12), (0.24, 1.27), (0.17, 1.18), (0.16, 1.06), (0.21, 0.93), (0, 0.93)], 0.08, SHIRT_DARK, shirt)
    if "back" in views:
        brush.stroke("right", [(0, 0.93), (0, 1.25)], 0.13, SHIRT_DARK, shirt)


def shirt_light(brush, parts, views=BOTH):
    for view in views:
        brush.stroke(view, [(0, 1.42), (0.24, 1.42), (0.4, 1.29)], 0.06, SHIRT_LIGHT, parts["Shirt"])


def shirt_folds(brush, parts, views=BOTH):
    for view in views:
        for points in ([(0.18, 1.26), (0.13, 1.235), (0.08, 1.235)], [(0.16, 1.1), (0.11, 1.085), (0.06, 1.095)]):
            brush.stroke(view, points, 0.012, SHIRT_DARK, parts["Shirt"])


def trousers_dark(brush, parts, views=BOTH):
    for view in views:
        for points in ([(0.02, 0.9), (0.025, 0.5), (0.03, 0.16)], [(0, 0.9), (0.2, 0.9)], [(0.02, 0.17), (0.17, 0.17)]):
            brush.stroke(view, points, 0.06, TROUSERS_DARK, parts["Trousers"])


def trousers_light(brush, parts, views=BOTH):
    for view in views:
        for points in ([(0.11, 0.8), (0.105, 0.55)], [(0.105, 0.42), (0.1, 0.28)]):
            brush.stroke(view, points, 0.04, TROUSERS_LIGHT, parts["Trousers"])


def trousers_folds(brush, parts, views=BOTH):
    for view in views:
        for points in ([(0.04, 0.505), (0.08, 0.48), (0.13, 0.485)], [(0.15, 0.465), (0.1, 0.445), (0.06, 0.45)], [(0.04, 0.25), (0.08, 0.225), (0.12, 0.23)]):
            brush.stroke(view, points, 0.012, TROUSERS_DARK, parts["Trousers"])


def belt(brush, parts, views=ROUND):
    for view in views:
        brush.stroke(view, [(-0.25, 0.985), (0.25, 0.985)], 0.028, LEATHER_DARK, parts["Shirt"], soft=False)


def gold(brush, parts, views=ROUND):
    shirt = parts["Shirt"]
    for view in views:
        brush.stroke(view, [(-0.25, 0.927), (0.25, 0.927)], 0.008, GOLD, shirt, soft=False)
        if view != "right":
            brush.stroke(view, [(0.427, 1.29), (0.34, 1.19)], 0.012, GOLD, shirt, soft=False)


def buckle(brush, parts):
    brush.stroke("front", [(0, 0.985)], 0.036, GOLD, parts["Shirt"], soft=False)
    brush.stroke("front", [(0, 0.985)], 0.018, LEATHER_DARK, parts["Shirt"], soft=False)


def flame(brush, parts):
    """The sign on the chest: a drop with a tip, and a small one in the color of the shirt inside."""
    shirt = parts["Shirt"]
    brush.stroke("front", [(0, 1.37), (0.045, 1.26)], 0.02, GOLD, shirt, soft=False)
    brush.stroke("front", [(0.045, 1.26), (0, 1.22)], 0.02, GOLD, shirt, soft=False)
    brush.stroke("front", [(0, 1.25), (0, 1.29)], 0.03, GOLD, shirt, soft=False)
    brush.stroke("front", [(0, 1.24), (0, 1.27)], 0.016, SHIRT, shirt, soft=False)


def arms(brush, parts, views=BOTH):
    skin = parts["Skin"]
    for view in views:
        brush.stroke(view, [(0.42, 1.12), (0.68, 0.92)], 0.07, SKIN_DARK, skin)
    for view in views:
        for number in range(3):
            x, z = 0.5 + 0.055 * number, 1.23 - 0.046 * number
            brush.stroke(view, [(x - 0.05, z - 0.06), (x + 0.05, z + 0.06)], 0.018, CLOTH, skin, soft=False)


def soles(brush, parts, views=ROUND):
    for view in views:
        brush.stroke(view, [(-0.3, 0.015), (0.3, 0.015)], 0.028, LEATHER_DARK, parts["Leather"], soft=False)


def worn(brush, parts, views=ROUND):
    leather = parts["Leather"]
    for view in views:
        brush.stroke(view, [(-0.3, 0.15), (0.3, 0.15)], 0.012, LEATHER_LIGHT, leather)
    brush.stroke("front", [(0.04, 0.1), (0.17, 0.1)], 0.02, LEATHER_LIGHT, leather)
    for view in views:
        if view != "right":
            brush.stroke(view, [(0.62, 1.0), (0.7, 1.1)], 0.016, LEATHER_LIGHT, leather)
            brush.stroke(view, [(0.72, 1.08), (0.79, 1.0)], 0.03, LEATHER_LIGHT, leather)


def back_hair(brush):
    """Hair on the back of the head and behind the ears, with the Line method. Fill gave the color of the skin to it."""
    for height in (1.655, 1.62, 1.6):
        brush.stroke("back", [(0, height), (0.12, height)], 0.018, FIRE, soft=False)
        brush.stroke("right", [(0.035, height), (0.15, height)], 0.018, FIRE, soft=False)


def hair_tones(brush):
    for view in ROUND:
        sides = ([(0.02, 1.62), (0.03, 1.78), (0.015, 1.9)], [(0.075, 1.62), (0.07, 1.8), (0.05, 1.87)])
        front = ([(0.03, 1.69), (0.035, 1.78), (0.02, 1.9)], [(0.085, 1.69), (0.08, 1.8), (0.055, 1.87)])
        for points in front if view == "front" else sides:
            brush.stroke(view, points, 0.014, FIRE_DARK)
    for view in ROUND:
        brush.stroke(view, [(0.058, 1.7), (0.055, 1.79), (0.04, 1.85)], 0.017, FIRE_LIGHT)
    brush.stroke("right", [(-0.05, 1.7), (-0.035, 1.79), (0, 1.86)], 0.017, FIRE_LIGHT)
    brush.stroke("front", [(0, 1.7), (0, 1.82)], 0.017, FIRE_LIGHT)
    brush.stroke("front", [(0, 1.9), (0, 1.97)], 0.06, FIRE_LIGHT)


def neck_shade(brush):
    for view in ROUND:
        brush.stroke(view, [(-0.12, 1.5), (0.12, 1.5)], 0.035, SKIN_DARK)


def eyes(brush):
    """Pupils, brows and the mouth."""
    brush.stroke("front", [(0.048, 1.632)], 0.013, LEATHER_DARK, soft=False)
    brush.stroke("front", [(0.1, 1.677), (0.018, 1.652)], 0.01, FIRE_DARK, soft=False)
    brush.stroke("front", [(0, 1.556), (0.038, 1.556)], 0.006, LEATHER_DARK, soft=False)


def face_light(brush):
    brush.stroke("front", [(0, 1.655), (0, 1.595)], 0.011, SKIN_LIGHT)
    brush.stroke("front", [(0.07, 1.592)], 0.024, SKIN_LIGHT)


HEAD = (back_hair, hair_tones, neck_shade, eyes, face_light)


def head(brush):
    """The exercise, as the last hint does it. There is one material by then, and the paint mask is off."""
    for strokes in HEAD:
        strokes(brush)


def shirt_front(brush, parts):
    for strokes in (shirt_dark, shirt_light, shirt_folds):
        strokes(brush, parts, ("front",))


def shirt_back(brush, parts):
    for strokes in (shirt_dark, shirt_light, shirt_folds):
        strokes(brush, parts, ("back",))


BODY = (shirt_front, shirt_back, trousers_dark, trousers_light, trousers_folds, belt, gold, buckle, flame, arms, soles, worn)


def start(obj, size: int = 2048) -> Brush:
    """New, with the color of the shirt."""
    return Brush(obj, size, SHIRT)


def paint(obj, size: int = 2048, body=True, with_head=True):
    """The pixels of the picture, from the six materials of the fighter."""
    brush, parts = start(obj, size), parts_of(obj)
    base(brush, parts)
    for strokes in BODY if body else ():
        strokes(brush, parts)
    if with_head:
        head(brush)
    return brush.finish()
