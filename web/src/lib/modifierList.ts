import { matches } from "./search";

/** One modifier of the Modifiers page. */
export interface ModifierRow {
  /** as Blender writes it in the menu Add Modifier */
  name: string;
  does: string;
  /** the number of the lesson that teaches it, such as "11-01" */
  lesson?: string;
  /** its page in the Blender manual, after `MANUAL`. A row without a lesson must have one */
  manual?: string;
  /** other words that people type. Only the search uses this */
  also?: string;
}

export interface ModifierGroup {
  id: string;
  /** the name of the submenu */
  name: string;
  about: string;
  rows: ModifierRow[];
}

const MANUAL = "https://docs.blender.org/manual/en/5.2/";
export const manualLink = (page: string): string => `${MANUAL}${page}.html`;

const taught = (name: string, does: string, lesson: string, also?: string): ModifierRow => ({ name, does, lesson, also });
const other = (name: string, does: string, manual: string, also?: string): ModifierRow => ({ name, does, manual, also });

/**
 * All modifiers that Blender 5.2 offers for a mesh, in the order of its menu, and the ones of Grease Pencil that the lessons use.
 * `extension/tests/test_modifier_page.py` compares the names with Blender.
 */
export const MODIFIER_GROUPS: ModifierGroup[] = [
  {
    id: "generate",
    name: "Generate",
    about: "They add, remove or rebuild faces. You need these most.",
    rows: [
      taught("Array", "Repeats a piece in a row, in a circle or along a curve", "2-08", "copies fence chain"),
      other("Array (Legacy)", "The Array of older Blender versions. Take the new one", "modeling/modifiers/generate/array_legacy"),
      other("Bevel", "Rounds or cuts all sharp edges, and you can still change it later. Lesson 2-06 does it by hand", "modeling/modifiers/generate/bevel", "round chamfer"),
      taught("Boolean", "Cuts one object out of another, or joins the two", "9-02", "hole difference union"),
      other("Build", "Lets the faces appear one after another", "modeling/modifiers/generate/build", "appear"),
      other("Curve to Tube", "Makes a pipe or a cable from a curve", "modeling/modifiers/generate/curve_to_tube", "pipe cable rope"),
      taught("Decimate", "Makes a model from fewer triangles", "9-07", "reduce polygons lod"),
      other("Edge Split", "Cuts sharp edges open, so light breaks hard on them. Use Shade Auto Smooth today", "modeling/modifiers/generate/edge_split"),
      taught("Geometry Nodes", "Runs a node tree that you build yourself, such as one that scatters stones", "9-05", "scatter procedural"),
      other("Mask", "Hides a part of the mesh, chosen with a vertex group", "modeling/modifiers/generate/mask", "hide"),
      taught("Mirror", "You model one half, and it makes the other", "2-07", "symmetry"),
      other("Multiresolution", "Finer and finer levels for Sculpt Mode, and you can go back to the coarse one", "modeling/modifiers/generate/multiresolution", "sculpt detail multires"),
      other("Remesh", "Rebuilds the whole surface with faces of one size. Lesson 5-02 uses the button of Sculpt Mode", "modeling/modifiers/generate/remesh", "voxel"),
      other("Scatter on Surface", "Puts many copies of an object on a surface. Lesson 9-05 builds this with nodes", "modeling/modifiers/generate/scatter_on_surface", "grass stones"),
      other("Screw", "Turns a line around an axis: a vase, a spring or a thread", "modeling/modifiers/generate/screw", "lathe spiral bolt"),
      other("Skin", "Puts a body around bare lines: a tree or a first figure", "modeling/modifiers/generate/skin", "tree branches"),
      taught("Solidify", "Gives a thin sheet a wall", "11-01", "thickness armor"),
      taught("Subdivision Surface", "Makes a coarse model round and smooth", "2-09", "subsurf smooth"),
      other("Triangulate", "Turns all faces into triangles, as a game does", "modeling/modifiers/generate/triangulate"),
      other("Weld", "Joins points that lie close together", "modeling/modifiers/generate/weld", "merge by distance"),
      other("Wireframe", "Turns each edge into a bar: a cage or a grille", "modeling/modifiers/generate/wireframe", "cage grid"),
    ],
  },
  {
    id: "deform",
    name: "Deform",
    about: "They move the points that are there. If a model has too few points, it can't bend.",
    rows: [
      taught("Armature", "Lets bones move the mesh. Ctrl + P adds it for you", "6-02", "rig bones skeleton"),
      other("Cast", "Pushes a shape toward a ball, a cylinder or a cube", "modeling/modifiers/deform/cast", "sphere"),
      other("Curve", "Bends a model along a curve: a road, a snake or a rail", "modeling/modifiers/deform/curve", "path road"),
      other("Displace", "Moves points in and out by a texture: a rough rock or a hilly ground", "modeling/modifiers/deform/displace", "rock noise height"),
      other("Hook", "Ties some points to another object, which pulls them along", "modeling/modifiers/deform/hooks"),
      other("Laplacian Deform", "You move a few points, and the rest follows without losing its detail", "modeling/modifiers/deform/laplacian_deform"),
      taught("Lattice", "Bends a whole model with a few points of a cage", "11-02", "cage bend"),
      other("Mesh Deform", "Like Lattice, but the cage is a mesh in any form", "modeling/modifiers/deform/mesh_deform", "cage"),
      taught("Shrinkwrap", "Lays a mesh onto the surface of another", "5-04", "retopology project"),
      taught("Simple Deform", "Twists, bends, tapers or stretches a model", "11-03"),
      other("Smooth", "Evens out bumps. The model gets a bit smaller", "modeling/modifiers/deform/smooth"),
      other("Smooth Corrective", "Repairs dents that bones make at elbows and knees", "modeling/modifiers/deform/corrective_smooth", "corrective smooth"),
      other("Smooth Laplacian", "Evens out noise and keeps the shape better than Smooth", "modeling/modifiers/deform/laplacian_smooth", "laplacian smooth scan"),
      other("Surface Deform", "Lets a mesh follow the surface of another: buttons on a cloth", "modeling/modifiers/deform/surface_deform"),
      other("Warp", "Pulls a part of the mesh from one object to another", "modeling/modifiers/deform/warp"),
      other("Wave", "Sends waves over a surface", "modeling/modifiers/deform/wave", "water ripple"),
    ],
  },
  {
    id: "normals",
    name: "Normals",
    about: "They change only how light falls on the faces, not the form.",
    rows: [
      other("Normal Edit", "Lets all faces look away from one point, for example in the crown of a tree", "modeling/modifiers/normals/normal_edit"),
      other("Smooth by Angle", "Smooth light, but hard at sharp edges. Shade Auto Smooth adds it", "modeling/modifiers/normals/smooth_by_angle", "auto smooth"),
      other("Weighted Normal", "Large faces look flat and only the bevels look round. Good for weapons and machines", "modeling/modifiers/normals/weighted_normal", "bevel shading"),
    ],
  },
  {
    id: "physics",
    name: "Physics",
    about: "You add most of them in the Physics tab, and they show up here.",
    rows: [
      taught("Cloth", "Makes a sheet soft: a cape, a flag or a curtain", "12-02", "cape flag fabric simulation"),
      taught("Collision", "Stops cloth and particles at this object", "12-02"),
      other("Dynamic Paint", "One object leaves traces on another: footprints or wet spots", "physics/dynamic_paint/introduction", "footprints"),
      other("Explode", "Breaks a mesh into its faces, which fly away with particles", "modeling/modifiers/physics/explode"),
      taught("Fluid", "Water in lesson 12-03, smoke and fire in lesson 12-04", "12-03", "liquid simulation"),
      other("Ocean", "A sea with waves that moves", "modeling/modifiers/physics/ocean", "sea water waves"),
      other("Particle Instance", "Puts a mesh at the place of each particle", "modeling/modifiers/physics/particle_instance"),
      other("Particle System", "Sends out particles or hair: sparks, rain or fur", "physics/particles/introduction", "hair sparks rain"),
      other("Soft Body", "Makes a thing wobble like jelly", "physics/soft_body/introduction", "jelly"),
    ],
  },
  {
    id: "edit",
    name: "Edit",
    about: "They change data such as weights and UV maps. A beginner hardly ever needs them.",
    rows: [
      other("Data Transfer", "Copies weights, UV maps or normals from one mesh to another", "modeling/modifiers/modify/data_transfer", "weights transfer"),
      other("Mesh Cache", "Plays a movement that another program saved", "modeling/modifiers/modify/mesh_cache"),
      other("Mesh Sequence Cache", "Plays a movement from an Alembic or USD file", "modeling/modifiers/modify/mesh_sequence_cache", "alembic usd"),
      other("UV Project", "Throws a picture onto a model like a slide projector", "modeling/modifiers/modify/uv_project"),
      other("UV Warp", "Moves or turns the UV map, for a texture that glides", "modeling/modifiers/modify/uv_warp"),
      other("Vertex Weight Edit", "Changes all weights of a vertex group", "modeling/modifiers/modify/weight_edit"),
      other("Vertex Weight Mix", "Mixes the weights of two vertex groups", "modeling/modifiers/modify/weight_mix"),
      other("Vertex Weight Proximity", "Sets weights by how near another object is", "modeling/modifiers/modify/weight_proximity"),
    ],
  },
  {
    id: "grease-pencil",
    name: "Grease Pencil",
    about: "A drawing has modifiers of its own. These are the ones in the lessons.",
    rows: [
      taught("Line Art", "Draws the outlines of a model by itself, like a comic", "13-03", "outline contour ink"),
      taught("Thickness", "Makes lines thicker or thinner, also from start to end", "13-02", "stroke width"),
    ],
  },
];

/** The groups with only the rows that fit what the learner typed. `titles` maps "2-05" to a title. */
export function findModifiers(typed: string, titles: Record<string, string> = {}): ModifierGroup[] {
  const fits = (group: ModifierGroup, one: ModifierRow) => matches(typed, `${group.name} ${one.name} ${one.does} ${one.also ?? ""} ${one.lesson ?? ""} ${titles[one.lesson ?? ""] ?? ""}`);
  return MODIFIER_GROUPS.map((group) => ({ ...group, rows: group.rows.filter((one) => fits(group, one)) })).filter((group) => group.rows.length > 0);
}
