// Copies lessons/ (the only source) into web/ and extension/.
//   node scripts/sync-lessons.mjs          write the copies
//   node scripts/sync-lessons.mjs --check  write nothing, exit 1 if a copy or the extension zip is stale
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { staleZipFiles } from "./extension-zip.mjs";

const SITE_LESSONS = "web/src/generated/lessons.json";
const SITE_ASSETS = "web/public/lessons";
const EXTENSION_LESSONS = "extension/blearn/lessons";
const EXTENSION_CONFIG = "extension/blearn/config.json";

// Everything inside these folders is generated, so files without a source are deleted.
const GENERATED_DIRS = [SITE_ASSETS, EXTENSION_LESSONS];

const isText = (value) => typeof value === "string" && value.trim() !== "";
const isFileName = (value, extension) =>
  isText(value) && /^[\w.-]+$/.test(value) && value.endsWith(extension);
/** Adds a problem for a text whose lines the page would show with a gap, or as a list that is none. */
const requireLines = (text, name, problems) => {
  if (isText(text) && text.split("\n").some((line) => !isText(line) || line !== line.trim())) problems.push(`${name} has an empty line, or a space around one`);
};
/** The most actions a hotspot's `make` can have. */
const MAX_ACTIONS = 5;
/** What a shape or a group of faces in a build.json can be called. */
const isShapeName = (value) => isText(value) && /^[a-z0-9_]+$/.test(value);
/** The modes a step or an action can be in. */
const MODES = ["object", "edit", "paint", "sculpt", "draw", "pose", "weight", "unity"];
/** The modes in which a brush works and nothing is selected. */
const BRUSH_MODES = ["paint", "sculpt", "draw"];
/** Not a mode of Blender: the learner works in Unity, where the site shows nothing as selected. */
const UNITY = "unity";
/** The modes in which a step has nothing to select. */
const BARE_MODES = [...BRUSH_MODES, UNITY];
/** The modes that need a rig. In them, and in Edit Mode of a build with a rig, a step selects bones. */
const RIG_MODES = ["pose", "weight"];
const MODE_NAMES = { object: "Object Mode", edit: "Edit Mode", paint: "Texture Paint", sculpt: "Sculpt Mode", draw: "Draw Mode", pose: "Pose Mode", weight: "Weight Paint", unity: "Unity" };
/** What a click can select in Edit Mode. */
const SELECT_MODES = ["vertex", "edge", "face"];
/** The maps of a build.json that name groups, with the select modes that can hold what is in them. */
const GROUP_MODES = { groups: SELECT_MODES, edgeGroups: ["edge", "vertex"], vertexGroups: ["vertex"] };
/** Camera positions a step can ask for. Leaving `view` out means the default one. */
const STEP_VIEWS = ["below", "front", "right", "top", "bottom"];
/** Camera positions an action can ask for. It names both, because what it leaves out carries over. */
const ACTION_VIEWS = ["above", ...STEP_VIEWS];
const OBJECT_NAME = "the name of an object, made of a-z, 0-9 and _";
const isPoint = (value) =>
  Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);

const OUTLINER_KINDS = ["scene", "collection", "mesh", "camera", "light", "armature", "empty"];
const OUTLINER_KEYS = ["name", "kind", "depth", "selected", "active", "folded", "hidden", "point"];

/** The problems in the lines of an Outliner. That they are what Blender shows is proven by the solution script. */
function outlinerProblems(rows, where) {
  if (!Array.isArray(rows) || rows.length === 0) return [`${where}outliner must be a list of lines`];
  const problems = [];
  rows.forEach((row, index) => {
    const line = `${where}outliner[${index}]`;
    if (!isText(row?.name)) return problems.push(`${line}.name must be non-empty text`);
    if (rows.findIndex((other) => other?.name === row.name) !== index) problems.push(`${line}.name is there twice`);
    if (!OUTLINER_KINDS.includes(row.kind)) problems.push(`${line}.kind must be one of: ${OUTLINER_KINDS.join(", ")}`);
    if ((row.kind === "scene") !== (index === 0)) problems.push(`${line}: the first line, and no other, must be the scene`);
    const deepest = index === 0 ? 0 : rows[index - 1]?.depth + 1;
    if (!Number.isInteger(row.depth) || row.depth < Math.min(index, 1) || row.depth > deepest) problems.push(`${line}.depth must be a whole number that fits the line above`);
    for (const key of ["selected", "active", "folded"]) if (row[key] !== undefined && row[key] !== true) problems.push(`${line}.${key} must be true or left out`);
    if (row.active && !row.selected) problems.push(`${line} is active and not selected`);
    if ((row.folded || row.hidden === "tick" || ["arrow", "tick"].includes(row.point)) && row.kind !== "collection") problems.push(`${line}: only a collection has an arrow or a tick box here`);
    if (row.folded && rows[index + 1]?.depth > row.depth) problems.push(`${line} is folded, so no line can be under it`);
    if (row.hidden !== undefined && !["eye", "tick"].includes(row.hidden)) problems.push(`${line}.hidden must be one of: eye, tick`);
    if (row.point !== undefined && !["name", "arrow", "eye", "tick"].includes(row.point)) problems.push(`${line}.point must be one of: name, arrow, eye, tick`);
    for (const key of Object.keys(row)) if (!OUTLINER_KEYS.includes(key)) problems.push(`${line} has a ${key}, which no line has`);
  });
  return problems;
}

const STEP_KEYS = ["id", "text", "key", "menu", "model", "mode", "selectMode", "select", "active", "view", "turn", "pan", "closeup", "inwards", "download", "render", "clip", "graph", "outliner", "panel", "nodes", "animator", "uv", "seconds", "timeline"];
const ACTION_KEYS = ["text", "keys", "model", "mode", "selectMode", "select", "active", "view", "closeup", "inwards", "uv", "seconds", "main", "together"];
/** A misspelled field would do nothing on the page, and nobody would hear of it. */
const unknownKeys = (part, where, keys) => (isObject(part) ? Object.keys(part).filter((key) => !keys.includes(key)).map((key) => `${where}${key} is not a field that the site knows here`) : []);

const NODE_TYPES = ["color", "value", "vector", "shader", "geometry", "rotation", "boolean", "integer", "object", "text"];

/** The problems in a picture of nodes. That it is what Blender has is proven by the solution script. */
function nodeProblems(picture, where) {
  if (!Array.isArray(picture?.nodes) || picture.nodes.length === 0 || !Array.isArray(picture.wires)) return [`${where}nodes needs a list of nodes and a list of wires`];
  const problems = [];
  const { nodes, wires, point = [], path } = picture;
  if (path !== undefined && !(Array.isArray(path) && path.length === 3 && path.every(isText))) problems.push(`${where}nodes.path must be the names of an object, a modifier and a node group`);
  if (!Array.isArray(point)) return [`${where}nodes.point must be a list, or left out`];
  const known = (name) => nodes.find((node) => node?.name === name);
  nodes.forEach((node, index) => {
    const at = `${where}nodes.nodes[${index}]`;
    if (!isText(node?.name) || !Array.isArray(node.rows) || node.rows.length === 0) return problems.push(`${at} needs a name and rows`);
    if (known(node.name) !== node) problems.push(`${at}.name is there twice`);
    if (!(Array.isArray(node.at) && node.at.length === 2 && node.at.every(Number.isFinite))) problems.push(`${at}.at must be two numbers`);
    if (node.tint !== undefined && !["geometry", "input", "converter"].includes(node.tint)) problems.push(`${at}.tint must be one of: geometry, input, converter`);
    node.rows.forEach((row, number) => {
      const line = `${at}.rows[${number}]`;
      if (!isText(row?.name)) problems.push(`${line}.name must be non-empty text`);
      if (row?.side !== undefined && !["in", "out", "both"].includes(row.side)) problems.push(`${line}.side must be one of: in, out, both`);
      if ((row?.side !== undefined) !== NODE_TYPES.includes(row?.type)) problems.push(`${line} needs a side and a type, or neither`);
      if (row?.color !== undefined && !isHex(row.color)) problems.push(`${line}.color must be a Hex code such as #7A7D82`);
      if (row?.shape !== undefined && !["bar", "diamond"].includes(row.shape)) problems.push(`${line}.shape must be one of: bar, diamond`);
      if (row?.numbers !== undefined && !(Array.isArray(row.numbers) && row.numbers.every(isText))) problems.push(`${line}.numbers must be a list of texts`);
      if (row?.stops === undefined) return;
      const good = Array.isArray(row.stops) && row.stops.length > 0 && row.stops.every((stop) => Array.isArray(stop) && stop[0] >= 0 && stop[0] <= 1 && isHex(stop[1]));
      if (!good) problems.push(`${line}.stops must be a list of places from 0 to 1, each with a Hex code`);
      else if (!row.stops[row.chosen]) problems.push(`${line}.chosen must be the number of a stop`);
    });
  });
  if (problems.length > 0) return problems;
  const has = (name, row, side) => known(name)?.rows.some((one) => one.name === row && (one.side === side || one.side === "both"));
  wires.forEach((wire, index) => {
    if (!(Array.isArray(wire) && wire.length === 4 && has(wire[0], wire[1], "out") && has(wire[2], wire[3], "in"))) problems.push(`${where}nodes.wires[${index}] must go from an output to an input that the picture shows`);
  });
  const single = wires.filter((wire) => !known(wire?.[2])?.rows.some((row) => row.name === wire[3] && row.many));
  if (new Set(single.map((wire) => `${wire[2]} ${wire[3]}`)).size !== single.length) problems.push(`${where}nodes.wires: two wires end at one input`);
  point.forEach((target, index) => {
    const node = Array.isArray(target) ? known(target[0]) : undefined;
    const stops = node?.rows.find((row) => row.stops)?.stops ?? [];
    const spots = [undefined, ...(node?.rows.filter((row) => !row.stops).map((row) => row.name) ?? []), ...(stops.length ? ["Pos", "Stop color", ...stops.map((_, i) => `Stop ${i}`)] : [])];
    if (!node || !spots.includes(target[1])) problems.push(`${where}nodes.point[${index}] is not in the picture`);
  });
  return problems;
}

