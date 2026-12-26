"""The low-poly fire fighter of lesson 5-07: half a body that grows out of one block, and a Mirror modifier.

The numbers are in meters and are the ones that the steps type. Level 6 puts bones into this body.
"""

import growing

FIGHTER = {
    "size": (0.19, 0.115, 0.27), "up": 1.19,
    "waist": -0.045, "hips": -0.01, "chest": 0.02, "flat": 0.7,
    "leg_gap": 0.01, "leg": (0.36, 0.04, 0.04, 0.32), "knee": 0.8, "ankle": 0.85, "boot": 0.16, "sole": 1.3, "foot": 0.13, "toes": 0.6,
    "arm_out": 0.05, "arm_thick": 0.85, "arm_turn": 40, "arm": (0.2, 0.03, 0.03, 0.18), "wrist": 0.8,
    "cuff": 0.03, "cuff_wide": 1.5, "fist": 0.12, "fingers": 0.05, "tip": 0.6,
    "neck_in": 0.02, "neck": 0.05, "under": 0.02, "jaw": 1.35, "chin": -0.02, "cheek": 0.07, "face": 1.2, "eyes": 0.07, "crown": 0.08, "skull": 0.8,
    "eye": 0.018, "eye_in": 0.01,
    "flame": (0.06, 0.08, 0.07), "flame_wide": (1.15, 0.7, 0.1), "flame_back": (0.02, 0.04, 0.06),
}


# Another one with the same steps: broad, with short legs and large fists.
BRUTE = {
    **FIGHTER,
    "size": (0.22, 0.14, 0.27), "up": 1.05, "waist": -0.01, "chest": 0.05,
    "leg": (0.26, 0.04, 0.04, 0.26), "boot": 0.18, "sole": 1.25,
    "arm_thick": 1.05, "arm_turn": 45, "arm": (0.18, 0.03, 0.03, 0.18), "wrist": 0.95, "cuff_wide": 1.45, "fist": 0.17,
    "neck": 0.02, "jaw": 1.4, "flame": (0.08, 0.12, 0.12), "flame_back": (0.03, 0.06, 0.1),
}
SKIN, SHIRT, TROUSERS, LEATHER, FIRE, LIGHT = "#C98A63", "#8C2A1E", "#2F3440", "#4A2A1E", "#F0641E", "#FFD24A"
COLORS = {
    "shirt": SHIRT, "sleeve": SHIRT, "thigh": TROUSERS, "shin": TROUSERS, "boots": LEATHER, "gloves": LEATHER,
    "forearm": SKIN, "neck": SKIN, "face": SKIN, "eyes": LIGHT, "hair": FIRE, "flame": FIRE,
}


def fighter(plan=FIGHTER, name="Fighter"):
    wide, deep, high = plan["size"]
    grown = growing.Grown(name, (0, -deep, plan["up"] - high), (wide, deep, plan["up"] + high), (1, 1, 3), half=True)
    step = 2 * high / 4
    lines = [plan["up"] - high + step * number for number in range(5)]
    faces = grown.block_faces
    bottom = faces(2, -1, range(2), range(2))
    top = faces(2, 1, (0,), range(2))
    shoulder = faces(0, 1, range(2), (3,))

    def outer(*levels):
        return lambda at: at.x > wide * 0.6 and any(abs(at.z - level) < 0.01 for level in levels)

    grown.choose(range(len(grown.sides)), part="shirt")
    for name, levels, by in (("waist", (lines[1], lines[2]), plan["waist"]), ("hips", (lines[0],), plan["hips"]), ("shoulders", (lines[3], lines[4]), plan["chest"])):
        grown.choose(points=outer(*levels))
        grown.mark(f"{name}_points")
        grown.move(by, 0, 0)
        grown.keep(name)
    grown.choose(points=lambda at: at.x > wide * 0.6 and abs(at.y) > 0.05)
    grown.mark("corner_points")
    grown.scale(1, plan["flat"], 1)
    grown.keep("torso")

    # The leg.
    grown.choose(bottom, part="thigh")
    grown.inset(plan["leg_gap"])
    grown.keep("leg_inset")
    first, above, below, shin = plan["leg"]
    grown.extrude(first, "thigh")
    grown.scale(plan["knee"], plan["knee"], 1)
    grown.keep("thigh")
    for bone in (above, below, shin):
        grown.extrude(bone, "shin")
    grown.scale(plan["ankle"], plan["ankle"], 1)
    grown.keep("leg")
    grown.extrude(plan["boot"], "boots")
    grown.scale(plan["sole"], plan["sole"], 1)
    grown.mark("sole")
    grown.keep("boot_plain")
    top_of_boot = min(place.z for place in grown.placed.values()) + plan["boot"]
    grown.choose(test=lambda at, normal: at.z < top_of_boot and normal.y < -0.5)
    grown.extrude(plan["foot"], "boots")
    grown.scale(1, 1, plan["toes"])
    grown.mark("toes")
    grown.keep("boots")

    # The arm.
    grown.choose(shoulder)
    grown.extrude(plan["arm_out"], "sleeve")
    grown.keep("shoulder_out")
    grown.turn(plan["arm_turn"])
    grown.scale(*[plan["arm_thick"]] * 3)
    grown.keep("shoulder")
    for number, bone in enumerate(plan["arm"]):
        grown.extrude(bone, "forearm" if number else "sleeve")
    grown.scale(*[plan["wrist"]] * 3)
    grown.keep("arm")
    for bone, wide_by in ((plan["cuff"], plan["cuff_wide"]), (plan["fist"], 1), (plan["fingers"], plan["tip"])):
        grown.extrude(bone, "gloves")
        if wide_by != 1:
            grown.scale(*[wide_by] * 3)
    grown.mark("fist")
    grown.keep("hand")

    # The neck and the head.
    grown.choose(top)
    grown.inset(plan["neck_in"], boundary=False)
    grown.keep("neck_in")
    grown.extrude(plan["neck"], "neck")
    grown.keep("neck")
    grown.extrude(plan["under"], "face")
    grown.scale(plan["jaw"], plan["jaw"], 1)
    grown.move(0, plan["chin"], 0)
    grown.keep("jaw")
    grown.extrude(plan["cheek"], "face")
    grown.scale(plan["face"], plan["face"], 1)
    low = max(place.z for place in grown.placed.values())
    grown.extrude(plan["eyes"], "face")
    grown.keep("cheeks")
    grown.extrude(plan["crown"], "hair")
    grown.scale(plan["skull"], plan["skull"], 1)
    grown.keep("head")
    peak = max(place.z for place in grown.placed.values())
    grown.choose(test=lambda at, normal: normal.y < -0.7 and low < at.z < low + plan["eyes"])
    grown.inset(plan["eye"])
    grown.move(0, plan["eye_in"], 0)
    grown.choose([face.index for face in grown.edit().faces if face.select], part="eyes")
    grown.mark("eye")
    grown.keep("eyes")
    grown.choose(test=lambda at, normal: at.z > peak - 0.005 and normal.z > 0.7)
    for number, (bone, wide_by, back) in enumerate(zip(plan["flame"], plan["flame_wide"], plan["flame_back"])):
        grown.extrude(bone, "flame")
        grown.scale(*[wide_by] * 3)
        grown.move(0, back, 0)
        grown.keep(f"flame_{number + 1}")
    grown.mark("top")
    grown.keep("flame")
    grown.finish()
    return grown