/** The problems in a picture of Unity's Animator window. That it fits the text and the script is proven by the solution script. */
function animatorProblems({ animator: picture, mode, nodes, timeline }, where) {
  const at = `${where}animator`;
  if (!Array.isArray(picture?.states)) return [`${at} needs a list of states`];
  const problems = [];
  const { states, parameters, arrows = [], point = [] } = picture;
  if (mode !== UNITY) problems.push(`${at} is for a step in Unity`);
  if (nodes !== undefined || timeline !== undefined) problems.push(`${at} stands in the place of another editor`);
  const onlyKeys = (part, line, keys) => {
    for (const key of Object.keys(part)) if (!keys.includes(key)) problems.push(`${line} has a ${key}, which is not in the picture`);
    if (part.point !== undefined && part !== picture && part.point !== true) problems.push(`${line}.point must be true or left out`);
  };
  const named = (list, name, keys) =>
    list.forEach((part, index) => {
      const line = `${at}.${name}[${index}]`;
      if (!isText(part?.name)) return problems.push(`${line}.name must be non-empty text`);
      if (list.findIndex((other) => other?.name === part.name) !== index) problems.push(`${line}.name is there twice`);
      onlyKeys(part, line, keys);
    });
  onlyKeys(picture, at, ["states", "parameters", "arrows", "point"]);
  named(states, "states", ["name", "point"]);
  if (parameters !== undefined && !Array.isArray(parameters)) return [...problems, `${at}.parameters must be a list, or left out`];
  named(parameters ?? [], "parameters", ["name", "kind", "point"]);
  parameters?.forEach((parameter, index) => {
    if (!["Bool", "Trigger"].includes(parameter?.kind)) problems.push(`${at}.parameters[${index}].kind must be one of: Bool, Trigger`);
  });
  if (!Array.isArray(arrows)) return [...problems, `${at}.arrows must be a list, or left out`];
  const isState = (name) => states.some((state) => state?.name === name);
  arrows.forEach((arrow, index) => {
    const line = `${at}.arrows[${index}]`;
    if (!(isObject(arrow) && (arrow.from === "Any State" || isState(arrow.from)) && isState(arrow.to) && arrow.from !== arrow.to)) return problems.push(`${line} must go from a state or Any State to another state`);
    onlyKeys(arrow, line, ["from", "to", "when", "is", "exit", "point"]);
    if (arrows.findIndex((other) => other?.from === arrow.from && other?.to === arrow.to) !== index) problems.push(`${line} is there twice`);
    if (arrow.exit !== undefined && arrow.exit !== true) problems.push(`${line}.exit must be true or left out`);
    // Unity ignores an arrow that has neither.
    if (arrow.when === undefined && !arrow.exit) problems.push(`${line} needs a condition or an exit time`);
    const kind = parameters?.find((parameter) => parameter?.name === arrow.when)?.kind;
    if (arrow.when !== undefined && kind === undefined) problems.push(`${line}.when must be one of the parameters`);
    else if (typeof arrow.is !== (kind === "Bool" ? "boolean" : "undefined")) problems.push(`${line}.is must be true or false for a Bool, and left out for all others`);
  });
  const spots = ["Any State", ...(parameters ? ["Parameters", "plus"] : [])];
  if (!Array.isArray(point) || !point.every((spot) => spots.includes(spot))) problems.push(`${at}.point must be a list of: ${spots.join(", ")}`);
  return problems;
}

const PANEL_TABS = ["Modifiers", "Bone Constraints", "Bone", "Data", "Output", "Inspector", "Render", "World", "Object", "Export FBX", "Material", "Physics", "Scene", "Texture"];
/** Blender gives the Data tab another picture for each kind of object. */
const DATA_KINDS = ["camera", "light", "armature", "mesh", "curve", "lattice", "empty", "image", "greasepencil"];
/** What a row of a panel can hold, and what may stand beside it. */
const PANEL_ROWS = {
  header: ["inside", "closed", "tick", "list"],
  button: [],
  more: [],
  buttons: ["label", "on", "stacked"],
  menu: ["label", "is", "plus"],
  object: ["label"],
  bone: ["label"],
  group: ["label"],
  number: ["label", "name", "tick"],
  tick: ["label", "name", "warning"],
  typed: ["label"],
  xyz: ["label"],
  item: ["chosen"],
  plus: [],
  slots: ["chosen"],
  layers: ["chosen"],
  material: ["users"],
  texture: ["users"],
  color: ["label"],
  node: ["label"],
  action: ["shield"],
  slot: [],
};
/** What only some tabs have. */
const TABS_WITH = {
  list: ["Inspector"],
  is: ["Inspector"],
  typed: ["Inspector"],
  xyz: ["Inspector"],
  item: ["Inspector", "Object"],
  plus: ["Inspector", "Export FBX"],
  action: ["Object"],
  slot: ["Object"],
  slots: ["Material"],
  layers: ["Data"],
  material: ["Material"],
  texture: ["Modifiers", "Texture"],
};

/** What is wrong with a row that the Material tab has, or one with a texture, and what can have a ring in it. The other rows have no such list. */
function materialRow(row, line) {
  const problems = [];
  if (row.color !== undefined && !isHex(row.color)) problems.push(`${line}.color must be a color such as #C94B32`);
  if (row.node !== undefined && !isText(row.node)) problems.push(`${line}.node must be non-empty text`);
  if (row.color !== undefined || row.node !== undefined) return { problems, points: [true, "dot"] };
  if (row.slots === undefined && row.material === undefined && row.texture === undefined) return { problems };
  if (row.slots === undefined) {
    const kind = row.material === undefined ? "texture" : "material";
    if (typeof row[kind] !== "string") problems.push(`${line}.${kind} must be text`);
    if (row.users !== undefined && !(row[kind] && Number.isInteger(row.users) && row.users > 1)) problems.push(`${line}.users must be a whole number above 1, and only a ${kind} has it`);
    return { problems, points: row[kind] ? ["name", ...(row.users ? ["users"] : [])] : ["New"] };
  }
  if (!Array.isArray(row.slots) || !row.slots.every((slot) => typeof slot?.name === "string" && (slot.color === undefined || isHex(slot.color)))) {
    problems.push(`${line}.slots must be a list, and each needs a name and may have a color such as #C94B32`);
    return { problems, points: [] };
  }
  if (row.slots.length ? !(Number.isInteger(row.chosen) && row.slots[row.chosen]) : row.chosen !== undefined) problems.push(`${line}.chosen must be the place of one of the slots, counted from 0`);
  return { problems, points: ["plus", "minus", ...row.slots.map((slot) => slot.name).filter(Boolean)] };
}

/** The same for the list of layers of a drawing. Its rings are its small buttons, the name of a layer, and the eye of one. */
function layersRow(row, line) {
  if (row.layers === undefined) return { problems: [] };
  if (!Array.isArray(row.layers) || !row.layers.length || !row.layers.every((layer) => isText(layer?.name) && [undefined, true].includes(layer.hidden))) return { problems: [`${line}.layers must be a list, and each needs a name and may be hidden`], points: [] };
  const problems = Number.isInteger(row.chosen) && row.layers[row.chosen] ? [] : [`${line}.chosen must be the place of one of the layers, counted from 0`];
  return { problems, points: ["plus", "minus", "up", "down", ...row.layers.flatMap(({ name }) => [name, `the eye of ${name}`])] };
}

/** What can have a ring in a row of a panel. */
function pointsOf(kind, row, tab) {
  if (kind === "more" || kind === "slot") return [];
  if (kind === "action") return row.action ? ["list", "name", "shield", "X"] : ["list"];
  if (kind === "menu") return row.plus ? [true, "plus"] : [true];
  if (kind !== "header") return [true, ...(Array.isArray(row.buttons) ? row.buttons : [])];
  const box = row.tick === undefined ? [] : [true];
  // In Unity a click on a title opens it.
  if (tab === "Inspector") return row.list ? box : [true];
  // The title of a modifier or a constraint has small buttons in it. Another title has only its box and its arrow.
  return [...box, ...(!row.inside && ["Modifiers", "Bone Constraints"].includes(tab) ? ["menu", "cage", "dots"] : []), "arrow"];
}

/** The problems in a panel of the Properties editor, of the export window or of Unity's Inspector. That the first two are what Blender has is proven by the solution script. */
function panelProblems(panel, where) {
  if (!Array.isArray(panel?.rows) || panel.rows.length === 0) return [`${where}panel needs a tab and a list of rows`];
  const problems = [];
  if (!PANEL_TABS.includes(panel.tab)) problems.push(`${where}panel.tab must be one of: ${PANEL_TABS.join(", ")}`);
  for (const key of ["point", "before"]) if (panel[key] !== undefined && panel[key] !== true) problems.push(`${where}panel.${key} must be true or left out`);
  for (const key of Object.keys(panel)) if (!["tab", "kind", "of", "point", "before", "rows"].includes(key)) problems.push(`${where}panel has a ${key}, which no panel has`);
  if (panel.tab === "Data" ? !DATA_KINDS.includes(panel.kind) : panel.kind !== undefined) problems.push(`${where}panel.kind must be one of: ${DATA_KINDS.join(", ")}, and only the Data tab has it`);
  const inspector = panel.tab === "Inspector";
  if (panel.of !== undefined && !(inspector && isText(panel.of))) problems.push(`${where}panel.of must be text, and only the Inspector has it`);
  panel.rows.forEach((row, index) => {
    const line = `${where}panel.rows[${index}]`;
    const kind = Object.keys(PANEL_ROWS).find((key) => row?.[key] !== undefined);
    if (!kind) return problems.push(`${line} must have one of: ${Object.keys(PANEL_ROWS).join(", ")}`);
    for (const key of Object.keys(row)) if (![kind, "point", ...PANEL_ROWS[kind]].includes(key)) problems.push(`${line} has ${kind} and also ${key}`);
    for (const [key, tabs] of Object.entries(TABS_WITH)) if (row[key] !== undefined && !tabs.includes(panel.tab)) problems.push(`${line}.${key} is only in the ${tabs.join(" or the ")}`);
    for (const key of ["header", "button", "label", "name", "menu", "number", "is", "item", "slot"]) if (row[key] !== undefined && !isText(row[key])) problems.push(`${line}.${key} must be non-empty text`);
    // These fields can be empty.
    for (const key of ["object", "bone", "group", "typed", "action"]) if (row[key] !== undefined && typeof row[key] !== "string") problems.push(`${line}.${key} must be text`);
    const material = materialRow(row, line);
    const layers = layersRow(row, line);
    problems.push(...material.problems, ...layers.problems);
    for (const key of ["more", "inside", "closed", "list", "chosen", "plus", "stacked", "warning"]) if (!(key === "chosen" && ["slots", "layers"].includes(kind)) && row[key] !== undefined && row[key] !== true) problems.push(`${line}.${key} must be true or left out`);
    if (row.xyz !== undefined && !(Array.isArray(row.xyz) && row.xyz.length === 3 && row.xyz.every(isText))) problems.push(`${line}.xyz must be three numbers, each as text`);
    if (row.tick !== undefined && typeof row.tick !== "boolean") problems.push(`${line}.tick must be true or false`);
    if (kind === "buttons" && !(Array.isArray(row.buttons) && row.buttons.every(isText) && Array.isArray(row.on) && row.on.every((name) => row.buttons.includes(name)))) problems.push(`${line} needs a list of buttons, and a list of those that are on`);
    if (kind === "action" && typeof row.shield !== (row.action ? "boolean" : "undefined")) problems.push(`${line}.shield must be true or false, and left out when there is no action`);
    const points = material.points ?? layers.points ?? pointsOf(kind, row, panel.tab);
    const pointed = [row.point].flat();
    if (row.point !== undefined && !(pointed.length > 0 && pointed.every((point) => points.includes(point)))) problems.push(`${line}.point ${points.length ? `must be one of: ${points.join(", ")}` : "has nothing to point at"}`);
    if (kind === "more" && panel.rows[index + 1]?.more) problems.push(`${line} is there twice in a row`);
  });
  if (!panel.point && !panel.rows.some((row) => row?.point)) problems.push(`${where}panel points at nothing`);
  return problems;
}

/** The problems in what the UV Editor shows. `validateLessonBuild` checks that the build has the map and the image. */
function uvProblems(uv, where) {
  if (uv === undefined) return [];
  if (uv === null || typeof uv !== "object" || Array.isArray(uv)) return [`${where}uv must be an object, empty for an empty UV Editor`];
  const problems = [];
  for (const key of ["map", "image"]) if (uv[key] !== undefined && !isShapeName(uv[key])) problems.push(`${where}uv.${key} must be a name made of a-z, 0-9 and _`);
  if (uv.stretch !== undefined && (uv.stretch !== true || uv.map === undefined)) problems.push(`${where}uv.stretch must be true, together with a map, or left out`);
  for (const key of Object.keys(uv)) if (!["map", "image", "stretch"].includes(key)) problems.push(`${where}uv has a ${key}, which the UV Editor does not show`);
  return problems;
}

const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const FRAME_FIELDS = ["frame", "start", "end"];
/** The problems in the picture of the Timeline or the Graph Editor under the model. */
function timelineProblems({ timeline: picture, clip, graph }, where) {
  const at = `${where}timeline`;
  if (!isObject(picture)) return [`${at} must be an object`];
  const problems = [];
  const diamonds = ({ keys = [], selected = [], holds = [] }, line) => {
    const inOrder = Array.isArray(keys) && keys.every((frame, i) => Number.isInteger(frame) && (i === 0 || frame > keys[i - 1]));
    if (!inOrder) return problems.push(`${line}.keys must be whole frames in order`);
    if (!Array.isArray(selected) || !selected.every((frame) => keys.includes(frame))) problems.push(`${line}.selected must be some of its keys`);
    if (!Array.isArray(holds) || !holds.every((hold) => Array.isArray(hold) && hold.length === 2 && keys.includes(hold[0]) && keys[keys.indexOf(hold[0]) + 1] === hold[1])) problems.push(`${line}.holds must each go from a key to the next one`);
  };
  if (!Array.isArray(picture.keys)) problems.push(`${at}.keys must be a list`);
  diamonds(picture, at);
  if (graph) {
    if (FRAME_FIELDS.some((key) => picture[key] !== undefined)) problems.push(`${at}: the Graph Editor has no fields for the frames`);
    if (!picture.rows) problems.push(`${at}.rows is missing, and the Graph Editor has its list at the left`);
  } else {
    if (!(Number.isInteger(picture.start) && Number.isInteger(picture.end) && picture.start < picture.end)) problems.push(`${at} needs a start and an end after it`);
    if (clip === undefined ? !Number.isInteger(picture.frame) : picture.frame !== undefined) problems.push(`${at}.frame must be a whole frame, and with a clip it must be left out`);
  }
  if (picture.rows !== undefined && !(Array.isArray(picture.rows) && picture.rows.length > 0)) problems.push(`${at}.rows must be a list of lines, or left out`);
  else
    picture.rows?.forEach((row, index) => {
      const line = `${at}.rows[${index}]`;
      if (row?.axis && picture.rows.some((other, before) => before < index && other?.axis && other.name === row.name)) problems.push(`${line}: there is a curve named ${row.name} already`);
      if (!isText(row?.name) || !Number.isInteger(row.depth) || row.depth < 0) return problems.push(`${line} needs a name and a depth`);
      if ((row.axis === undefined) !== (typeof row.open === "boolean") || !["x", "y", "z", undefined].includes(row.axis)) problems.push(`${line} needs an axis, or open as true or false`);
      if (![undefined, "arrow", "name"].includes(row.point) || (row.point === "arrow" && row.axis)) problems.push(`${line}.point must be its arrow, if it has one, or its name`);
      diamonds(row, line);
    });
  const { markers } = picture;
  if (markers !== undefined && !(!graph && Array.isArray(markers) && markers.length > 0 && markers.every((marker) => isText(marker?.name) && Number.isInteger(marker.frame)))) problems.push(`${at}.markers must be a list of names with a whole frame, and only in the Timeline`);
  const spots = [...(graph ? [] : ["start", "end", "frame", "playhead", "view", ...(picture.markers ? ["marker"] : [])]), ...(Array.isArray(picture.keys) ? picture.keys : [])];
  if (picture.point !== undefined && !(Array.isArray(picture.point) && picture.point.every((spot) => spots.includes(spot)))) problems.push(`${at}.point is not in the picture`);
  return problems;
}

/** The problems in the actions that make a part. `validateLessonBuild` checks the shapes and groups they name. */
function makeProblems(make) {
  if (!Array.isArray(make) || make.length < 1 || make.length > MAX_ACTIONS) {
    return [`make must be a list of 1 to ${MAX_ACTIONS} actions`];
  }
  const problems = [];
  make.forEach((action, index) => {
    const where = `make[${index}].`;
    problems.push(...unknownKeys(action, where, ACTION_KEYS));
    if (!isText(action?.text)) problems.push(`${where}text must be non-empty text`);
    if (action?.keys !== undefined && !(Array.isArray(action.keys) && action.keys.every(isText))) {
      problems.push(`${where}keys must be a list of non-empty text`);
    }
    for (const [key, allowed] of [["mode", MODES], ["selectMode", SELECT_MODES], ["view", ACTION_VIEWS]]) {
      if (action?.[key] !== undefined && !allowed.includes(action[key])) {
        problems.push(`${where}${key} must be one of: ${allowed.join(", ")}`);
      }
    }
    if (action?.active !== undefined && !isShapeName(action.active)) problems.push(`${where}active must be ${OBJECT_NAME}`);
    if (action?.together !== undefined && action.together !== true) problems.push(`${where}together must be true or left out`);
    if (action?.seconds !== undefined && !(Number.isFinite(action.seconds) && action.seconds > 0)) {
      problems.push(`${where}seconds must be a number above 0`);
    }
    problems.push(...uvProblems(action?.uv, where));
  });
  if (make.filter((action) => action?.main === true).length !== 1) {
    problems.push("make must have exactly one action with main: true");
  }
  return problems;
}

/**
 * Returns every problem found in a lesson on its own. An empty array means it is valid.
 * `validateLessonBuild` checks what it says about its build.json.
 */
export function validateLesson(lesson) {
  if (lesson === null || typeof lesson !== "object" || Array.isArray(lesson)) {
    return ["lesson must be a JSON object"];
  }
  const problems = [];

  const requireText = (object, where, keys) => {
    for (const key of keys) {
      if (!isText(object?.[key])) problems.push(`${where}${key} must be non-empty text`);
    }
  };
  const optionalText = (object, where, keys) =>
    requireText(object, where, keys.filter((key) => object?.[key] !== undefined));
  const requireModel = (value, where) => {
    if (!isShapeName(value)) problems.push(`${where} must be a shape name made of a-z, 0-9 and _`);
  };
  const requireList = (key) => {
    if (Array.isArray(lesson[key]) && lesson[key].length > 0) return lesson[key];
    problems.push(`${key} must be a non-empty list`);
    return [];
  };
  const requireUniqueIds = (key, list) => {
    const ids = list.map((item) => item?.id).filter(isText);
    for (const id of new Set(ids.filter((id, index) => ids.indexOf(id) !== index))) {
      problems.push(`${key} id "${id}" is used more than once`);
    }
  };

  requireText(lesson, "", ["title", "why", "exercise"]);
  requireLines(lesson.exercise, "exercise", problems);
  if (!isText(lesson.id) || !/^[a-z0-9-]+$/.test(lesson.id)) {
    problems.push("id must use only a-z, 0-9 and -");
  }
  for (const key of ["level", "order"]) {
    if (!Number.isInteger(lesson[key])) problems.push(`${key} must be a whole number`);
  }
  if (!isText(lesson.manual) || !lesson.manual.startsWith("https://docs.blender.org/manual/")) {
    problems.push("manual must link to a Blender Manual page");
  }
  requireModel(lesson.goal?.model, "goal.model");
  requireText(lesson.goal, "goal.", ["caption"]);
  if (lesson.goal?.dashesUntil !== undefined && !(Array.isArray(lesson.steps) && lesson.steps.some((step) => step?.id === lesson.goal.dashesUntil))) {
    problems.push("goal.dashesUntil must be the id of a step, or left out");
  }
  const optionalRender = (render, where) => {
    if (render === undefined) return;
    if (!isFileName(render?.file, ".webp")) problems.push(`${where}.file must be a .webp file name`);
    requireText(render, `${where}.`, ["label"]);
  };
  optionalRender(lesson.goal?.render, "goal.render");
  problems.push(...uvProblems(lesson.goal?.uv, "goal."));
  optionalRender(lesson.exerciseRender, "exerciseRender");
  if (lesson.starter !== undefined && !isFileName(lesson.starter, ".blend")) {
    problems.push("starter must be a .blend file name");
  }
  if (lesson.exerciseContinues !== undefined && (lesson.exerciseContinues !== true || lesson.starter === undefined)) {
    problems.push("exerciseContinues must be true, in a lesson with a starter, or left out");
  }
  if (lesson.exerciseFromNothing !== undefined && (lesson.exerciseFromNothing !== true || lesson.starter === undefined || lesson.exerciseContinues !== undefined)) {
    problems.push("exerciseFromNothing must be true, in a lesson with a starter and without exerciseContinues, or left out");
  }
  const files = lesson.exerciseDownloads;
  if (files !== undefined && !(Array.isArray(files) && files.length > 0 && files.every((file) => isFileName(file, ".png")) && new Set(files).size === files.length)) {
    problems.push("exerciseDownloads must be a list of different .png file names, or left out");
  }
  if (lesson.exerciseModel !== undefined) requireModel(lesson.exerciseModel, "exerciseModel");
  const optionalClip = (shown, where, key = "clip") => {
    if (shown?.[key] !== undefined && !isShapeName(shown[key])) problems.push(`${where}${key} must be the name of a clip, made of a-z, 0-9 and _`);
    if (key === "clip" && shown?.graph !== undefined && (shown.graph !== true || shown.clip === undefined)) problems.push(`${where}graph must be true, together with a clip, or left out`);
  };
  optionalClip(lesson.goal, "goal.");
  optionalClip(lesson, "", "exerciseClip");
  if (lesson.exerciseClip !== undefined && lesson.exerciseModel === undefined) problems.push("exerciseClip needs an exerciseModel");

  const steps = requireList("steps");
  steps.forEach((step, index) => {
    const where = `steps[${index}].`;
    requireText(step, where, ["id", "text"]);
    requireLines(step.text, `${where}text`, problems);
    optionalText(step, where, ["key", "menu"]);
    problems.push(...unknownKeys(step, where, STEP_KEYS));
    requireModel(step?.model, `${where}model`);
    if (step?.view !== undefined && !STEP_VIEWS.includes(step.view)) {
      problems.push(`${where}view must be one of: ${STEP_VIEWS.join(", ")}`);
    }
    if (step?.turn !== undefined && (!Number.isFinite(step.turn) || step.view !== undefined)) problems.push(`${where}turn must be a number of degrees, on a step without a view`);
    if (step?.pan !== undefined && !(Array.isArray(step.pan) && step.pan.length === 2 && step.pan.every((share) => Math.abs(share) <= 0.5))) problems.push(`${where}pan must be two numbers from -0.5 to 0.5`);
    if (step?.active !== undefined && !isShapeName(step.active)) problems.push(`${where}active must be ${OBJECT_NAME}`);
    if (step?.download !== undefined && ![".png", ".cs", ".blend"].some((kind) => isFileName(step.download, kind))) problems.push(`${where}download must be a .png, .cs or .blend file name`);
    optionalRender(step?.render, `${where}render`);
    if (step?.outliner !== undefined) problems.push(...outlinerProblems(step.outliner, where));
    if (step?.nodes !== undefined) problems.push(...nodeProblems(step.nodes, where));
    if (step?.animator !== undefined) problems.push(...animatorProblems(step, where));
    if (step?.panel !== undefined) problems.push(...panelProblems(step.panel, where));
    problems.push(...uvProblems(step?.uv, where));
    if (step?.seconds !== undefined && !(Number.isFinite(step.seconds) && step.seconds > 0)) problems.push(`${where}seconds must be a number above 0`);
    if (step?.timeline !== undefined) problems.push(...timelineProblems(step, where));
    optionalClip(step, where);
    if (step?.selectMode !== undefined && !SELECT_MODES.includes(step.selectMode)) {
      problems.push(`${where}selectMode must be one of: ${SELECT_MODES.join(", ")}`);
    }
  });
  requireUniqueIds("steps", steps);
  // The strip has the same frames in every step, from the first to the last that any of them needs (`layoutOf` in keyframes.ts).
  const timelines = steps.map((step) => step?.timeline).filter(isObject);
  const drawn = timelines.flatMap(({ start, end, keys }) => [start, end, keys].flat()).filter(Number.isInteger);
  if (drawn.length > 0 && Math.min(...drawn) === Math.max(...drawn)) problems.push("the timelines of the steps have only one frame, so there is nothing to draw");
  steps.forEach((step, index) => {
    if (step?.timeline?.frame < Math.min(...drawn) || step?.timeline?.frame > Math.max(...drawn)) problems.push(`steps[${index}].timeline.frame is outside the frames that the lesson shows`);
  });

  const hotspots = requireList("hotspots");
  // The shape that a part's animation ends with stays on the picture until the part is closed, so it can have numbers too.
  const lastModels = hotspots.map((hotspot) => Array.isArray(hotspot?.make) ? hotspot.make.findLast((action) => isText(action?.model)) : null);
  const usedModels = [lesson.goal, ...steps, ...lastModels].map((shown) => shown?.model).filter(isText);
  hotspots.forEach((hotspot, index) => {
    const where = `hotspots[${index}].`;
    requireText(hotspot, where, ["id", "label", "how"]);
    optionalText(hotspot, where, ["key", "menu"]);
    if (!isPoint(hotspot?.at)) problems.push(`${where}at must be 3 numbers`);
    if (hotspot?.also !== undefined && !(Array.isArray(hotspot.also) && hotspot.also.every(isPoint))) {
      problems.push(`${where}also must be a list of points with 3 numbers each`);
    }
    if (hotspot?.models !== undefined) {
      if (!Array.isArray(hotspot.models) || hotspot.models.length === 0) {
        problems.push(`${where}models must be a non-empty list of shape names`);
      } else {
        for (const model of hotspot.models.filter((name) => !usedModels.includes(name))) {
          problems.push(`${where}models names ${JSON.stringify(model)}, which no step, goal or end of a part of this lesson shows`);
        }
      }
    }
    if (hotspot?.do !== undefined) problems.push(`hotspot "${hotspot.id}": do is not used any more, write make instead`);
    if (hotspot?.make !== undefined) {
      problems.push(...makeProblems(hotspot.make).map((problem) => `hotspot "${hotspot.id}": ${problem}`));
    }
    if (hotspot?.step !== undefined && !steps.some((step) => step?.id === hotspot.step)) {
      problems.push(`hotspot "${hotspot.id}" points at step "${hotspot.step}", which does not exist`);
    }
    if (hotspot?.from !== undefined) {
      const begin = steps.find((step) => step?.id === hotspot.from);
      if (begin?.mode !== "object") problems.push(`hotspot "${hotspot.id}" starts from "${hotspot.from}", which is not a step in Object Mode`);
      if (hotspot.make === undefined) problems.push(`hotspot "${hotspot.id}" has from, but no make that it could be the start of`);
    }
  });
  requireUniqueIds("hotspots", hotspots);

  requireList("mistakes").forEach((mistake, index) =>
    requireText(mistake, `mistakes[${index}].`, ["problem", "fix"]));
  requireList("checks").forEach((check, index) => {
    requireText(check, `checks[${index}].`, ["rule", "label"]);
    optionalText(check, `checks[${index}].`, ["hint"]);
  });
  if (lesson.selfCheck !== undefined) {
    if (!Array.isArray(lesson.selfCheck) || lesson.selfCheck.length < 4 || lesson.selfCheck.length > 5) problems.push("selfCheck must have 4 or 5 questions, or be left out");
    else lesson.selfCheck.forEach((question, index) => requireText(question, `selfCheck[${index}].`, ["ask", "fix"]));
  }
  if (lesson.tickList !== undefined) {
    if (!Array.isArray(lesson.tickList) || lesson.tickList.length < 3 || lesson.tickList.length > 8) problems.push("tickList must have 3 to 8 entries, or be left out");
    else {
      lesson.tickList.forEach((entry, index) => requireText(entry, `tickList[${index}].`, ["see", "fix"]));
      // The site remembers a tick by its text.
      if (new Set(lesson.tickList.map((entry) => entry?.see)).size < lesson.tickList.length) problems.push("tickList has the same text twice");
    }
  }
  if (!Array.isArray(lesson.hints) || lesson.hints.length !== 3 || !lesson.hints.every(isText)) {
    problems.push("hints must have exactly 3 entries of non-empty text");
  }
  requireList("cards").forEach((card, index) =>
    requireText(card, `cards[${index}].`, ["q", "a"]));

  return problems;
}

const PAINT_FINISH = ["metallic", "roughness"];
/** What a paint can say: one with a color, and one with each pattern the viewer knows. */
const PAINT_KEYS = {
  color: ["color", "normals", "uv", ...PAINT_FINISH],
  noise: ["pattern", "scale", "box", "ramp", ...PAINT_FINISH],
  wave: ["pattern", "scale", "box", "ramp", "distortion", "along", ...PAINT_FINISH],
  image: ["image", "uv", "normals", ...PAINT_FINISH],
};
const isHex = (value) => typeof value === "string" && /^#[0-9A-F]{6}$/.test(value);

/** Why a value is no picture the viewer can draw, or null. `imageProblem` in web/src/lib/paint.ts has the same rules. */
function imageProblem(image) {
  if (image === null || typeof image !== "object" || Array.isArray(image)) return "is not a picture";
  const unknown = Object.keys(image).filter((key) => !["size", "colors", "pixels", "runs", ...("runs" in image ? ["over"] : [])].includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw`;
  const { size, colors, pixels, runs, over } = image;
  if (!Number.isInteger(size) || size < 1) return "needs a size in pixels";
  if (!Array.isArray(colors) || colors.length < 1 || colors.length > 256 || !colors.every(isHex)) return "needs 1 to 256 colors such as #7A7D82";
  if ((pixels === undefined) === (runs === undefined)) return "needs either pixels or runs";
  if (runs !== undefined) {
    if (over !== undefined && typeof over !== "string") return "needs over: the name of an earlier image";
    const known = colors.length + (over === undefined ? 0 : 1);
    const pairs = typeof runs === "string" ? Buffer.from(runs, "base64") : Buffer.alloc(0);
    const total = pairs.reduce((sum, byte, i) => sum + (i % 2 ? byte + 1 : 0), 0);
    if (pairs.toString("base64") !== runs || pairs.length % 2 !== 0 || total !== size ** 2 || pairs.some((byte, i) => i % 2 === 0 && byte >= known)) {
      return "needs runs: two bytes in base64 for each one, the number of its color and its length less 1";
    }
    return null;
  }
  const bytes = typeof pixels === "string" ? Buffer.from(pixels, "base64") : null;
  // Buffer skips what is no base64, so it has to give the same text back.
  if (bytes === null || bytes.toString("base64") !== pixels || bytes.length !== size ** 2 || bytes.some((color) => color >= colors.length)) {
    return "needs pixels: a byte in base64 for each one, with the number of its color";
  }
  return null;
}

/** Why a value is no clip the viewer can play, or null. `clipProblem` in web/src/lib/clip.ts has the same rules. */
function clipProblem(clip, shapes) {
  const { frames, end, keys, curves } = clip ?? {};
  if (!Array.isArray(frames) || frames.length < 2) return "needs frames, with 2 shapes or more";
  let before = -Infinity;
  for (const entry of frames) {
    if (!Array.isArray(entry) || entry.length !== 2 || !Number.isInteger(entry[0]) || entry[0] <= before) return "needs whole frames in order, each with a shape";
    if (typeof entry[1] !== "string" || !Object.hasOwn(shapes, entry[1])) return `names ${JSON.stringify(entry[1])}, which is not a shape`;
    before = entry[0];
  }
  if (end !== undefined && !(Number.isInteger(end) && end > frames[0][0] && end < before)) return "needs an end before its last frame, or none";
  if (!Array.isArray(keys) || !keys.every((frame) => Number.isFinite(frame) && frame >= frames[0][0] && frame <= before)) return "needs keys, each a frame of the clip";
  if (curves === undefined) return null;
  const isPlace = (value) => Array.isArray(value) && value.length === 2 && value.every(Number.isFinite);
  if (!Array.isArray(curves) || curves.length === 0) return "has curves that are not a list";
  for (const curve of curves) {
    const { label, axis, points, keys: marks } = curve ?? {};
    if (!isText(label) || !["x", "y", "z"].includes(axis)) return "has a curve without a label or an axis";
    if (!Array.isArray(points) || points.length < 2 || !points.every(isPlace)) return `has the curve "${label}" without points`;
    if (!Array.isArray(marks) || !marks.every((mark) => [mark?.at, mark?.left ?? [0, 0], mark?.right ?? [0, 0]].every(isPlace))) return `has the curve "${label}" with a keyframe that has no place`;
  }
  return null;
}

/** Why a value is no paint the viewer can draw, or null. `paintProblem` in web/src/lib/paint.ts has the same rules. */
function paintProblem(paint) {
  if (paint === null || typeof paint !== "object" || Array.isArray(paint)) return "is not a paint";
  const isShare = (value) => typeof value === "number" && value >= 0 && value <= 1;
  const { pattern, ramp, box } = paint;
  const kind = "image" in paint ? "image" : (pattern ?? "color");
  if (pattern !== undefined && pattern !== "noise" && pattern !== "wave") return `has the pattern ${JSON.stringify(pattern)}, which the viewer can't draw`;
  const unknown = Object.keys(paint).filter((key) => !PAINT_KEYS[kind].includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw${kind === "color" ? "" : ` for ${kind}`}`;
  for (const key of PAINT_FINISH) if (!isShare(paint[key])) return `needs ${key} from 0 to 1`;
  if ("normals" in paint && !isText(paint.normals)) return "needs normals: the name of one of the images";
  if (kind === "color" && "normals" in paint !== "uv" in paint) return "needs normals and uv together: a picture and the UV map it lies on";
  if (kind === "image") {
    const missing = ["image", "uv"].find((key) => !isText(paint[key]));
    return missing ? `needs ${missing}: the name of ${missing === "image" ? "one of the images" : "the UV map it lies on"}` : null;
  }
  if (pattern === undefined) return isHex(paint.color) ? null : "needs a color such as #7A7D82";
  if (!Number.isFinite(paint.scale)) return "needs a scale";
  if (!Array.isArray(box) || box.length !== 6 || !box.every(Number.isFinite) || !box.slice(3).every((size) => size > 0)) {
    return "needs a box: the lowest corner and the size of what the pattern lies on";
  }
  if (ramp !== undefined) {
    const isStop = (stop) => Array.isArray(stop) && stop.length === 2 && isShare(stop[0]) && isHex(stop[1]);
    if (!Array.isArray(ramp) || ramp.length !== 2 || !ramp.every(isStop) || ramp[0][0] > ramp[1][0]) {
      return "needs a ramp of 2 stops from left to right, each a place from 0 to 1 and a color such as #7A7D82";
    }
  }
  if (pattern === "wave") {
    if (!Number.isFinite(paint.distortion)) return "needs a distortion";
    if (!["x", "y", "z"].includes(paint.along)) return "needs along: x, y or z";
  }
  return null;
}

/** Writes the shapes of `moved` out as lists of points, as `expandMoved` in web/src/lib/moved.ts does. Returns the build, or the problem in one of them. */
export function expandMoved(build) {
  const { moved, ...rest } = build;
  if (moved === undefined) return build;
  const { shapes, groups, faces, objects, objectGroups } = rest;
  if (!isObject(moved) || !isObject(shapes) || !isObject(groups) || !Array.isArray(faces) || !Array.isArray(objects)) return "moved needs shapes, groups, faces and objects";
  const all = { ...shapes };
  const paints = isObject(rest.paints) ? { ...rest.paints } : undefined;
  for (const [name, move] of Object.entries(moved)) {
    const { from, to } = isObject(move) ? move : {};
    const start = typeof from === "string" && Object.hasOwn(shapes, from) ? shapes[from] : undefined;
    if (Object.hasOwn(shapes, name) || !Array.isArray(start) || !isObject(to)) return `moved.${name} needs a name of its own, a shape that is there and objects`;
    const points = [...start];
    for (const [object, place] of Object.entries(to)) {
      if (!(objects.includes(object) || Object.hasOwn(groups, object)) || !Array.isArray(place) || !place.every(Number.isFinite)) return `moved.${name}.${object} is not an object with a list of numbers`;
      const own = isObject(objectGroups) && Array.isArray(objectGroups[object]) ? objectGroups[object] : [object];
      const corners = [...new Set(own.flatMap((group) => groups[group] ?? []).flatMap((face) => faces[face]))];
      if (place.length === 3 || (place.length === corners.length * 3 && corners.length > 1)) {
        // one point for all corners, or how far each is from the one before it in whole millimeters, in the order of their numbers
        corners.sort((one, other) => one - other);
        const at = [0, 0, 0];
        corners.forEach((corner, index) =>
          at.forEach((_value, axis) => {
            at[axis] += place[index * 3 + axis];
            points[corner * 3 + axis] = place.length === 3 ? place[axis] : at[axis] / 1000;
          }),
        );
        continue;
      }
      if (place.length !== 7) return `moved.${name}.${object} needs 3 or 7 numbers, or 3 for each of its ${corners.length} points`;
      const middle = [0, 1, 2].map((axis) => corners.reduce((sum, corner) => sum + start[corner * 3 + axis], 0) / corners.length);
      const [x, y, z, w, i, j, k] = place;
      const size = Math.hypot(w, i, j, k);
      if (size < 0.5) return `moved.${name}.${object} has no turn`;
      for (const corner of corners) {
        const [a, b, c] = middle.map((value, axis) => start[corner * 3 + axis] - value);
        // twice the cross product of the axis and the point, then once more
        const [p, q, r] = [2 * (j * c - k * b), 2 * (k * a - i * c), 2 * (i * b - j * a)].map((value) => value / size);
        const [l, m, n, o] = [w, i, j, k].map((value) => value / size);
        points[corner * 3] = x + a + l * p + (n * r - o * q);
        points[corner * 3 + 1] = y + b + l * q + (o * p - m * r);
        points[corner * 3 + 2] = z + c + l * r + (m * q - n * p);
      }
    }
    all[name] = points;
    if (paints && paints[from] !== undefined) paints[name] = paints[from];
  }
  return { ...rest, shapes: all, ...(paints && { paints }) };
}

/**
 * Returns every problem found in a lesson's build.json. An empty array means it is valid.
 * `parseBuild` in web/src/lib/build.ts checks the same rules in the browser.
 */
export function validateBuild(file) {
  if (!isObject(file)) return ["build must be a JSON object"];
  const build = expandMoved(file);
  if (typeof build === "string") return [build];
  const problems = [];
  if (build.v !== 1) problems.push("v must be 1");

  const shapes = Object.entries(isObject(build.shapes) ? build.shapes : {});
  if (shapes.length === 0) problems.push("shapes must name at least one shape");
  const problemsBeforeShapes = problems.length;
  for (const [name, positions] of shapes) {
    const where = `shapes.${name}`;
    if (!Array.isArray(positions) || positions.length === 0) {
      problems.push(`${where} must be a non-empty list of numbers`);
    } else if (positions.length % 3 !== 0) {
      problems.push(`${where} has ${positions.length} numbers, which is not a multiple of 3`);
    } else if (!positions.every(Number.isFinite)) {
      problems.push(`${where} must hold only finite numbers`);
    }
  }
  // Without one length that every shape shares, there is no vertex count to check faces against.
  let vertexCount = null;
  if (shapes.length > 0 && problems.length === problemsBeforeShapes) {
    const [[firstName, first]] = shapes;
    const different = shapes.filter(([, positions]) => positions.length !== first.length);
    for (const [name, positions] of different) {
      problems.push(`shapes.${name} has ${positions.length} numbers, but shapes.${firstName} has ${first.length}`);
    }
    if (different.length === 0) vertexCount = first.length / 3;
  }

  const isIndex = (value, count) => Number.isInteger(value) && value >= 0 && value < count;
  const faces = Array.isArray(build.faces) ? build.faces : [];
  if (faces.length === 0) problems.push("faces must be a non-empty list");
  faces.forEach((face, index) => {
    if (!Array.isArray(face) || face.length < 3) {
      problems.push(`faces[${index}] must be a list of 3 or more vertex numbers`);
      return;
    }
    const wrong = face.filter((vertex) => !isIndex(vertex, vertexCount ?? Infinity));
    if (wrong.length > 0) {
      const among = vertexCount === null ? "" : ` among ${vertexCount} vertices`;
      problems.push(`faces[${index}] uses vertex ${wrong.join(", ")}, which does not exist${among}`);
    }
  });

  if (!isObject(build.groups)) problems.push("groups must be an object of face lists");
  for (const [name, group] of Object.entries(isObject(build.groups) ? build.groups : {})) {
    if (!Array.isArray(group)) {
      problems.push(`groups.${name} must be a list of face numbers`);
      continue;
    }
    const wrong = group.filter((face) => !isIndex(face, faces.length));
    if (wrong.length > 0) {
      problems.push(`groups.${name} uses face ${wrong.join(", ")}, which does not exist among ${faces.length} faces`);
    }
  }

  const namedGroups = (key) => Object.entries(isObject(build[key]) ? build[key] : {});
  for (const key of ["edgeGroups", "vertexGroups"]) {
    if (build[key] !== undefined && !isObject(build[key])) problems.push(`${key} must be an object of lists`);
  }
  // Two vertices have an edge when they are next to each other around a face.
  const edgeKey = ([a, b]) => (a < b ? `${a}-${b}` : `${b}-${a}`);
  const edges = new Set(faces.filter(Array.isArray).flatMap((face) => face.map((vertex, i) => edgeKey([vertex, face[(i + 1) % face.length]]))));
  for (const [name, group] of namedGroups("edgeGroups")) {
    if (!Array.isArray(group) || !group.every((edge) => Array.isArray(edge) && edge.length === 2 && edge.every((end) => isIndex(end, Infinity)))) {
      problems.push(`edgeGroups.${name} must be a list of edges, each 2 vertex numbers`);
      continue;
    }
    const keys = group.map(edgeKey);
    const twice = keys.filter((edge, index) => keys.indexOf(edge) !== index);
    if (twice.length > 0) problems.push(`edgeGroups.${name} has edge ${twice.join(", ")} more than once`);
    const wrong = keys.filter((edge) => !edges.has(edge));
    if (wrong.length > 0) problems.push(`edgeGroups.${name} uses edge ${wrong.join(", ")}, which no face has`);
  }
  for (const [name, group] of namedGroups("vertexGroups")) {
    if (!Array.isArray(group)) {
      problems.push(`vertexGroups.${name} must be a list of vertex numbers`);
      continue;
    }
    const wrong = group.filter((vertex) => !isIndex(vertex, vertexCount ?? Infinity));
    if (wrong.length > 0) {
      const among = vertexCount === null ? "" : ` among ${vertexCount} vertices`;
      problems.push(`vertexGroups.${name} uses vertex ${wrong.join(", ")}, which does not exist${among}`);
    }
  }
  // The objects: a group of faces each, or a name of objectGroups. A lesson selects them in Object Mode.
  // `parseBuild` in web/src/lib/build.ts has the same rules.
  const hasGroup = (name) => isObject(build.groups) && Object.hasOwn(build.groups, name);
  const objectGroups = isObject(build.objectGroups) ? build.objectGroups : {};
  if (build.objects !== undefined) {
    const { objects } = build;
    if (!Array.isArray(objects) || objects.length === 0 || !objects.every(isText) || new Set(objects).size !== objects.length) {
      problems.push("objects must be a non-empty list of different group names");
    } else {
      for (const name of objects.filter((name) => !hasGroup(name) && !Object.hasOwn(objectGroups, name))) {
        problems.push(`objects names ${JSON.stringify(name)}, which is not a group of faces`);
      }
    }
  }
  if (build.objectGroups !== undefined) {
    const objects = Array.isArray(build.objects) ? build.objects : [];
    if (!isObject(build.objectGroups)) problems.push("objectGroups must map the name of an object to its groups of faces");
    if (build.rig !== undefined) problems.push("objectGroups can't be used with a rig: the viewer takes such a build apart");
    const taken = new Set(objects.filter(hasGroup));
    for (const [name, made] of Object.entries(objectGroups)) {
      if (hasGroup(name)) problems.push(`objectGroups names ${JSON.stringify(name)}, which is a group itself`);
      else if (!objects.includes(name)) problems.push(`objectGroups names ${JSON.stringify(name)}, which objects does not name`);
      else if (!Array.isArray(made) || made.length === 0) problems.push(`objectGroups.${name} must be a non-empty list of groups`);
      else {
        for (const group of made) {
          if (!isText(group) || !hasGroup(group)) problems.push(`objectGroups.${name} names ${JSON.stringify(group)}, which is not a group of faces`);
          else if (taken.has(group)) problems.push(`the group ${JSON.stringify(group)} is in more than one object`);
          taken.add(group);
        }
      }
    }
  }
  // The bones of a rig, and how much the body follows one. `parseBuild` in web/src/lib/build.ts has the same rules.
  if (build.rig !== undefined) {
    const { object, body, bones } = isObject(build.rig) ? build.rig : {};
    const groups = isObject(build.groups) ? build.groups : {};
    if (![object, body].every((name) => isText(name) && !Object.hasOwn(groups, name)) || object === body) {
      problems.push("rig.object and rig.body must be two names that no group has");
    }
    if (!Array.isArray(bones) || bones.length === 0 || new Set(bones).size !== bones.length || !bones.every((name) => isText(name) && Object.hasOwn(groups, name))) {
      problems.push("rig.bones must be a non-empty list of different groups of faces that build.json has");
    }
    // A selected bone brings its balls along: the tip, and the root in `roots`, or in `rootsIn` where a shape has another.
    const { roots, rootsIn = {} } = isObject(build.rig) ? build.rig : {};
    const areBalls = (own) => isObject(own) && Object.entries(own).every((pair) => [...pair, `${pair[0]}_tip`].every((name) => Array.isArray(bones) && bones.includes(name)));
    if (!areBalls(roots) || Object.keys(roots).length === 0) problems.push("rig.roots must map each bone to the ball at its root");
    if (!isObject(rootsIn) || !Object.entries(rootsIn).every(([shape, own]) => isObject(build.shapes) && Object.hasOwn(build.shapes, shape) && areBalls(own))) {
      problems.push("rig.rootsIn must map a shape to the bones with another ball at their root");
    }
  }
  if (build.weights !== undefined && !isObject(build.weights)) problems.push("weights must be an object of lists, by shape name");
  for (const [shape, list] of namedGroups("weights")) {
    if (!isObject(build.shapes) || !Object.hasOwn(build.shapes, shape)) {
      problems.push(`weights.${shape} is for a shape that build.json does not have`);
    } else if (!Array.isArray(list) || list.length !== vertexCount || !list.every((weight) => typeof weight === "number" && weight >= 0 && weight <= 1)) {
      problems.push(`weights.${shape} must be a number from 0 to 1 for each vertex`);
    }
  }
  // A lesson names a group without saying its kind.
  const kinds = new Map();
  for (const key of Object.keys(GROUP_MODES)) {
    for (const [name] of namedGroups(key)) kinds.set(name, [...(kinds.get(name) ?? []), key]);
  }
  for (const [name, keys] of kinds) {
    if (keys.length > 1) problems.push(`the name "${name}" is in ${keys.join(" and ")}, but a name can be used only once`);
  }

  // `wire` names the objects that show only their lines.
  for (const key of ["byModifier", "wire"]) {
    if (build[key] !== undefined && !isObject(build[key])) problems.push(`${key} must be an object of lists, by shape name`);
    for (const [shape, made] of namedGroups(key)) {
      const where = `${key}.${shape}`;
      if (!isObject(build.shapes) || !Object.hasOwn(build.shapes, shape)) {
        problems.push(`${where} is for a shape that build.json does not have`);
      } else if (!Array.isArray(made) || made.length === 0) {
        problems.push(`${where} must be a non-empty list of groups of faces`);
      } else {
        for (const name of made.filter((name) => !isText(name) || !isObject(build.groups) || !Object.hasOwn(build.groups, name))) {
          problems.push(`${where} names ${JSON.stringify(name)}, which is not a group of faces`);
        }
      }
    }
  }

  // The mesh under a surface that a modifier makes of it, by shape. `parseBuild` in web/src/lib/build.ts has the same rules.
  if (build.cage !== undefined && !isObject(build.cage)) problems.push("cage must be an object of lists, by shape name");
  if (build.cageInFront !== undefined && (build.cageInFront !== true || !isObject(build.cage))) problems.push("cageInFront must be true, in a build with a cage");
  for (const [shape, cage] of namedGroups("cage")) {
    const where = `cage.${shape}`;
    const made = isObject(build.byModifier) && Object.hasOwn(build.byModifier, shape) && Array.isArray(build.byModifier[shape]) ? build.byModifier[shape] : [];
    if (!isObject(build.shapes) || !Object.hasOwn(build.shapes, shape)) {
      problems.push(`${where} is for a shape that build.json does not have`);
    } else if (!Array.isArray(cage) || cage.length === 0) {
      problems.push(`${where} must be a non-empty list of groups of faces`);
    } else if (cage.some((name) => !isText(name) || !isObject(build.groups) || !Object.hasOwn(build.groups, name))) {
      for (const name of cage.filter((name) => !isText(name) || !isObject(build.groups) || !Object.hasOwn(build.groups, name))) {
        problems.push(`${where} names ${JSON.stringify(name)}, which is not a group of faces`);
      }
    } else if (made.length === 0 || cage.some((name) => made.includes(name))) {
      problems.push(`${where} needs other groups in byModifier.${shape}, for what the modifier makes of the cage`);
    }
  }
  if (build.clayGroups !== undefined) {
    const named = build.clayGroups;
    if (!Array.isArray(named) || named.length === 0 || !named.every((name) => isText(name) && isObject(build.groups) && Object.hasOwn(build.groups, name))) {
      problems.push("clayGroups must be a non-empty list of groups of faces that build.json has");
    }
  }
  for (const list of ["smooth", "clay"].filter((list) => build[list] !== undefined)) {
    const named = build[list];
    if (!Array.isArray(named) || named.length === 0 || !named.every(isText) || new Set(named).size !== named.length) {
      problems.push(`${list} must be a non-empty list of different shape names`);
    } else {
      for (const shape of named.filter((shape) => !isObject(build.shapes) || !Object.hasOwn(build.shapes, shape))) {
        problems.push(`${list} names ${JSON.stringify(shape)}, which is a shape that build.json does not have`);
      }
    }
  }

  // The pictures that a paint can name, and the UV maps they lie on. `parseBuild` in web/src/lib/build.ts has the same rules.
  if (build.images !== undefined && !isObject(build.images)) problems.push("images must be an object of pictures, by name");
  for (const [name, image] of namedGroups("images")) {
    const problem = imageProblem(image);
    if (problem) problems.push(`images.${name} ${problem}`);
    const names = namedGroups("images").map(([other]) => other);
    if (image?.over !== undefined && !names.slice(0, names.indexOf(name)).includes(image.over)) problems.push(`images.${name} lies over "${image.over}", which is no earlier image`);
  }
  if (new Set(namedGroups("images").map(([, image]) => image?.size)).size > 1) problems.push("images must all have the same size");
  if (build.uvs !== undefined && !isObject(build.uvs)) problems.push("uvs must be an object of UV maps, by name");
  for (const [name, map] of namedGroups("uvs")) {
    const fits = Array.isArray(map) && map.length === faces.length && map.every((places, i) => Array.isArray(places) && places.length === 2 * faces[i].length && places.every(Number.isFinite));
    if (!fits) problems.push(`uvs.${name} must have a U and a V for each corner of each face`);
  }

  // What the faces look like, by shape and then by group of faces. `paintProblem` in web/src/lib/paint.ts has the same rules.
  if (build.paints !== undefined && !isObject(build.paints)) problems.push("paints must be an object of paints, by shape name and group");
  for (const [shape, coats] of namedGroups("paints")) {
    const where = `paints.${shape}`;
    if (!isObject(build.shapes) || !Object.hasOwn(build.shapes, shape)) {
      problems.push(`${where} is for a shape that build.json does not have`);
    } else if (!isObject(coats) || Object.keys(coats).length === 0) {
      problems.push(`${where} must be an object with a paint for a group of faces or for *`);
    } else {
      for (const [name, paint] of Object.entries(coats)) {
        if (name !== "*" && (!isObject(build.groups) || !Object.hasOwn(build.groups, name))) {
          problems.push(`${where} names ${JSON.stringify(name)}, which is not a group of faces`);
        }
        const problem = paintProblem(paint);
        if (problem) problems.push(`${where}.${name} ${problem}`);
        else {
          for (const [key, known] of [["image", build.images], ["normals", build.images], ["uv", build.uvs]]) {
            if (paint[key] !== undefined && !(isObject(known) && Object.hasOwn(known, paint[key]))) {
              problems.push(`${where}.${name} names the ${key} ${JSON.stringify(paint[key])}, which build.json does not have`);
            }
          }
        }
      }
    }
  }

  // The edges that are marked as a seam in a shape, by groups of edges.
  if (build.seams !== undefined && !isObject(build.seams)) problems.push("seams must be an object of lists, by shape name");
  for (const [shape, names] of namedGroups("seams")) {
    const where = `seams.${shape}`;
    if (!isObject(build.shapes) || !Object.hasOwn(build.shapes, shape)) {
      problems.push(`${where} is for a shape that build.json does not have`);
    } else if (!Array.isArray(names) || names.length === 0) {
      problems.push(`${where} must be a non-empty list of groups of edges`);
    } else {
      for (const name of names.filter((name) => !isText(name) || !isObject(build.edgeGroups) || !Object.hasOwn(build.edgeGroups, name))) {
        problems.push(`${where} names ${JSON.stringify(name)}, which is not a group of edges`);
      }
    }
  }
  // The shapes of a second scene, which the camera gives room of its own.
  if (build.apart !== undefined && isObject(build.shapes)) {
    const all = Object.keys(build.shapes).length;
    const known = Array.isArray(build.apart) ? new Set(build.apart.filter((name) => isText(name) && Object.hasOwn(build.shapes, name))) : new Set();
    if (known.size === 0 || known.size !== build.apart.length || known.size === all) problems.push("apart must be a list of different shapes, and not all of them");
  }
  if (build.clips !== undefined && !isObject(build.clips)) problems.push("clips must be an object, by name");
  for (const [name, clip] of namedGroups("clips")) {
    const problem = clipProblem(clip, isObject(build.shapes) ? build.shapes : {});
    if (problem) problems.push(`clips.${name} ${problem}`);
  }
  // The shapes that a blend passes through on the way from one shape to another.
  if (build.between !== undefined && !isObject(build.between)) problems.push("between must be an object, by shape name");
  for (const [from, ways] of namedGroups("between")) {
    if (!isObject(ways)) {
      problems.push(`between.${from} must be an object, by shape name`);
      continue;
    }
    for (const [to, stops] of Object.entries(ways)) {
      const where = `between.${from}.${to}`;
      if (!Array.isArray(stops) || stops.length === 0) problems.push(`${where} must be a non-empty list of shapes`);
      else {
        for (const name of [from, to, ...stops].filter((name) => !isText(name) || !isObject(build.shapes) || !Object.hasOwn(build.shapes, name))) {
          problems.push(`${where} names ${JSON.stringify(name)}, which build.json does not have as a shape`);
        }
      }
    }
  }
  return problems;
}

/**
 * Returns every problem in how a valid lesson uses its valid build.json: the shapes and groups
 * it names, and the modes of each step and action, which decide what can be selected.
 */
export function validateLessonBuild(lesson, build) {
  const problems = [];
  const requireShape = (name, where) => {
    if (!Object.hasOwn(build.shapes, name)) problems.push(`${where} names the shape ${JSON.stringify(name)}, which build.json does not have`);
  };
  const kindOf = (name) => Object.keys(GROUP_MODES).find((kind) => Object.hasOwn(build[kind] ?? {}, name));
  /** `refuse` gives the reason why a kind of group can't be used here, if there is one. */
  const requireGroups = (names, where, refuse = (kind) => kind !== "groups" && "is not a group of faces") => {
    if (!Array.isArray(names) || names.length === 0) {
      problems.push(`${where} must be a non-empty list of groups`);
      return;
    }
    for (const name of names) {
      const reason = kindOf(name) ? refuse(kindOf(name)) : "build.json does not have";
      if (reason) problems.push(`${where} names the group ${JSON.stringify(name)}, which ${reason}`);
    }
  };
  /** A lesson that gives no select mode can only select faces. */
  const requireSelection = (names, where, selectMode) => {
    // The name of the rig stands for all its bones.
    if (Array.isArray(names)) names = names.filter((name) => !build.rig || name !== build.rig.object);
    if (Array.isArray(names) && names.length === 0) return; // nothing is selected, or all bones are
    requireGroups(names, where, (kind) =>
      kind !== "groups" && !GROUP_MODES[kind].includes(selectMode) && `needs selectMode ${GROUP_MODES[kind].join(" or ")}`);
  };
  /** What a modifier makes is shown, but it is no mesh that a click could select. */
  const refuseMade = (names, where, model) => {
    const made = Object.hasOwn(build.byModifier ?? {}, model) ? build.byModifier[model] : [];
    for (const name of (Array.isArray(names) ? names : []).filter((name) => made.includes(name))) {
      problems.push(`${where} names the group ${JSON.stringify(name)}, which a modifier makes in the shape ${JSON.stringify(model)}, so it can't be selected`);
    }
  };
  /** In Object Mode `select` names objects, and `active` one of them. Only a build that names its objects has any. */
  const objects = [...(build.objects ?? []), ...(build.rig ? [build.rig.object, build.rig.body] : [])];
  const requireObjects = (shown, where, dot) => {
    const { select, active } = shown;
    if (objects.length === 0) {
      if (active !== undefined) problems.push(`${where}${dot}active needs a build.json that names its objects`);
      return;
    }
    if (select !== undefined && !Array.isArray(select)) problems.push(`${where}${dot}select must be a list of objects`);
    for (const name of Array.isArray(select) ? select.filter((name) => !objects.includes(name)) : []) {
      problems.push(`${where}${dot}select names the group ${JSON.stringify(name)}, which is not one of the objects (${objects.join(", ")})`);
    }
    if (active !== undefined && !(Array.isArray(select) && select.includes(active))) {
      problems.push(`${where}${dot}active is ${JSON.stringify(active)}, which select does not name`);
    }
  };
  /** In Edit Mode `active` is the object that is edited. With a rig that is the armature. */
  const requireEdited = ({ active }, where, dot) => {
    if (active === undefined) return;
    if (build.rig) problems.push(`${where}${dot}active has no meaning in Edit Mode with a rig`);
    else if (!objects.includes(active)) problems.push(`${where}${dot}active names ${JSON.stringify(active)}, which is not one of the objects (${objects.join(", ")})`);
  };
  /** With a rig, Edit Mode is that of the bones. The other modes of a rig need one, and Weight Paint needs weights to show. */
  const requireRig = (mode, model, select, where) => {
    if (RIG_MODES.includes(mode) && !build.rig) problems.push(`${where}mode is ${MODE_NAMES[mode]}, and build.json has no rig`);
    if (mode === "weight" && build.rig && !Object.hasOwn(build.weights ?? {}, model)) problems.push(`${where}mode is Weight Paint, and build.json has no weights for the shape ${JSON.stringify(model)}`);
    if (!build.rig || !["edit", ...RIG_MODES].includes(mode)) return;
    for (const name of (Array.isArray(select) ? select : []).filter((name) => Object.hasOwn(build.groups, name) && !build.rig.bones.includes(name))) {
      problems.push(`${where}select names the group ${JSON.stringify(name)}, which is not a bone of the rig`);
    }
  };
  // The camera fits the faces, so an empty list leaves it nothing to look at. An action can go back to the whole lesson.
  const requireCloseup = (names, where, canClear) => {
    if (names !== undefined && !(canClear && Array.isArray(names) && names.length === 0)) requireGroups(names, `${where}closeup`);
  };
  // The same goes for the faces that Face Orientation shows in red. The bones of a rig have no such color.
  const requireInwards = (names, where, canClear) => {
    if (names === undefined) return;
    if (build.rig) problems.push(`${where}inwards has no meaning with a rig`);
    if (!(canClear && Array.isArray(names) && names.length === 0)) requireGroups(names, `${where}inwards`);
  };
  // Without one a step looks like vertex mode, so a lesson that uses select modes gives one everywhere.
  const actions = lesson.hotspots.flatMap((hotspot) => hotspot.make ?? []);
  const usesSelectModes = [...lesson.steps, ...actions].some((shown) => shown.selectMode !== undefined);
  const missing = "selectMode is missing, and this lesson uses select modes";

  /** A clip starts with the shape that shows while it does not play, so that the numbers on the model are true for it. */
  const requireClip = (name, model, where, graph) => {
    if (name === undefined) return;
    const clip = Object.hasOwn(build.clips ?? {}, name) ? build.clips[name] : null;
    if (!clip) problems.push(`${where} names the clip ${JSON.stringify(name)}, which build.json does not have`);
    else if (clip.frames[0][1] !== model) problems.push(`${where} is ${JSON.stringify(name)}, which starts with the shape ${JSON.stringify(clip.frames[0][1])} and not with ${JSON.stringify(model)}`);
    else if (graph && !clip.curves) problems.push(`${where} is ${JSON.stringify(name)}, which has no curves for a graph`);
  };

  /** The UV Editor belongs to Edit Mode and Object Mode, and takes its map and its picture from the build. */
  const requireUv = (uv, mode, where) => {
    if (uv === undefined) return;
    if (!["object", "edit"].includes(mode)) problems.push(`${where}uv has no meaning in ${MODE_NAMES[mode]}`);
    for (const [key, kind] of [["map", "uvs"], ["image", "images"]]) {
      if (uv[key] !== undefined && !Object.hasOwn(build[kind] ?? {}, uv[key])) problems.push(`${where}uv.${key} names ${JSON.stringify(uv[key])}, which the ${kind} of build.json do not have`);
    }
  };

  /** While a clip plays, its playhead runs over the picture of the Timeline, so both must have the same frames. */
  const requireSameFrames = ({ timeline, clip: name, graph }, where) => {
    const clip = Object.hasOwn(build.clips ?? {}, name) ? build.clips[name] : null;
    if (!timeline || !clip) return;
    const [first, last] = [clip.frames[0][0], clip.frames.at(-1)[0]];
    if (!graph && (timeline.start !== first || timeline.end !== (clip.end ?? last))) problems.push(`${where}timeline goes from ${timeline.start} to ${timeline.end}, and its clip from ${first} to ${clip.end ?? last}`);
    if (!graph) return;
    const drawn = clip.curves?.map(({ label }) => label) ?? [];
    const shown = timeline.rows.filter((row) => row.axis && !row.hidden).map(({ name: label }) => label);
    const missing = shown.filter((label) => !drawn.includes(label));
    if (missing.length > 0) problems.push(`${where}timeline shows ${missing.join(", ")}, and its clip has no such curve`);
  };

  requireShape(lesson.goal.model, "goal.model");
  requireUv(lesson.goal.uv, "object", "goal.");
  requireClip(lesson.goal.clip, lesson.goal.model, "goal.clip", lesson.goal.graph);
  requireClip(lesson.exerciseClip, lesson.exerciseModel, "exerciseClip");
  if (lesson.exerciseModel !== undefined) requireShape(lesson.exerciseModel, "exerciseModel");
  for (const step of lesson.steps) {
    const where = `step "${step.id}": `;
    requireShape(step.model, `${where}model`);
    requireClip(step.clip, step.model, `${where}clip`, step.graph);
    requireSameFrames(step, where);
    if (!MODES.includes(step.mode)) problems.push(`${where}mode must be one of: ${MODES.join(", ")}`);
    requireCloseup(step.closeup, where, false);
    requireInwards(step.inwards, where, false);
    requireUv(step.uv, step.mode, where);
    if (step.selectMode !== undefined && ["object", ...BARE_MODES, ...RIG_MODES].includes(step.mode)) problems.push(`${where}selectMode has no meaning in ${MODE_NAMES[step.mode]}`);
    if (usesSelectModes && step.selectMode === undefined && step.mode === "edit") problems.push(`${where}${missing}`);
    if (step.mode === "edit") requireEdited(step, where, "");
    if ([...BARE_MODES, ...RIG_MODES].includes(step.mode) && step.active !== undefined) problems.push(`${where}active has no meaning in ${MODE_NAMES[step.mode]}`);
    if (step.mode === "object") requireObjects(step, where, "");
    requireRig(step.mode, step.model, step.select, where);
    if (step.select === undefined) continue;
    if (BARE_MODES.includes(step.mode)) {
      problems.push(`${where}select has no meaning in ${MODE_NAMES[step.mode]}`);
    } else if (step.mode === "object") {
      if (objects.length === 0) problems.push(`${where}select has no meaning in Object Mode, because build.json names no objects`);
    } else {
      requireSelection(step.select, `${where}select`, step.selectMode);
      refuseMade(step.select, `${where}select`, step.model);
    }
  }
  for (const hotspot of lesson.hotspots) {
    const where = `hotspot "${hotspot.id}": `;
    for (const model of hotspot.models ?? []) requireShape(model, `${where}models`);
    if (hotspot.faces !== undefined) requireGroups(hotspot.faces, `${where}faces`);
    // As in `buildTimeline`: what an action leaves out carries over.
    let mode = "object";
    let selectMode;
    const begin = lesson.steps.find((step) => step.id === hotspot.from);
    let model = (begin ?? lesson.steps[0]).model;
    let select = begin?.select ?? [];
    let toldMissing = false;
    let selected = select.length > 0;
    (hotspot.make ?? []).forEach((action, index) => {
      // The names of objects would carry over as groups of faces, or the other way around.
      if (objects.length > 0 && selected && [action.mode ?? mode, mode].filter((one) => one === "object").length === 1 && action.select === undefined) {
        problems.push(`${where}make[${index}] changes the mode, so it must give select: what is selected in the new mode`);
      }
      selected = action.select === undefined ? selected : action.select.length > 0;
      mode = action.mode ?? mode;
      selectMode = action.selectMode ?? selectMode;
      model = action.model ?? model;
      select = action.select ?? select;
      // A selection that is kept may not turn into a modifier's part in another shape either.
      if (action.model !== undefined || action.select !== undefined) refuseMade(select, `${where}make[${index}].select`, model);
      if (action.selectMode !== undefined && mode !== "edit") problems.push(`${where}make[${index}].selectMode has no meaning in ${MODE_NAMES[mode]}`);
      if (action.select?.length && BARE_MODES.includes(mode)) problems.push(`${where}make[${index}].select has no meaning in ${MODE_NAMES[mode]}`);
      if (usesSelectModes && selectMode === undefined && mode === "edit" && !toldMissing) {
        problems.push(`${where}make[${index}].${missing}`);
        toldMissing = true;
      }
      if (action.together) {
        const lacks = !action.select?.length ? "a select that names what it selects" : selectMode === undefined && "a selectMode";
        if (lacks) problems.push(`${where}make[${index}].together needs ${lacks}`);
      }
      if (action.model !== undefined) requireShape(action.model, `${where}make[${index}].model`);
      requireCloseup(action.closeup, `${where}make[${index}].`, true);
      requireInwards(action.inwards, `${where}make[${index}].`, true);
      requireUv(action.uv, mode, `${where}make[${index}].`);
      if (mode === "edit") requireEdited(action, `${where}make[${index}]`, ".");
      if (!["object", "edit"].includes(mode) && action.active !== undefined) problems.push(`${where}make[${index}].active has no meaning in ${MODE_NAMES[mode]}`);
      if (mode === "object") requireObjects(action, `${where}make[${index}]`, ".");
      requireRig(mode, model, select, `${where}make[${index}].`);
      if (action.select !== undefined && !(mode === "object" && objects.length > 0)) requireSelection(action.select, `${where}make[${index}].select`, selectMode);
    });
  }
  return problems;
}

const toJson = (value) => Buffer.from(`${JSON.stringify(value, null, 2)}\n`);

/** Every file below root/dir, as forward-slash paths relative to root. */
function listFiles(root, dir) {
  const absolute = path.join(root, dir);
  if (!fs.existsSync(absolute)) return [];
  return fs.readdirSync(absolute, { withFileTypes: true }).flatMap((entry) => {
    const relative = `${dir}/${entry.name}`;
    return entry.isDirectory() ? listFiles(root, relative) : [relative];
  });
}

/** The pictures that a valid lesson names, each with the place that names it. */
function picturesOf(lesson) {
  const { goal, steps, exerciseRender, exerciseDownloads = [] } = lesson;
  return [
    ["goal: render", goal.render?.file],
    ...steps.flatMap((step) => [
      [`step "${step.id}": download`, step.download],
      [`step "${step.id}": render`, step.render?.file],
    ]),
    ["exerciseRender", exerciseRender?.file],
    ...exerciseDownloads.map((file) => ["exerciseDownloads", file]),
  ].filter(([, file]) => file !== undefined);
}

/** The pictures that a valid lesson names and that are not there. */
function pictureProblems(root, lesson) {
  return picturesOf(lesson)
    .filter(([, file]) => !fs.existsSync(path.join(root, "lessons/assets", lesson.id, file)))
    .map(([where, file]) => `lessons/${lesson.id}.json: ${where} names ${file}, which is not in lessons/assets/${lesson.id}/`);
}

/** The problems in a valid lesson's build.json and in how the lesson uses it, each with the path of the file to change. */
function buildProblems(root, lesson) {
  const relative = `lessons/assets/${lesson.id}/build.json`;
  const file = path.join(root, relative);
  if (!fs.existsSync(file)) return [`${relative}: the file is missing (run "npm run solutions")`];
  let build;
  let found;
  try {
    build = JSON.parse(fs.readFileSync(file, "utf8"));
    found = validateBuild(build);
  } catch (error) {
    found = [error.message];
  }
  if (found.length > 0) return found.map((problem) => `${relative}: ${problem}`);
  return validateLessonBuild(lesson, expandMoved(build)).map((problem) => `lessons/${lesson.id}.json: ${problem}`);
}

/** Reads and validates every lesson and its build.json, throwing one error that lists all problems. */
function readLessons(root) {
  const problems = [];
  const lessons = [];
  const names = fs.readdirSync(path.join(root, "lessons")).filter((name) => name.endsWith(".json"));
  for (const name of names) {
    const source = fs.readFileSync(path.join(root, "lessons", name));
    let lesson;
    try {
      lesson = JSON.parse(source.toString("utf8"));
    } catch (error) {
      problems.push(`lessons/${name}: ${error.message}`);
      continue;
    }
    const found = validateLesson(lesson);
    if (found.length === 0 && `${lesson.id}.json` !== name) {
      found.push(`id "${lesson.id}" does not match the file name`);
    }
    problems.push(...found.map((problem) => `lessons/${name}: ${problem}`));
    if (found.length === 0) problems.push(...buildProblems(root, lesson), ...pictureProblems(root, lesson));
    lessons.push({ lesson, source });
  }
  if (problems.length > 0) throw new Error(`Invalid lessons:\n${problems.join("\n")}`);
  return lessons.sort((a, b) =>
    a.lesson.level - b.lesson.level || a.lesson.order - b.lesson.order);
}

export function readSiteUrl(root) {
  const { siteUrl } = JSON.parse(fs.readFileSync(path.join(root, "blearn.config.json"), "utf8"));
  if (!isText(siteUrl) || !/^https?:\/\//.test(siteUrl) || !URL.canParse(siteUrl)) {
    throw new Error("blearn.config.json: siteUrl must be an address that starts with https:// or http://");
  }
  return siteUrl;
}

/** Maps each output path to the exact bytes it should hold. */
function expectedOutputs(root) {
  const lessons = readLessons(root);
  const outputs = new Map([
    [SITE_LESSONS, toJson(lessons.map(({ lesson }) => lesson))],
    [EXTENSION_CONFIG, toJson({ siteUrl: readSiteUrl(root) })],
  ]);
  for (const { lesson, source } of lessons) {
    outputs.set(`${EXTENSION_LESSONS}/${lesson.id}.json`, source);
    const assets = path.join(root, "lessons/assets", lesson.id);
    if (!fs.existsSync(assets)) continue;
    for (const name of fs.readdirSync(assets)) {
      const read = () => fs.readFileSync(path.join(assets, name));
      if (name === "build.json" || picturesOf(lesson).some(([, file]) => file === name)) {
        outputs.set(`${SITE_ASSETS}/${lesson.id}/${name}`, read());
      }
      // The add-on loads the starter. A part to append is a download of the page.
      if (name === lesson.starter) {
        outputs.set(`${EXTENSION_LESSONS}/assets/${lesson.id}/${name}`, read());
      }
    }
  }
  return outputs;
}

/** Deletes a generated file and any folders that leaves empty, up to root/top. */
function removeGenerated(root, relative, top) {
  fs.rmSync(path.join(root, relative));
  let dir = path.posix.dirname(relative);
  while (dir !== top && fs.readdirSync(path.join(root, dir)).length === 0) {
    fs.rmdirSync(path.join(root, dir));
    dir = path.posix.dirname(dir);
  }
}

/**
 * Brings the copies in line with their sources. `changed` lists the output paths
 * that differed. With `check` nothing is written.
 */
export function syncLessons({ root, check = false }) {
  const outputs = expectedOutputs(root);
  const changed = [];

  for (const [relative, content] of outputs) {
    const file = path.join(root, relative);
    if (fs.existsSync(file) && fs.readFileSync(file).equals(content)) continue;
    changed.push(relative);
    if (check) continue;
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, content);
  }

  for (const dir of GENERATED_DIRS) {
    for (const relative of listFiles(root, dir)) {
      if (outputs.has(relative)) continue;
      changed.push(relative);
      if (!check) removeGenerated(root, relative, dir);
    }
  }
  return { changed };
}

function main() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const check = process.argv.includes("--check");
  try {
    const { changed } = syncLessons({ root, check });
    const list = (paths) => paths.map((relative) => `  ${relative}`).join("\n");
    if (changed.length === 0) {
      console.log("Lesson copies are up to date.");
    } else if (check) {
      console.error(`Stale copies (run "npm run sync"):\n${list(changed)}`);
      process.exitCode = 1;
    } else {
      console.log(`Updated:\n${list(changed)}`);
    }
    if (!check) return;
    const stale = staleZipFiles(root);
    if (stale.length === 0) {
      console.log("The extension zip is up to date.");
    } else {
      console.error(`The extension zip is out of date (run "npm run build:extension"):\n${list(stale)}`);
      process.exitCode = 1;
    }
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url))) {
  main();
}
