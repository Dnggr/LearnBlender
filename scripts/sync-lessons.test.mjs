import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { DOWNLOADS, hashExtension, ZIP_FILES_LIST } from "./extension-zip.mjs";
import { syncLessons, expandMoved, validateBuild, validateLesson, validateLessonBuild } from "./sync-lessons.mjs";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const LESSON_ID = "2-03-extrude";
const SITE_JSON = "web/src/generated/lessons.json";

const readJson = (file) => JSON.parse(fs.readFileSync(file, "utf8"));
const realLesson = () => readJson(path.join(repoRoot, "lessons", `${LESSON_ID}.json`));
/** The real lesson as one that uses no select modes: its Edit Mode has dots and only faces can be selected. */
function lessonWithoutModes() {
  const lesson = realLesson();
  for (const shown of [...lesson.steps, ...lesson.hotspots.flatMap((hotspot) => hotspot.make ?? [])]) delete shown.selectMode;
  return lesson;
}
const realBuild = () => readJson(path.join(repoRoot, "lessons/assets", LESSON_ID, "build.json"));

function write(root, relative, content) {
  const file = path.join(root, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, content);
}

/** A lesson with its build.json, as every lesson must have. */
function writeLesson(root, overrides = {}) {
  const lesson = { ...realLesson(), ...overrides };
  write(root, `lessons/${lesson.id}.json`, JSON.stringify(lesson, null, 2));
  write(root, `lessons/assets/${lesson.id}/build.json`, `${JSON.stringify(realBuild())}\n`);
  return lesson;
}

/** A temp root holding only blearn.config.json, deleted when the test ends. */
function tempRoot(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "blearn-sync-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  write(root, "blearn.config.json", '{ "siteUrl": "https://example.test" }');
  return root;
}

test("validateLesson accepts the real 2-03 lesson", () => {
  assert.deepEqual(validateLesson(realLesson()), []);
});

test("validateLesson reports a hotspot whose step does not exist", () => {
  const lesson = realLesson();
  lesson.hotspots[1].step = "s99";
  const problems = validateLesson(lesson);
  assert.equal(problems.length, 1);
  assert.ok(problems[0].includes(`"${lesson.hotspots[1].id}"`), problems[0]);
});

test("validateLesson wants 4 or 5 questions with an ask and a fix in a self-check", () => {
  const question = { ask: "Is it good?", fix: "Make it better." };
  const problemsOf = (selfCheck) => validateLesson({ ...realLesson(), selfCheck });
  assert.deepEqual(problemsOf(Array(4).fill(question)), []);
  for (const wrong of [[], Array(3).fill(question), Array(6).fill(question), "yes"]) assert.match(problemsOf(wrong)[0], /selfCheck must have 4 or 5/);
  assert.match(problemsOf([question, question, question, { ask: "Is it?" }])[0], /selfCheck\[3\]\.fix/);
});

test("validateLesson wants 3 to 8 different entries with a see and a fix in a tick list", () => {
  const entries = (count) => Array.from({ length: count }, (_, index) => ({ see: `Thing ${index} is there.`, fix: "Do it again." }));
  const problemsOf = (tickList) => validateLesson({ ...realLesson(), tickList });
  for (const count of [3, 8]) assert.deepEqual(problemsOf(entries(count)), []);
  for (const wrong of [[], entries(2), entries(9), "yes"]) assert.match(problemsOf(wrong)[0], /tickList must have 3 to 8/);
  assert.match(problemsOf([...entries(3), { see: "It moves." }])[0], /tickList\[3\]\.fix/);
  assert.match(problemsOf([...entries(3), entries(1)[0]])[0], /same text twice/);
});

test("validateLesson reports hints that are not exactly 3", () => {
  for (const hints of [["one", "two"], ["1", "2", "3", "4"], undefined]) {
    const problems = validateLesson({ ...realLesson(), hints });
    assert.equal(problems.length, 1);
    assert.match(problems[0], /hints.*exactly 3/);
  }
});

test("validateLesson reports a check without a label", () => {
  const lesson = realLesson();
  delete lesson.checks[2].label;
  const problems = validateLesson(lesson);
  assert.equal(problems.length, 1);
  assert.match(problems[0], /checks\[2\].*label/);
});

test("validateLesson accepts extra pick points and a view from below", () => {
  const lesson = realLesson();
  lesson.hotspots[0].also = [[1, 0.5, 0], [-1, 0, 0.25]];
  lesson.steps[0].view = "below";
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson reports extra pick points that are not lists of 3 numbers", () => {
  for (const also of ["no", null, {}, [1, 2, 3], [[1, 2]], [[1, 2, 3], [1, 2, "3"]]]) {
    const lesson = realLesson();
    lesson.hotspots[1].also = also;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(also));
    assert.match(problems[0], /hotspots\[1\]\.also/);
  }
});

test("validateLesson accepts the models a hotspot is valid on, or none", () => {
  const lesson = realLesson();
  lesson.hotspots[1].models = ["slab", "table"];
  delete lesson.hotspots[0].models;
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson accepts a hotspot on the shape that a part's animation ends with", () => {
  const lesson = realLesson();
  lesson.hotspots[1].models = ["table", "half"];
  assert.equal(validateLesson(lesson).length, 1);
  lesson.hotspots[0].make = [
    { text: "Tab.", mode: "edit" },
    { text: "Pull.", model: "half", main: true },
    { text: "Look." },
  ];
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson reports hotspot models that the lesson does not show", () => {
  for (const models of ["table", null, [], ["other"], ["table", 3]]) {
    const lesson = realLesson();
    lesson.hotspots[1].models = models;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(models));
    assert.match(problems[0], /hotspots\[1\]\.models/);
  }
});

test("validateLesson accepts a hotspot with 1 to 5 actions, or none", () => {
  const lesson = realLesson();
  const make = lesson.hotspots[1].make;
  for (const actions of [[make.at(-1)], make, undefined]) {
    lesson.hotspots[1].make = actions;
    assert.deepEqual(validateLesson(lesson), []);
  }
});

test("validateLesson accepts a part that starts from a step in Object Mode, and only from such a step", () => {
  const lesson = realLesson();
  const inMode = (mode) => lesson.steps.find((step) => step.mode === mode).id;
  const part = lesson.hotspots.find((hotspot) => hotspot.make);
  part.from = inMode("object");
  assert.deepEqual(validateLesson(lesson), []);
  for (const from of [inMode("edit"), "s99"]) {
    part.from = from;
    assert.deepEqual(validateLesson(lesson), [`hotspot "${part.id}" starts from "${from}", which is not a step in Object Mode`]);
  }
});

test("validateLesson reports one problem in make, naming the hotspot", () => {
  const cases = [
    ["not a list", (leg) => { leg.make = "Press E"; }, /make must be a list of 1 to 5 actions/],
    ["null", (leg) => { leg.make = null; }, /make must be a list of 1 to 5 actions/],
    ["empty", (leg) => { leg.make = []; }, /make must be a list of 1 to 5 actions/],
    ["6 actions", (leg) => { leg.make.unshift({ text: "Look." }); }, /make must be a list of 1 to 5 actions/],
    ["an action that is only text", (leg) => { leg.make[0] = "Press Tab."; }, /make\[0\]/],
    ["no text", (leg) => { delete leg.make[1].text; }, /make\[1\]\.text/],
    ["blank text", (leg) => { leg.make[1].text = " "; }, /make\[1\]\.text/],
    ["keys that is text", (leg) => { leg.make[0].keys = "Tab"; }, /make\[0\]\.keys/],
    ["a key that is a number", (leg) => { leg.make[1].keys = [3]; }, /make\[1\]\.keys/],
    ["an unknown mode", (leg) => { leg.make[0].mode = "sleep"; }, /make\[0\]\.mode.*object, edit/],
    ["an unknown view", (leg) => { leg.make[2].view = "side"; }, /make\[2\]\.view.*above, below/],
    ["no time", (leg) => { leg.make[2].seconds = 0; }, /make\[2\]\.seconds/],
    ["no main action", (leg) => { delete leg.make[4].main; }, /make.*exactly one/],
    ["two main actions", (leg) => { leg.make[0].main = true; }, /make.*exactly one/],
    ["do beside make", (leg) => { leg.do = ["Press Tab."]; }, /\bdo\b.*make/],
  ];
  for (const [name, spoil, expected] of cases) {
    const lesson = realLesson();
    spoil(lesson.hotspots[1]);
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], /^hotspot "leg": /, name);
    assert.match(problems[0], expected, name);
  }
});

test("validateLesson accepts a view straight at the front, the right side, the top and the bottom", () => {
  for (const view of ["front", "right", "top", "bottom"]) {
    const lesson = realLesson();
    lesson.steps[1].view = view;
    lesson.hotspots[1].make[2].view = view;
    assert.deepEqual(validateLesson(lesson), [], view);
  }
});

test("validateLesson reports an unknown view", () => {
  for (const view of ["above", "back", "side", "", null, 1]) {
    const lesson = realLesson();
    lesson.steps[2].view = view;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(view));
    assert.match(problems[0], /steps\[2\]\.view.*below/);
  }
});

test("validateLesson accepts a model for the exercise, or none", () => {
  const lesson = { ...realLesson(), exerciseModel: "bench" };
  assert.deepEqual(validateLesson(lesson), []);
  delete lesson.exerciseModel;
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson accepts exerciseFromNothing only as true, in a lesson with a starter that the exercise leaves out", () => {
  assert.deepEqual(validateLesson({ ...realLesson(), exerciseFromNothing: true }), []);
  const without = realLesson();
  delete without.starter;
  for (const lesson of [{ ...realLesson(), exerciseFromNothing: false }, { ...without, exerciseFromNothing: true }, { ...realLesson(), exerciseContinues: true, exerciseFromNothing: true }]) {
    assert.match(validateLesson(lesson)[0], /^exerciseFromNothing must be true/);
  }
});

test("validateLesson wants an exercise and steps without empty lines and without spaces around a line", () => {
  assert.deepEqual(validateLesson({ ...realLesson(), exercise: "Build it.\n- One leg.\n- One seat.\nKeep the file." }), []);
  for (const exercise of ["Build it.\n\nKeep the file.", "Build it. \nKeep the file.", "Build it.\n  - One leg."]) {
    assert.match(validateLesson({ ...realLesson(), exercise }).join(), /exercise has an empty line/);
    const lesson = realLesson();
    lesson.steps[0].text = exercise;
    assert.match(validateLesson(lesson).join(), /steps\[0\]\.text has an empty line/);
  }
});

test("validateLesson accepts exerciseContinues only as true, in a lesson with a starter", () => {
  assert.deepEqual(validateLesson({ ...realLesson(), exerciseContinues: true }), []);
  const { starter, ...without } = realLesson();
  assert.ok(starter);
  for (const lesson of [{ ...realLesson(), exerciseContinues: false }, { ...without, exerciseContinues: true }]) {
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1);
    assert.match(problems[0], /^exerciseContinues must be true/);
  }
});

test("validateLesson reports an exerciseModel that is not a shape name", () => {
  for (const exerciseModel of [5, "", null, "bench.glb", "Bench", "the bench"]) {
    const problems = validateLesson({ ...realLesson(), exerciseModel });
    assert.equal(problems.length, 1, JSON.stringify(exerciseModel));
    assert.match(problems[0], /^exerciseModel must be a shape name/);
  }
});

/** Two squares that share an edge, in a flat shape and a folded one. */
const smallBuild = () => ({
  v: 1,
  faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
  groups: { left: [0], right: [1] },
  shapes: {
    folded: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0],
    open: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
  },
});

test("validateBuild accepts a small build", () => {
  assert.deepEqual(validateBuild(smallBuild()), []);
});

/** `smallBuild` with a group of each kind. */
const groupedBuild = () => ({
  ...smallBuild(),
  edgeGroups: { seam: [[1, 2]], rim: [[0, 1], [4, 1]] },
  vertexGroups: { tips: [4, 5] },
});

test("validateBuild accepts groups of edges and of vertices", () => {
  assert.deepEqual(validateBuild(groupedBuild()), []);
});

test("validateBuild reports one problem in a group of edges or vertices", () => {
  const cases = [
    ["edge groups that are a list", (build) => { build.edgeGroups = []; }, /^edgeGroups must be an object/],
    ["vertex groups that are null", (build) => { build.vertexGroups = null; }, /^vertexGroups must be an object/],
    ["an edge group that is not a list", (build) => { build.edgeGroups.seam = 1; }, /^edgeGroups\.seam must be a list of edges/],
    ["an edge that is a number", (build) => { build.edgeGroups.seam = [1, 2]; }, /^edgeGroups\.seam must be a list of edges/],
    ["an edge with 3 ends", (build) => { build.edgeGroups.seam = [[0, 1, 2]]; }, /^edgeGroups\.seam must be a list of edges/],
    ["an edge with ends that are text", (build) => { build.edgeGroups.seam = [["1", "2"]]; }, /^edgeGroups\.seam must be a list of edges/],
    ["an edge with ends that are lists", (build) => { build.edgeGroups.seam = [[[1], [2]]]; }, /^edgeGroups\.seam must be a list of edges/],
    ["an edge that is there twice", (build) => { build.edgeGroups.seam = [[1, 2], [2, 1]]; }, /^edgeGroups\.seam.*1-2 more than once/],
    ["an edge past the last vertex", (build) => { build.edgeGroups.seam = [[1, 6]]; }, /^edgeGroups\.seam.*1-6.*no face has/],
    ["an edge across a face", (build) => { build.edgeGroups.rim.push([0, 2]); }, /^edgeGroups\.rim.*0-2.*no face has/],
    ["a vertex group that is not a list", (build) => { build.vertexGroups.tips = 4; }, /^vertexGroups\.tips must be a list/],
    ["a vertex past the last one", (build) => { build.vertexGroups.tips = [6]; }, /^vertexGroups\.tips.*vertex 6.*6 vertices/],
    ["a name for faces and edges", (build) => { build.edgeGroups.left = [[1, 2]]; }, /"left".*groups and edgeGroups/],
    ["a name for edges and vertices", (build) => { build.vertexGroups.seam = [1]; }, /"seam".*edgeGroups and vertexGroups/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = groupedBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

const IRON = { color: "#7A7D82", metallic: 1, roughness: 0.2 };
/** `smallBuild` whose open shape is iron, with a right square of its own. */
const paintedBuild = () => ({ ...smallBuild(), paints: { open: { "*": { ...IRON }, right: { ...IRON, metallic: 0 } } } });

const RUST = { pattern: "noise", scale: 3, box: [-0.5, -0.5, 0, 1, 1, 1.1], ramp: [[0.45, "#3C3F45"], [0.55, "#B5602D"]], metallic: 1, roughness: 0.2 };
const WOOD = { pattern: "wave", scale: 5, box: [0.5, 0.5, 0, 0.8, 0.8, 0.8], distortion: 5, along: "z", ramp: [[0, "#5A3417"], [1, "#A86F3C"]], metallic: 0, roughness: 0.8 };

test("validateBuild accepts paints for the faces of a shape", () => {
  assert.deepEqual(validateBuild(paintedBuild()), []);
  const { ramp: _ramp, ...clouds } = RUST;
  for (const paint of [RUST, WOOD, clouds, { ...RUST, ramp: [[0.5, "#000000"], [0.5, "#FFFFFF"]] }]) {
    assert.deepEqual(validateBuild({ ...smallBuild(), paints: { open: { "*": paint } } }), [], JSON.stringify(paint));
  }
  assert.deepEqual(validateBuild({ ...smallBuild(), paints: { folded: { left: IRON } } }), []);
});

test("validateBuild reports one problem in the paints", () => {
  const cases = [
    ["a list", (build) => { build.paints = []; }, /^paints must be an object/],
    ["a shape the build does not have", (build) => { build.paints = { shut: { "*": IRON } }; }, /^paints\.shut.*shape/],
    ["a name every object has", (build) => { build.paints = { constructor: { "*": IRON } }; }, /^paints\.constructor.*shape/],
    ["no paint for a shape", (build) => { build.paints.open = {}; }, /^paints\.open must be an object with a paint/],
    ["a paint in place of the groups", (build) => { build.paints.open = "#7A7D82"; }, /^paints\.open must be an object with a paint/],
    ["an unknown group", (build) => { build.paints.open = { middle: IRON }; }, /^paints\.open.*"middle".*not a group of faces/],
    ["a group of edges", (build) => { build.edgeGroups = { seam: [[1, 2]] }; build.paints.open = { seam: IRON }; }, /^paints\.open.*"seam".*not a group of faces/],
    ["a paint that is text", (build) => { build.paints.open.right = "red"; }, /^paints\.open\.right is not a paint/],
    ["a color name", (build) => { build.paints.open["*"].color = "gray"; }, /^paints\.open\.\* needs a color/],
    ["a Hex code in small letters", (build) => { build.paints.open["*"].color = "#7a7d82"; }, /^paints\.open\.\* needs a color/],
    ["no Metallic", (build) => { delete build.paints.open.right.metallic; }, /^paints\.open\.right needs metallic/],
    ["a Roughness above 1", (build) => { build.paints.open.right.roughness = 1.2; }, /^paints\.open\.right needs roughness/],
    ["a Roughness that is text", (build) => { build.paints.open.right.roughness = "0.2"; }, /^paints\.open\.right needs roughness/],
    ["something the viewer does not know", (build) => { build.paints.open.right.glow = 1; }, /^paints\.open\.right has glow/],
    ["an unknown pattern", (build) => { build.paints.open.right = { ...RUST, pattern: "voronoi" }; }, /^paints\.open\.right has the pattern "voronoi"/],
    ["a pattern and a color", (build) => { build.paints.open.right = { ...RUST, color: "#7A7D82" }; }, /^paints\.open\.right has color/],
    ["a pattern without a scale", (build) => { build.paints.open.right = { ...RUST, scale: "5" }; }, /^paints\.open\.right needs a scale/],
    ["a pattern without a box", (build) => { const { box: _box, ...rest } = RUST; build.paints.open.right = rest; }, /^paints\.open\.right needs a box/],
    ["a box without a size", (build) => { build.paints.open.right = { ...RUST, box: [0, 0, 0, 1, 1, 0] }; }, /^paints\.open\.right needs a box/],
    ["a ramp with three stops", (build) => { build.paints.open.right = { ...RUST, ramp: [...RUST.ramp, [1, "#FFFFFF"]] }; }, /^paints\.open\.right needs a ramp of 2 stops/],
    ["a ramp from right to left", (build) => { build.paints.open.right = { ...RUST, ramp: [RUST.ramp[1], RUST.ramp[0]] }; }, /^paints\.open\.right needs a ramp of 2 stops/],
    ["a stop with a color name", (build) => { build.paints.open.right = { ...RUST, ramp: [[0, "black"], [1, "#FFFFFF"]] }; }, /^paints\.open\.right needs a ramp of 2 stops/],
    ["noise with a distortion", (build) => { build.paints.open.right = { ...RUST, distortion: 5 }; }, /^paints\.open\.right has distortion.*for noise/],
    ["a wave without a distortion", (build) => { const { distortion: _distortion, ...rest } = WOOD; build.paints.open.right = rest; }, /^paints\.open\.right needs a distortion/],
    ["a wave across", (build) => { build.paints.open.right = { ...WOOD, along: "diagonal" }; }, /^paints\.open\.right needs along/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = paintedBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

/** One pixel, a UV map for both squares and a paint that lays the one on the other. */
const PIXEL = { size: 1, colors: ["#000000"], pixels: "AA==" };
const DOTTED = { image: "dot", uv: "flat", metallic: 0, roughness: 0.5 };
const picturedBuild = () => ({
  ...smallBuild(),
  images: { dot: { ...PIXEL } },
  uvs: { flat: [[0, 0, 1, 0, 1, 1, 0, 1], [0, 0, 1, 0, 1, 1, 0, 1]] },
  paints: { open: { "*": { ...DOTTED } } },
});

test("validateBuild accepts a picture on a UV map", () => {
  assert.deepEqual(validateBuild(picturedBuild()), []);
  const drawn = picturedBuild();
  drawn.images.dot = { size: 1, colors: drawn.images.dot.colors, runs: "AAA=" };
  assert.deepEqual(validateBuild(drawn), []);
  const tilted = picturedBuild();
  tilted.paints.open = { left: { ...DOTTED, normals: "dot" }, "*": { color: "#000000", normals: "dot", uv: "flat", metallic: 1, roughness: 0.5 } };
  assert.deepEqual(validateBuild(tilted), []);
});

test("validateBuild reports one problem in a picture or a UV map", () => {
  const cases = [
    ["images that are a list", (build) => { build.images = []; delete build.paints; }, /^images must be an object/],
    ["an image that is an address", (build) => { build.images.dot = "dot.png"; }, /^images\.dot is not a picture/],
    ["an image without a size", (build) => { build.images.dot.size = 0; }, /^images\.dot needs a size/],
    ["an image with a color name", (build) => { build.images.dot.colors = ["black"]; }, /^images\.dot needs 1 to 256 colors/],
    ["an image with a pixel too many", (build) => { build.images.dot.pixels = "AAA="; }, /^images\.dot needs pixels/],
    ["pixels that are no base64", (build) => { build.images.dot.pixels = "A*=="; }, /^images\.dot needs pixels/],
    ["a pixel of a color it does not have", (build) => { build.images.dot.pixels = "AQ=="; }, /^images\.dot needs pixels/],
    ["an image with both pixels and runs", (build) => { build.images.dot.runs = "AAA="; }, /^images\.dot needs either/],
    ["an image without pixels", (build) => { delete build.images.dot.pixels; }, /^images\.dot needs either/],
    ["runs that are too long", (build) => { build.images.dot = { size: 1, colors: ["#000000"], runs: "AAE=" }; }, /^images\.dot needs runs/],
    ["runs of a color it does not have", (build) => { build.images.dot = { size: 1, colors: ["#000000"], runs: "AQA=" }; }, /^images\.dot needs runs/],
    ["half a run", (build) => { build.images.dot = { size: 1, colors: ["#000000"], runs: "AAAA" }; }, /^images\.dot needs runs/],
    ["an image over one that comes later", (build) => { build.images.top = { size: 1, colors: ["#000000"], runs: "AQA=", over: "last" }; build.images.last = { ...PIXEL }; }, /^images\.top lies over "last"/],
    ["images of different sizes", (build) => { build.images.large = { ...PIXEL, size: 2, pixels: "AAAAAA==" }; }, /^images must all have the same size/],
    ["uvs that are a list", (build) => { build.uvs = []; delete build.paints; }, /^uvs must be an object/],
    ["a UV map without a face", (build) => { build.uvs.flat.pop(); }, /^uvs\.flat must have a U and a V/],
    ["a UV map without a corner", (build) => { build.uvs.flat[1].splice(0, 2); }, /^uvs\.flat must have a U and a V/],
    ["a paint with an unknown image", (build) => { build.paints.open["*"].image = "line"; }, /^paints\.open\.\* names the image "line"/],
    ["a paint with an unknown UV map", (build) => { build.paints.open["*"].uv = "round"; }, /^paints\.open\.\* names the uv "round"/],
    ["a paint with an image and no UV map", (build) => { delete build.paints.open["*"].uv; }, /^paints\.open\.\* needs uv/],
    ["a paint with an unknown normal map", (build) => { build.paints.open["*"].normals = "line"; }, /^paints\.open\.\* names the normals "line"/],
    ["a color with a normal map and no UV map", (build) => { build.paints.open["*"] = { color: "#000000", normals: "dot", metallic: 0, roughness: 0.5 }; }, /^paints\.open\.\* needs normals and uv together/],
    ["a paint with an image and a color", (build) => { build.paints.open["*"].color = "#000000"; }, /^paints\.open\.\* has color.*for image/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = picturedBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

/** `smallBuild` whose right square is made by a modifier once it is open. */
const mirroredBuild = () => ({ ...smallBuild(), byModifier: { open: ["right"] } });

test("validateBuild accepts groups of faces that a modifier makes in a shape", () => {
  assert.deepEqual(validateBuild(mirroredBuild()), []);
});

test("validateBuild reports one problem in what a modifier makes", () => {
  const cases = [
    ["a list", (build) => { build.byModifier = []; }, /^byModifier must be an object/],
    ["a shape the build does not have", (build) => { build.byModifier = { shut: ["right"] }; }, /^byModifier\.shut.*shape/],
    ["a name every object has", (build) => { build.byModifier = { constructor: ["right"] }; }, /^byModifier\.constructor.*shape/],
    ["groups that are text", (build) => { build.byModifier.open = "right"; }, /^byModifier\.open must be a non-empty list/],
    ["no groups", (build) => { build.byModifier.open = []; }, /^byModifier\.open must be a non-empty list/],
    ["an unknown group", (build) => { build.byModifier.open = ["right", "middle"]; }, /^byModifier\.open.*"middle".*not a group of faces/],
    ["a group of edges", (build) => { build.edgeGroups = { seam: [[1, 2]] }; build.byModifier.open = ["seam"]; }, /^byModifier\.open.*"seam".*not a group of faces/],
    ["a group that is a number", (build) => { build.byModifier.open = [1]; }, /^byModifier\.open.*1.*not a group of faces/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = mirroredBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateBuild accepts a cage under what a modifier makes, and smooth shapes, and reports one problem in them", () => {
  const cagedBuild = () => ({ ...mirroredBuild(), cage: { open: ["left"] }, smooth: ["open"], clay: ["open"] });
  assert.deepEqual(validateBuild(cagedBuild()), []);
  assert.deepEqual(validateBuild({ ...cagedBuild(), cageInFront: true }), []);
  const cases = [
    ["a cage that is a list", (build) => { build.cage = []; }, /^cage must be an object/],
    ["a cage of a shape the build does not have", (build) => { build.cage = { shut: ["left"] }; }, /^cage\.shut.*shape/],
    ["a cage without groups", (build) => { build.cage.open = []; }, /^cage\.open must be a non-empty list/],
    ["a cage in an unknown group", (build) => { build.cage.open = ["middle"]; }, /^cage\.open.*"middle".*not a group of faces/],
    ["a cage in front that is not true", (build) => { build.cageInFront = 1; }, /^cageInFront must be true/],
    ["a cage in front without a cage", (build) => { delete build.cage; build.cageInFront = true; }, /^cageInFront must be true, in a build with a cage/],
    ["a cage where no modifier makes anything", (build) => { delete build.byModifier; }, /^cage\.open needs other groups in byModifier\.open/],
    ["a cage that the modifier also makes", (build) => { build.cage.open = ["right"]; }, /^cage\.open needs other groups in byModifier\.open/],
    ["smooth that is an object", (build) => { build.smooth = { open: true }; }, /^smooth must be a non-empty list/],
    ["no smooth shapes", (build) => { build.smooth = []; }, /^smooth must be a non-empty list/],
    ["a smooth shape twice", (build) => { build.smooth = ["open", "open"]; }, /^smooth must be a non-empty list of different/],
    ["a smooth shape the build does not have", (build) => { build.smooth = ["shut"]; }, /^smooth names "shut"/],
    ["wire in a group the build does not have", (build) => { build.wire = { [Object.keys(build.shapes)[0]]: ["shut"] }; }, /^wire\..* names "shut"/],
    ["a group of clay the build does not have", (build) => { build.clayGroups = ["shut"]; }, /^clayGroups must be a non-empty list/],
    ["no clay shapes", (build) => { build.clay = []; }, /^clay must be a non-empty list/],
    ["a clay shape the build does not have", (build) => { build.clay = ["shut"]; }, /^clay names "shut"/],
    ["a smooth shape every object has", (build) => { build.smooth = ["constructor"]; }, /^smooth names "constructor"/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = cagedBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

/** `smallBuild` with a seam in the middle once it is open, and a shape on the way there. */
const seamedBuild = () => {
  const { shapes, ...rest } = smallBuild();
  return { ...rest, shapes: { ...shapes, half: [...shapes.open] }, edgeGroups: { seam: [[1, 2]] }, seams: { open: ["seam"] }, between: { folded: { open: ["half"] } } };
};

test("validateBuild accepts seams, and shapes between two others", () => {
  assert.deepEqual(validateBuild(seamedBuild()), []);
});

test("validateBuild reports one problem in the seams or in what is between two shapes", () => {
  const cases = [
    ["seams that are a list", (build) => { build.seams = []; }, /^seams must be an object/],
    ["seams of an unknown shape", (build) => { build.seams = { shut: ["seam"] }; }, /^seams\.shut.*shape/],
    ["seams that are text", (build) => { build.seams.open = "seam"; }, /^seams\.open must be a non-empty list/],
    ["no seams for a shape", (build) => { build.seams.open = []; }, /^seams\.open must be a non-empty list/],
    ["seams that are faces", (build) => { build.seams.open = ["left"]; }, /^seams\.open.*"left".*not a group of edges/],
    ["between that is a list", (build) => { build.between = []; }, /^between must be an object/],
    ["a way from a shape that is a list", (build) => { build.between.folded = ["half"]; }, /^between\.folded must be an object/],
    ["no shapes on the way", (build) => { build.between.folded.open = []; }, /^between\.folded\.open must be a non-empty list/],
    ["an unknown shape on the way", (build) => { build.between.folded.open = ["shut"]; }, /^between\.folded\.open names "shut"/],
    ["a way to an unknown shape", (build) => { build.between.folded = { shut: ["half"] }; }, /^between\.folded\.shut names "shut"/],
    ["a way from an unknown shape", (build) => { build.between = { shut: { open: ["half"] } }; }, /^between\.shut\.open names "shut"/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = seamedBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateLessonBuild refuses to select what a modifier makes, in the shapes where it does", () => {
  // As if a modifier made the sides of the legs of the table in 2-03, and they were real mesh in the bench.
  const build = () => ({ ...realBuild(), byModifier: { table: ["leg_sides"] } });
  const refused = (where) => new RegExp(`${where}.*"leg_sides".*a modifier makes.*"table"`);
  assert.deepEqual(validateLessonBuild(realLesson(), build()), []);

  const cases = [
    ["a step", (lesson) => { lesson.steps[7].select = ["feet", "leg_sides"]; }, refused('step "s8": select')],
    ["an action", (lesson) => { lesson.hotspots[1].make[4].select = ["leg_sides"]; }, refused('hotspot "leg": make\\[4\\]\\.select')],
    // The action before it selects them where they are still mesh, and this one only changes the shape.
    ["an action that keeps a selection", (lesson) => { lesson.hotspots[1].make[3].select = ["feet", "leg_sides"]; }, refused('hotspot "leg": make\\[4\\]\\.select')],
  ];
  for (const [name, spoil, expected] of cases) {
    const lesson = realLesson();
    spoil(lesson);
    const problems = validateLessonBuild(lesson, build());
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
    // The same faces can be selected in a shape that the build does not name.
    assert.deepEqual(validateLessonBuild(lesson, { ...realBuild(), byModifier: { bench: ["leg_sides"] } }), [], name);
  }
});

test("validateLesson reports an unknown select mode", () => {
  for (const selectMode of ["faces", "", null, 3]) {
    const lesson = realLesson();
    lesson.steps[2].selectMode = selectMode;
    lesson.hotspots[1].make[1].selectMode = selectMode;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 2, JSON.stringify(selectMode));
    assert.match(problems[0], /steps\[2\]\.selectMode must be one of: vertex, edge, face/);
    assert.match(problems[1], /^hotspot "leg": make\[1\]\.selectMode must be one of: vertex, edge, face/);
  }
});

/** The real lesson with a select mode wherever one is needed once a lesson uses them. */
const lessonInMode = (selectMode) => {
  const lesson = lessonWithoutModes();
  for (const step of lesson.steps) if (step.mode === "edit") step.selectMode = selectMode;
  for (const { make } of lesson.hotspots) if (make) make[0].selectMode = selectMode;
  return lesson;
};

/** The real build with one edge and one corner of a foot as groups. */
const editBuild = () => ({ ...realBuild(), edgeGroups: { foot_edge: [[0, 3]] }, vertexGroups: { foot_corner: [0] } });

test("validateLessonBuild accepts groups that the select mode can hold", () => {
  for (const [selectMode, select] of [
    ["face", ["feet"]],
    ["edge", ["feet", "foot_edge"]],
    ["vertex", ["feet", "foot_edge", "foot_corner"]],
  ]) {
    const lesson = lessonInMode(selectMode);
    lesson.steps[4].select = select;
    // Said once, in the first action, it holds for the actions after it.
    lesson.hotspots[1].make[3].select = select;
    assert.deepEqual(validateLesson(lesson), []);
    assert.deepEqual(validateLessonBuild(lesson, editBuild()), [], selectMode);
  }
});

test("validateLessonBuild reports a selection that the select mode can't hold", () => {
  const cases = [
    ["edges in face mode", (lesson) => { Object.assign(lesson.steps[4], { selectMode: "face", select: ["foot_edge"] }); }, /step "s5": select.*"foot_edge".*selectMode edge or vertex/],
    ["a vertex in edge mode", (lesson) => { Object.assign(lesson.steps[4], { selectMode: "edge", select: ["foot_corner"] }); }, /step "s5": select.*"foot_corner".*selectMode vertex/],
    ["an action after face mode", (lesson) => { lesson.hotspots[1].make[1].selectMode = "face"; lesson.hotspots[1].make[3].select = ["foot_edge"]; }, /hotspot "leg": make\[3\]\.select.*"foot_edge"/],
    ["a select mode in Object Mode", (lesson) => { lesson.steps[0].selectMode = "face"; }, /step "s1": selectMode has no meaning in Object Mode/],
    ["a selection in Texture Paint", (lesson) => { Object.assign(lesson.steps[0], { mode: "paint", select: ["feet"] }); }, /step "s1": select has no meaning in Texture Paint/],
    ["a selection in Unity", (lesson) => { Object.assign(lesson.steps[0], { mode: "unity", select: ["feet"] }); }, /step "[^"]+": select has no meaning in Unity$/],
    ["a selection in Sculpt Mode", (lesson) => { Object.assign(lesson.steps[0], { mode: "sculpt", select: ["feet"] }); }, /step "s1": select has no meaning in Sculpt Mode/],
    ["a select mode in Texture Paint", (lesson) => { Object.assign(lesson.steps[0], { mode: "paint", selectMode: "face" }); }, /step "s1": selectMode has no meaning in Texture Paint/],
    ["an action's select mode before Edit Mode", (lesson) => { delete lesson.hotspots[1].make[0].mode; lesson.hotspots[1].make[0].selectMode = "face"; }, /hotspot "leg": make\[0\]\.selectMode has no meaning in Object Mode/],
    ["edges as the faces of a part", (lesson) => { lesson.hotspots[1].faces = ["foot_edge"]; }, /hotspot "leg": faces.*"foot_edge".*not a group of faces/],
    ["a name in none of the three", (lesson) => { Object.assign(lesson.steps[4], { selectMode: "vertex", select: ["hands"] }); }, /step "s5".*"hands", which build\.json does not have/],
    ["an Edit Mode step without a select mode", (lesson) => { delete lesson.steps[3].selectMode; }, /step "s4": selectMode is missing/],
    ["a part that enters Edit Mode without one", (lesson) => { delete lesson.hotspots[1].make[0].selectMode; lesson.hotspots[1].make[1].selectMode = "face"; }, /hotspot "leg": make\[0\]\.selectMode is missing/],
  ];
  for (const [name, spoil, expected] of cases) {
    const lesson = lessonInMode("face");
    spoil(lesson);
    const problems = validateLessonBuild(lesson, editBuild());
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateLessonBuild only lets a lesson without select modes select faces", () => {
  const lesson = lessonWithoutModes();
  lesson.steps[4].select = ["foot_edge"];
  const problems = validateLessonBuild(lesson, editBuild());
  assert.equal(problems.length, 1);
  assert.match(problems[0], /step "s5": select.*"foot_edge".*selectMode edge or vertex/);
});

test("an empty select clears the selection, in a step and in an action", () => {
  for (const lesson of [lessonWithoutModes(), lessonInMode("vertex")]) {
    lesson.steps[4].select = [];
    lesson.hotspots[1].make[4].select = [];
    assert.deepEqual([...validateLesson(lesson), ...validateLessonBuild(lesson, editBuild())], []);
  }
});

test("together is for an action that selects something in a select mode", () => {
  const lesson = lessonInMode("edge");
  lesson.hotspots[1].make[3] = { ...lesson.hotspots[1].make[3], select: ["foot_edge"], together: true };
  assert.deepEqual([...validateLesson(lesson), ...validateLessonBuild(lesson, editBuild())], []);
  for (const together of [false, "yes", null, 1]) {
    lesson.hotspots[1].make[3].together = together;
    assert.deepEqual(validateLesson(lesson), ['hotspot "leg": make[3].together must be true or left out']);
  }
  for (const select of [undefined, []]) {
    const wrong = lessonInMode("edge");
    Object.assign(wrong.hotspots[1].make[3], { select, together: true });
    const problems = validateLessonBuild(wrong, editBuild());
    assert.equal(problems.length, 1, problems.join(" / "));
    assert.match(problems[0], /hotspot "leg": make\[3\]\.together needs a select/);
  }
  const old = lessonWithoutModes();
  old.hotspots[1].make[3].together = true;
  assert.match(validateLessonBuild(old, editBuild()).join(), /hotspot "leg": make\[3\]\.together needs a selectMode/);
});

test("validateBuild accepts the groups of faces that are objects, and reports one problem in them", () => {
  assert.deepEqual(validateBuild({ ...groupedBuild(), objects: ["right", "left"] }), []);
  for (const [name, objects, expected] of [
    ["an object", { left: [0] }, /^objects must be a non-empty list of different group names/],
    ["an empty list", [], /^objects must be a non-empty list/],
    ["a name twice", ["left", "left"], /^objects must be a non-empty list of different/],
    ["a number", ["left", 1], /^objects must be a non-empty list/],
    ["a group of edges", ["left", "seam"], /^objects names "seam", which is not a group of faces/],
    ["an unknown name", ["left", "middle"], /^objects names "middle", which is not a group of faces/],
    ["a name every object has", ["constructor"], /^objects names "constructor"/],
  ]) {
    const problems = validateBuild({ ...groupedBuild(), objects });
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateBuild accepts an object of several groups, and reports one problem in it", () => {
  assert.deepEqual(validateBuild({ ...groupedBuild(), objects: ["table"], objectGroups: { table: ["left", "right"] } }), []);
  for (const [name, objects, objectGroups, expected] of [
    ["a list", ["left"], ["left"], /^objectGroups must map/],
    ["no object", ["left"], { table: ["right"] }, /^objectGroups names "table", which objects does not name/],
    ["the name of a group", ["left"], { left: ["left", "right"] }, /^objectGroups names "left", which is a group itself/],
    ["an unknown group", ["table"], { table: ["left", "middle"] }, /^objectGroups\.table names "middle", which is not a group of faces/],
    ["no groups", ["table"], { table: [] }, /^objectGroups\.table must be a non-empty list/],
    ["a group in two objects", ["table", "right"], { table: ["left", "right"] }, /^the group "right" is in more than one object/],
  ]) {
    const problems = validateBuild({ ...groupedBuild(), objects, objectGroups });
    assert.equal(problems.length, 1, `${name}: ${problems.join(" | ")}`);
    assert.match(problems[0], expected, name);
  }
});

/** The real build, with its top and its feet as two objects. */
const objectsBuild = () => ({ ...realBuild(), objects: ["top", "feet"] });
/** The real lesson with a part whose actions stay in Object Mode. */
const lessonOfObjects = () => {
  const lesson = lessonWithoutModes();
  lesson.hotspots[1].make = [{ text: "Click it.", select: ["top", "feet"], active: "feet" }, { text: "Move it.", model: "table", main: true }, { text: "Click nothing.", select: [] }];
  return lesson;
};

test("an Object Mode step and action can select the objects of a build that names them", () => {
  const lesson = lessonOfObjects();
  Object.assign(lesson.steps[0], { select: ["top", "feet"], active: "top" });
  lesson.steps[9].select = ["feet"]; // selected, and none is active
  lesson.steps[10].select = [];
  assert.deepEqual([0, 9, 10].map((step) => lesson.steps[step].mode), ["object", "object", "object"]);
  assert.deepEqual([...validateLesson(lesson), ...validateLessonBuild(lesson, objectsBuild())], []);
  // In Edit Mode `active` is the object that is edited, and nothing of it has to be selected.
  lesson.steps[6].active = "feet";
  assert.deepEqual(validateLessonBuild(lesson, objectsBuild()), []);
  // Edit Mode still selects groups of faces, whether they are objects or not.
  assert.equal(lesson.steps[6].mode, "edit");
  assert.deepEqual(lesson.steps[6].select, ["feet"]);
});

test("validateLesson reports an active object that is not a name", () => {
  for (const active of ["", null, 3, ["top"], "Top"]) {
    const lesson = lessonOfObjects();
    lesson.steps[0].active = active;
    lesson.hotspots[1].make[0].active = active;
    assert.deepEqual(validateLesson(lesson), [
      "steps[0].active must be the name of an object, made of a-z, 0-9 and _",
      `hotspot "leg": make[0].active must be the name of an object, made of a-z, 0-9 and _`,
    ], JSON.stringify(active));
  }
});

test("validateLessonBuild reports one problem in the objects a lesson selects", () => {
  const cases = [
    ["a group that is no object", (lesson) => { lesson.steps[0].select = ["under"]; }, /step "s1": select names the group "under", which is not one of the objects \(top, feet\)/],
    ["an unknown name", (lesson) => { lesson.steps[0].select = ["hands"]; }, /step "s1": select names the group "hands", which is not one of the objects/],
    ["a select that is not a list", (lesson) => { lesson.steps[0].select = "top"; }, /step "s1": select must be a list of objects/],
    ["an active object that is not selected", (lesson) => { Object.assign(lesson.steps[0], { select: ["top"], active: "feet" }); }, /step "s1": active is "feet", which select does not name/],
    ["an active object with nothing selected", (lesson) => { lesson.steps[0].active = "top"; }, /step "s1": active is "top", which select does not name/],
    ["an active object in Edit Mode that is none", (lesson) => { lesson.steps[4].active = "under"; }, /step "s5": active names "under", which is not one of the objects \(top, feet\)/],
    ["an action with a group that is no object", (lesson) => { lesson.hotspots[1].make[0] = { text: "x", select: ["under"] }; }, /hotspot "leg": make\[0\]\.select names the group "under", which is not one of the objects/],
    ["an action with an active object that is not selected", (lesson) => { lesson.hotspots[1].make[0].active = "under"; }, /hotspot "leg": make\[0\]\.active is "under", which select does not name/],
    ["an action with an active object and no select", (lesson) => { lesson.hotspots[1].make[1].active = "feet"; }, /hotspot "leg": make\[1\]\.active is "feet", which select does not name/],
    ["an action that changes the mode with objects selected", (lesson) => { lesson.hotspots[1].make[1].mode = "edit"; }, /hotspot "leg": make\[1\] changes the mode, so it must give select/],
    ["an action with an active object in Edit Mode that is none", (lesson) => { lesson.hotspots[1].make[2] = { text: "x", mode: "edit", select: ["feet"], active: "under" }; }, /hotspot "leg": make\[2\]\.active names "under", which is not one of the objects/],
  ];
  for (const [name, spoil, expected] of cases) {
    const lesson = lessonOfObjects();
    spoil(lesson);
    const problems = validateLessonBuild(lesson, objectsBuild());
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("a build without objects has no selected objects", () => {
  const lesson = lessonOfObjects();
  Object.assign(lesson.steps[0], { select: ["top"], active: "top" });
  assert.deepEqual(validateLessonBuild(lesson, realBuild()), [
    `step "s1": active needs a build.json that names its objects`,
    `step "s1": select has no meaning in Object Mode, because build.json names no objects`,
    `hotspot "leg": make[0].active needs a build.json that names its objects`,
  ]);
});

test("validateBuild reports one problem that names the cause", () => {
  const cases = [
    ["v is not 1", (build) => { build.v = 2; }, /^v must be 1/],
    ["no faces", (build) => { build.faces = []; build.groups = {}; }, /^faces must be a non-empty list/],
    ["a face with 2 vertices", (build) => { build.faces[1] = [1, 4]; }, /^faces\[1\].*3 or more/],
    ["a vertex past the last one", (build) => { build.faces[1][2] = 6; }, /^faces\[1\].*vertex 6,.*6 vertices/],
    ["a negative vertex", (build) => { build.faces[1][2] = -1; }, /^faces\[1\].*vertex -1/],
    ["a shape cut short", (build) => { build.shapes.open.pop(); }, /^shapes\.open.*multiple of 3/],
    ["shapes of different lengths", (build) => { build.shapes.open.push(0, 0, 0); }, /^shapes\.open has 21 numbers.*shapes\.folded has 18/],
    ["a number that is not finite", (build) => { build.shapes.open[4] = NaN; }, /^shapes\.open.*finite/],
    ["a missing number", (build) => { build.shapes.open[4] = null; }, /^shapes\.open.*finite/],
    ["an empty shape", (build) => { build.shapes = { open: [] }; }, /^shapes\.open must be a non-empty list/],
    ["a face past the last one", (build) => { build.groups.right = [2]; }, /^groups\.right.*face 2.*2 faces/],
    ["a group that is not a list", (build) => { build.groups.right = 1; }, /^groups\.right must be a list/],
    ["no groups", (build) => { delete build.groups; }, /^groups must be an object/],
    ["empty shapes", (build) => { build.shapes = {}; }, /^shapes must name at least one shape/],
    ["no shapes", (build) => { delete build.shapes; }, /^shapes must name at least one shape/],
  ];
  for (const [name, spoil, expected] of cases) {
    const build = smallBuild();
    spoil(build);
    const problems = validateBuild(build);
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateBuild reports a value that is not an object", () => {
  for (const value of [null, [], "build", 1]) {
    assert.deepEqual(validateBuild(value), ["build must be a JSON object"]);
  }
});

test("validateLessonBuild accepts the real lesson with its build", () => {
  assert.deepEqual(validateLessonBuild(lessonWithoutModes(), realBuild()), []);
});

test("validateLessonBuild reports one problem that names the step, hotspot or field", () => {
  const cases = [
    ["a step's shape", (lesson) => { lesson.steps[0].model = "chair"; }, /step "s1".*"chair"/],
    ["the goal's shape", (lesson) => { lesson.goal.model = "chair"; }, /goal\.model.*"chair"/],
    ["a name every object has", (lesson) => { lesson.steps[0].model = "constructor"; }, /step "s1".*"constructor"/],
    ["an unknown group", (lesson) => { lesson.steps[4].select = ["feet", "hands"]; }, /step "s5".*"hands"/],
    ["a select that is not a list", (lesson) => { lesson.steps[4].select = "feet"; }, /step "s5".*select must be/],
    ["a part with no faces", (lesson) => { lesson.hotspots[1].faces = []; }, /hotspot "leg".*faces must be/],
    ["select in Object Mode", (lesson) => { lesson.steps[0].select = ["feet"]; }, /step "s1".*select.*Object Mode/],
    ["no mode", (lesson) => { delete lesson.steps[2].mode; }, /step "s3".*mode must be/],
    ["a wrong mode", (lesson) => { lesson.steps[2].mode = "sleep"; }, /step "s3".*mode must be/],
    ["an unknown group of a part", (lesson) => { lesson.hotspots[1].faces = ["hands"]; }, /hotspot "leg".*faces.*"hands"/],
    ["faces that is not a list", (lesson) => { lesson.hotspots[1].faces = "feet"; }, /hotspot "leg".*faces must be/],
    ["an unknown shape of a part", (lesson) => { lesson.hotspots[0].models = ["slab", "chair"]; }, /hotspot "top".*models.*"chair"/],
    ["an unknown shape of an action", (lesson) => { lesson.hotspots[1].make[4].model = "chair"; }, /hotspot "leg".*make\[4\]\.model.*"chair"/],
    ["an unknown group of an action", (lesson) => { lesson.hotspots[1].make[3].select = ["hands"]; }, /hotspot "leg".*make\[3\]\.select.*"hands"/],
    ["an action's select that is not a list", (lesson) => { lesson.hotspots[1].make[3].select = "feet"; }, /hotspot "leg".*make\[3\]\.select must be/],
    ["the exercise's shape", (lesson) => { lesson.exerciseModel = "chair"; }, /exerciseModel.*"chair"/],
  ];
  for (const [name, spoil, expected] of cases) {
    const lesson = lessonWithoutModes();
    spoil(lesson);
    const problems = validateLessonBuild(lesson, realBuild());
    assert.equal(problems.length, 1, `${name}: ${problems.join(" / ")}`);
    assert.match(problems[0], expected, name);
  }
});

test("validateLessonBuild accepts a closeup of groups of faces, and an action that goes back to the whole lesson", () => {
  const [lesson, build] = [lessonWithoutModes(), realBuild()];
  lesson.steps[2].closeup = ["feet"];
  lesson.hotspots.find((h) => h.make).make[0].closeup = ["feet", "leg_sides"];
  lesson.hotspots.find((h) => h.make).make[1].closeup = [];
  assert.deepEqual(validateLessonBuild(lesson, build), []);
});

test("validateLessonBuild checks the faces that Face Orientation shows in red", () => {
  const [lesson, build] = [lessonWithoutModes(), realBuild()];
  lesson.steps[2].inwards = ["feet"];
  lesson.hotspots.find((h) => h.make).make[0].inwards = ["feet"];
  lesson.hotspots.find((h) => h.make).make[1].inwards = [];
  assert.deepEqual(validateLessonBuild(lesson, build), []);
  lesson.steps[2].inwards = [];
  lesson.hotspots.find((h) => h.make).make[0].inwards = ["wheels"];
  const problems = validateLessonBuild(lesson, build);
  assert.equal(problems.length, 2);
  assert.match(problems[0], /step "s3": inwards must be a non-empty list/);
  assert.match(problems[1], /make\[0\]\.inwards names the group "wheels"/);
});

test("validateLessonBuild reports a closeup that is not a list of groups of faces", () => {
  for (const [closeup, expected] of [[[], /non-empty list/], ["feet", /non-empty list/], [["wheels"], /"wheels", which build.json does not have/]]) {
    const [lesson, build] = [lessonWithoutModes(), realBuild()];
    lesson.steps[2].closeup = closeup;
    const problems = validateLessonBuild(lesson, build);
    assert.equal(problems.length, 1, JSON.stringify(closeup));
    assert.match(problems[0], /step "s3": closeup/);
    assert.match(problems[0], expected);
  }
  const [lesson, build] = [lessonWithoutModes(), realBuild()];
  lesson.hotspots.find((h) => h.make).make[0].closeup = ["wheels"];
  assert.match(validateLessonBuild(lesson, build).join(), /make\[0\]\.closeup names the group "wheels"/);
});

test("syncLessons reports a lesson without a build.json, and one that names a shape it does not have", (t) => {
  const root = tempRoot(t);
  const lesson = writeLesson(root);
  lesson.steps[0].model = "chair";
  write(root, `lessons/${LESSON_ID}.json`, JSON.stringify(lesson));
  assert.throws(() => syncLessons({ root }), /lessons\/2-03-extrude\.json: step "s1".*"chair"/);
  fs.rmSync(path.join(root, "lessons/assets"), { recursive: true });
  assert.throws(() => syncLessons({ root }), /assets\/2-03-extrude\/build\.json: .*missing.*npm run solutions/);
  assert.ok(!fs.existsSync(path.join(root, "web")));
});

test("syncLessons throws one error listing every problem and writes nothing", (t) => {
  const root = tempRoot(t);
  writeLesson(root, { id: "1-01-a", hints: [] });
  writeLesson(root, { id: "1-02-b", title: "" });
  assert.throws(
    () => syncLessons({ root }),
    (error) => /1-01-a.*hints/.test(error.message) && /1-02-b.*title/.test(error.message),
  );
  assert.deepEqual(fs.readdirSync(root).sort(), ["blearn.config.json", "lessons"]);
});

test("syncLessons writes lessons.json sorted by level then order", (t) => {
  const root = tempRoot(t);
  writeLesson(root, { id: "a", level: 10, order: 1 });
  writeLesson(root, { id: "b", level: 2, order: 10 });
  writeLesson(root, { id: "c", level: 2, order: 9 });
  syncLessons({ root });
  const ids = readJson(path.join(root, SITE_JSON)).map((lesson) => lesson.id);
  assert.deepEqual(ids, ["c", "b", "a"]);
});

test("syncLessons copies build.json to web/public and .blend to the extension, byte for byte, and nothing else", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  const blend = Buffer.from([0x42, 0x4c, 0x00, 0xfe]);
  write(root, `lessons/assets/${LESSON_ID}/starter.blend`, blend);
  write(root, `lessons/assets/${LESSON_ID}/old.glb`, "glb");
  syncLessons({ root });
  const web = path.join(root, "web/public/lessons", LESSON_ID);
  const extension = path.join(root, "extension/blearn/lessons/assets", LESSON_ID);
  assert.deepEqual(fs.readdirSync(web), ["build.json"]);
  assert.deepEqual(fs.readdirSync(extension), ["starter.blend"]);
  const source = path.join(root, "lessons/assets", LESSON_ID, "build.json");
  assert.deepEqual(fs.readFileSync(path.join(web, "build.json")), fs.readFileSync(source));
  assert.deepEqual(fs.readFileSync(path.join(extension, "starter.blend")), blend);
});

test("syncLessons copies a picture that a step lets the learner download, and says when it is not there", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const steps = [{ ...first, download: "bricks.png" }, ...rest];
  writeLesson(root, { steps });
  assert.throws(() => syncLessons({ root }), /step ".*": download names bricks\.png, which is not in lessons\/assets\/2-03-extrude\//);
  const picture = Buffer.from([0x89, 0x50, 0x4e, 0x47]);
  write(root, `lessons/assets/${LESSON_ID}/bricks.png`, picture);
  write(root, `lessons/assets/${LESSON_ID}/unused.png`, picture);
  syncLessons({ root });
  const web = path.join(root, "web/public/lessons", LESSON_ID);
  assert.deepEqual(fs.readdirSync(web).sort(), ["bricks.png", "build.json"]);
  assert.deepEqual(fs.readFileSync(path.join(web, "bricks.png")), picture);
  writeLesson(root, { steps: [{ ...first, download: "../bricks.png" }, ...rest] });
  assert.throws(() => syncLessons({ root }), /steps\[0\]\.download must be a \.png, \.cs or \.blend file name/);
});

test("syncLessons copies the pictures of the exercise, and says when one is not there", (t) => {
  const root = tempRoot(t);
  writeLesson(root, { exerciseDownloads: ["front.png", "side.png"] });
  write(root, `lessons/assets/${LESSON_ID}/front.png`, "front");
  assert.throws(() => syncLessons({ root }), /exerciseDownloads names side\.png, which is not in/);
  write(root, `lessons/assets/${LESSON_ID}/side.png`, "side");
  syncLessons({ root });
  assert.deepEqual(fs.readdirSync(path.join(root, "web/public/lessons", LESSON_ID)).sort(), ["build.json", "front.png", "side.png"]);
  for (const exerciseDownloads of [[], "front.png", ["front.png", "front.png"], ["../front.png"]]) {
    writeLesson(root, { exerciseDownloads });
    assert.throws(() => syncLessons({ root }), /exerciseDownloads must be a list of different \.png file names/);
  }
});

test("syncLessons refuses an Outliner that Blender could not show", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const rows = [
    { name: "Scene Collection", kind: "scene", depth: 0 },
    { name: "Crates", kind: "collection", depth: 1, hidden: "tick", point: "tick" },
    { name: "Collection", kind: "collection", depth: 1 },
    { name: "Table", kind: "mesh", depth: 2, selected: true, active: true, point: "name" },
  ];
  const sync = (outliner) => {
    writeLesson(root, { steps: [{ ...first, outliner }, ...rest] });
    syncLessons({ root });
  };
  const change = (index, values) => rows.map((row, i) => (i === index ? { ...row, ...values } : row));
  sync(rows);
  for (const [wrong, message] of [
    [[], /steps\[0\]\.outliner must be a list of lines/],
    [rows.slice(1), /the first line, and no other, must be the scene/],
    [change(3, { name: "Crates" }), /outliner\[3\]\.name is there twice/],
    [change(3, { kind: "cube" }), /outliner\[3\]\.kind must be one of: scene/],
    [change(3, { depth: 3 }), /outliner\[3\]\.depth must be a whole number that fits/],
    [change(3, { selected: undefined }), /outliner\[3\] is active and not selected/],
    [change(3, { point: "tick" }), /outliner\[3\]: only a collection has an arrow or a tick box/],
    [change(2, { folded: true }), /outliner\[2\] is folded, so no line can be under it/],
    [change(1, { hidden: "camera" }), /outliner\[1\]\.hidden must be one of: eye, tick/],
    [change(1, { point: "row" }), /outliner\[1\]\.point must be one of: name/],
    [change(1, { color: "red" }), /outliner\[1\] has a color, which no line has/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
});

test("syncLessons refuses a turn or a pan that the camera can't make", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const sync = (more) => {
    writeLesson(root, { steps: [{ ...first, ...more }, ...rest] });
    syncLessons({ root });
  };
  sync({ turn: -60, pan: [0.3, 0] });
  for (const [more, message] of [
    [{ turn: "left" }, /turn must be a number of degrees/],
    [{ turn: 40, view: "front" }, /on a step without a view/],
    [{ pan: [0.3] }, /pan must be two numbers/],
    [{ pan: [0.9, 0] }, /pan must be two numbers from -0\.5 to 0\.5/],
  ]) {
    assert.throws(() => sync(more), message);
  }
});

test("syncLessons refuses a panel that can't be drawn", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const rows = [
    { header: "Mirror", point: "menu" },
    { label: "Axis", buttons: ["X", "Y", "Z"], on: ["X"], point: "X" },
    { more: true },
    { name: "Clipping", tick: true, point: true },
    { label: "Merge", tick: true, number: "0.001 m" },
    { label: "Mirror Object", object: "" },
    { header: "Data", inside: true, closed: true },
  ];
  const good = { tab: "Modifiers", rows };
  const sync = (panel) => {
    writeLesson(root, { steps: [{ ...first, panel }, ...rest] });
    syncLessons({ root });
  };
  const change = (index, row) => ({ ...good, rows: rows.map((old, i) => (i === index ? row : old)) });
  sync(good);
  sync({ tab: "Bone", point: true, rows: [{ header: "Deform", closed: true, tick: false }] });
  sync({ tab: "Data", kind: "camera", rows: [{ header: "Depth of Field", tick: true, point: true }] });
  sync({ tab: "Render", rows: [{ label: "Render Engine", menu: "Cycles", point: true }, { more: true }] });
  sync({ tab: "World", rows: [{ header: "Surface" }, { more: true }, { label: "Strength", number: "0.000", point: true }] });
  const slots = { slots: [{ name: "Wood", color: "#8A5A2B" }, { name: "" }], chosen: 1, point: "plus" };
  sync({ tab: "Material", point: true, rows: [slots, { material: "" }] });
  sync({ tab: "Material", rows: [{ slots: [] }, { material: "", point: "New" }] });
  sync({ tab: "Modifiers", rows: [{ header: "Displace", point: "dots" }, { texture: "Texture", users: 2, point: "users" }] });
  sync({ tab: "Texture", rows: [{ texture: "", point: "New" }] });
  sync({ tab: "Material", rows: [{ ...slots, point: "Wood" }, { material: "Wood", users: 2, point: "users" }, { label: "Base Color", color: "#8A5A2B", point: "dot" }, { label: "Base Color", node: "Image Texture", point: true }] });
  sync({ tab: "Data", kind: "mesh", point: true, rows: [{ header: "Vertex Groups" }, { more: true }] });
  const layers = { layers: [{ name: "Ink" }, { name: "Sketch", hidden: true }], chosen: 0, point: "plus" };
  const drawing = (row) => ({ tab: "Data", kind: "greasepencil", rows: [{ header: "Layers" }, { ...layers, ...row }] });
  sync(drawing({ point: ["down", "Ink", "the eye of Sketch"] }));
  sync({ tab: "Inspector", of: "Idle -> Walk", rows: [{ typed: "" }, { label: "Position", xyz: ["0", "2", "-4"], point: true }, { header: "Settings", point: true }, { header: "Conditions", list: true }, { menu: "Walking", is: "true" }, { item: "Rig|Idle", chosen: true }, { plus: true, point: true }] });
  sync({ tab: "Object", point: true, rows: [{ header: "Animation", point: "arrow" }, { action: "Idle", shield: true, point: ["name", "shield"] }, { item: "F Idle" }, { slot: "Rig" }] });
  sync({ tab: "Object", rows: [{ header: "Animation", point: "arrow" }, { action: "" }] });
  sync({ tab: "Export FBX", rows: [{ menu: "Operator Presets", plus: true, point: "plus" }, { more: true }, { label: "Object Types", buttons: ["Armature", "Mesh"], on: ["Mesh"], stacked: true, point: ["Mesh", "Armature"] }, { name: "Apply Transform", tick: false, warning: true }] });
  for (const [wrong, message] of [
    [{ tab: "Modifiers" }, /panel needs a tab and a list of rows/],
    [{ ...good, tab: "Wrench" }, /panel\.tab must be one of: Modifiers, Bone Constraints, Bone, Data/],
    [{ ...good, before: false }, /panel\.before must be true or left out/],
    [{ ...good, title: "Mirror" }, /panel has a title, which no panel has/],
    [change(0, { label: "Axis" }), /rows\[0\] must have one of: header, button/],
    [change(4, { label: "Merge", menu: "On", tick: true }), /rows\[4\] has menu and also tick/],
    [change(4, { label: "Count", number: 3 }), /rows\[4\]\.number must be non-empty text/],
    [change(3, { name: "Clipping", tick: "yes" }), /rows\[3\]\.tick must be true or false/],
    [change(1, { label: "Axis", buttons: ["X", "Y"], on: ["Z"] }), /rows\[1\] needs a list of buttons, and a list of those that are on/],
    [change(1, { label: "Axis", buttons: ["X", "Y"], on: [], point: "Z" }), /rows\[1\]\.point must be one of: true, X, Y/],
    [change(0, { header: "Mirror", point: true }), /rows\[0\]\.point must be one of: menu, cage, dots, arrow/],
    [change(6, { header: "Data", inside: true, point: "menu" }), /rows\[6\]\.point must be one of: arrow/],
    [{ tab: "Data", rows: [{ header: "Lens", tick: true, point: true }] }, /panel\.kind must be one of: camera, light, armature, mesh/],
    [{ tab: "World", kind: "light", rows: [{ label: "Strength", number: "0.000", point: true }] }, /and only the Data tab has it/],
    [{ ...good, kind: "camera" }, /panel\.kind must be one of: camera, light, armature, mesh, curve, lattice, empty, image, greasepencil, and only the Data tab has it/],
    [{ tab: "Data", kind: "camera", rows: [{ header: "Lens", point: "menu" }] }, /rows\[0\]\.point must be one of: arrow/],
    [change(3, { more: true }), /rows\[2\] is there twice in a row/],
    [{ tab: "Modifiers", rows: [{ header: "Mirror" }] }, /panel points at nothing/],
    [change(1, { menu: "Walking", is: "true", point: true }), /rows\[1\]\.is is only in the Inspector/],
    [{ tab: "Inspector", rows: [{ label: "Position", xyz: ["0", "2"], point: true }] }, /rows\[0\]\.xyz must be three numbers/],
    [{ ...good, of: "Cube" }, /panel\.of must be text, and only the Inspector has it/],
    [{ tab: "Inspector", rows: [{ item: "Rig|Idle", chosen: false, point: true }] }, /rows\[0\]\.chosen must be true or left out/],
    [{ tab: "Inspector", rows: [{ header: "Clips", list: true, point: true }] }, /rows\[0\]\.point has nothing to point at/],
    [{ tab: "Material", rows: [{ ...slots, chosen: 2 }] }, /rows\[0\]\.chosen must be the place of one of the slots/],
    [{ tab: "Material", rows: [{ slots: [], chosen: 0, point: "plus" }] }, /rows\[0\]\.chosen must be the place of one of the slots/],
    [{ tab: "Material", rows: [{ ...slots, slots: [{ name: "Wood", color: "brown" }] }] }, /rows\[0\]\.slots must be a list/],
    [{ tab: "Material", rows: [{ ...slots, point: "Iron" }] }, /rows\[0\]\.point must be one of: plus, minus, Wood/],
    [{ tab: "Material", rows: [{ material: "Wood", point: "New" }] }, /rows\[0\]\.point must be one of: name/],
    [{ tab: "Material", rows: [{ material: "Wood", users: 1, point: "name" }] }, /rows\[0\]\.users must be a whole number above 1/],
    [{ tab: "Texture", rows: [{ texture: "", point: "name" }] }, /rows\[0\]\.point must be one of: New/],
    [{ tab: "Object", rows: [{ texture: "Texture", point: "name" }] }, /rows\[0\]/],
    [{ tab: "Material", rows: [{ label: "Base Color", color: "red", point: true }] }, /rows\[0\]\.color must be a color/],
    [{ tab: "Material", rows: [{ label: "Base Color", node: "", point: true }] }, /rows\[0\]\.node must be non-empty text/],
    [drawing({ chosen: 2 }), /rows\[1\]\.chosen must be the place of one of the layers/],
    [drawing({ layers: [{ name: "Ink", hidden: false }] }), /rows\[1\]\.layers must be a list/],
    [drawing({ point: "the eye of Color" }), /rows\[1\]\.point must be one of: plus, minus, up, down, Ink, the eye of Ink/],
    [change(1, layers), /rows\[1\]\.layers is only in the Data/],
    [change(1, slots), /rows\[1\]\.slots is only in the Material/],
    [{ tab: "Object", rows: [{ action: "Idle", point: "name" }] }, /rows\[0\]\.shield must be true or false/],
    [{ tab: "Object", rows: [{ action: "", shield: true, point: "list" }] }, /rows\[0\]\.shield must be .* left out when there is no action/],
    [{ tab: "Object", rows: [{ action: "", point: "X" }] }, /rows\[0\]\.point must be one of: list/],
    [{ tab: "Object", rows: [{ action: "Idle", shield: true, point: ["name", "eye"] }] }, /rows\[0\]\.point must be one of: list, name, shield, X/],
    [{ tab: "Object", rows: [{ action: "Idle", shield: true, point: [] }] }, /rows\[0\]\.point must be one of/],
    [{ tab: "Object", rows: [{ slot: "Rig", point: true }] }, /rows\[0\]\.point has nothing to point at/],
    [change(1, { action: "Idle", shield: true }), /rows\[1\]\.action is only in the Object/],
    [change(1, { menu: "Operator Presets", plus: true }), /rows\[1\]\.plus is only in the Inspector or the Export FBX/],
    [{ tab: "Export FBX", rows: [{ item: "F Idle", point: true }] }, /rows\[0\]\.item is only in the Inspector or the Object/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
});

test("syncLessons refuses a field that the site doesn't know", (t) => {
  const root = tempRoot(t);
  const { steps, hotspots } = realLesson();
  const [first, ...rest] = steps;
  writeLesson(root, { steps: [{ ...first, closeUp: ["top"] }, ...rest] });
  assert.throws(() => syncLessons({ root }), /steps\[0\]\.closeUp is not a field that the site knows here/);
  const index = hotspots.findIndex((hotspot) => hotspot.make);
  const { make } = hotspots[index];
  writeLesson(root, { hotspots: hotspots.with(index, { ...hotspots[index], make: [{ ...make[0], turn: 30 }, ...make.slice(1)] }) });
  assert.throws(() => syncLessons({ root }), /make\[0\]\.turn is not a field that the site knows here/);
});

test("syncLessons refuses a picture of nodes that can't be drawn", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const ramp = { name: "Color Ramp", at: [0, 0], rows: [{ name: "Color", side: "out", type: "color" }, { name: "Colors", stops: [[0, "#000000"], [1, "#FFFFFF"]], chosen: 1 }] };
  const shader = { name: "Principled BSDF", at: [190, 0], rows: [{ name: "Base Color", side: "in", type: "color" }] };
  const wire = ["Color Ramp", "Color", "Principled BSDF", "Base Color"];
  const good = { nodes: [ramp, shader], wires: [wire], point: [["Color Ramp", "Stop 1"], ["Color Ramp", "Pos"], ["Principled BSDF"], ["Principled BSDF", "Base Color"]] };
  const sync = (nodes) => {
    writeLesson(root, { steps: [{ ...first, nodes }, ...rest] });
    syncLessons({ root });
  };
  const withRow = (row) => ({ ...good, nodes: [{ ...ramp, rows: [ramp.rows[0], { ...ramp.rows[1], ...row }] }, shader] });
  sync(good);
  for (const [wrong, message] of [
    [{ nodes: [ramp] }, /nodes needs a list of nodes and a list of wires/],
    [{ ...good, nodes: [ramp, shader, ramp] }, /nodes\.nodes\[2\]\.name is there twice/],
    [{ ...good, nodes: [{ ...ramp, at: [0] }, shader] }, /nodes\.nodes\[0\]\.at must be two numbers/],
    [{ ...good, nodes: [ramp, { ...shader, rows: [{ name: "Base Color", side: "in" }] }] }, /needs a side and a type, or neither/],
    [withRow({ stops: [[2, "#000000"]] }), /stops must be a list of places from 0 to 1/],
    [withRow({ chosen: 2 }), /chosen must be the number of a stop/],
    [{ ...good, wires: [["Color Ramp", "Alpha", "Principled BSDF", "Base Color"]] }, /nodes\.wires\[0\] must go from an output to an input/],
    [{ ...good, wires: [wire, wire] }, /two wires end at one input/],
    [{ ...good, point: [["Color Ramp", "Stop 2"]] }, /nodes\.point\[0\] is not in the picture/],
    [{ ...good, point: [["Principled BSDF", "Pos"]] }, /nodes\.point\[0\] is not in the picture/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
});

test("syncLessons knows the nodes of the Geometry Node Editor", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const input = { name: "Group Input", at: [0, 0], rows: [{ name: "Geometry", side: "out", type: "geometry", shape: "bar" }] };
  const copies = { name: "Instance on Points", at: [190, 80], tint: "geometry", rows: [{ name: "Instances", side: "out", type: "geometry", shape: "bar" }, { name: "Rotation", side: "in", type: "rotation", shape: "diamond" }] };
  const join = { name: "Join Geometry", at: [380, 0], rows: [{ name: "Geometry", side: "both", type: "geometry", shape: "bar", many: true }] };
  const wires = [["Group Input", "Geometry", "Join Geometry", "Geometry"], ["Instance on Points", "Instances", "Join Geometry", "Geometry"]];
  const good = { path: ["Ground", "GeometryNodes", "Scatter stones"], nodes: [input, copies, join], wires };
  const sync = (nodes) => {
    writeLesson(root, { steps: [{ ...first, nodes }, ...rest] });
    syncLessons({ root });
  };
  sync(good);
  const withRow = (row) => ({ ...good, nodes: [input, copies, { ...join, rows: [{ ...join.rows[0], ...row }] }] });
  for (const [wrong, message] of [
    [{ ...good, path: ["Ground"] }, /nodes\.path must be the names of an object, a modifier and a node group/],
    [{ ...good, nodes: [input, { ...copies, tint: "green" }, join] }, /tint must be one of/],
    [withRow({ shape: "star" }), /shape must be one of: bar, diamond/],
    [withRow({ numbers: [1, 2, 3] }), /numbers must be a list of texts/],
    [withRow({ side: "left" }), /side must be one of: in, out, both/],
    [withRow({ many: undefined }), /two wires end at one input/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
});

test("syncLessons refuses a picture of the Animator window that can't be true", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const step = { id: first.id, text: first.text, model: first.model, mode: "unity" };
  const [there, back, hit] = [{ from: "Idle", to: "Walk", when: "Walking", is: true, point: true }, { from: "Walk", to: "Idle", exit: true }, { from: "Any State", to: "Walk", when: "Hit" }];
  const good = { states: [{ name: "Idle", point: true }, { name: "Walk" }], parameters: [{ name: "Walking", kind: "Bool" }, { name: "Hit", kind: "Trigger", point: true }], arrows: [there, back, hit], point: ["Parameters", "plus", "Any State"] };
  const sync = (animator, more) => {
    writeLesson(root, { steps: [{ ...step, animator, ...more }, ...rest] });
    syncLessons({ root });
  };
  sync(good);
  sync({ states: [] });
  for (const [wrong, message] of [
    [{}, /animator needs a list of states/],
    [{ ...good, layers: [] }, /animator has a layers, which is not in the picture/],
    [{ ...good, states: [...good.states, { name: "Idle" }] }, /animator\.states\[2\]\.name is there twice/],
    [{ ...good, states: [{ name: "Idle", point: false }, { name: "Walk" }] }, /animator\.states\[0\]\.point must be true/],
    [{ ...good, parameters: [good.parameters[0], { name: "Hit", kind: "Button" }] }, /animator\.parameters\[1\]\.kind must be one of: Bool, Trigger/],
    [{ ...good, arrows: [{ ...there, to: "Run" }] }, /animator\.arrows\[0\] must go from a state or Any State to another state/],
    [{ ...good, arrows: [{ ...hit, to: "Any State" }] }, /animator\.arrows\[0\] must go from/],
    [{ ...good, arrows: [there, back, back] }, /animator\.arrows\[2\] is there twice/],
    [{ ...good, arrows: [{ from: "Idle", to: "Walk" }] }, /animator\.arrows\[0\] needs a condition or an exit time/],
    [{ ...good, arrows: [{ ...hit, when: "Attack" }] }, /animator\.arrows\[0\]\.when must be one of the parameters/],
    [{ ...good, arrows: [{ ...there, is: undefined }] }, /animator\.arrows\[0\]\.is must be true or false for a Bool/],
    [{ ...good, arrows: [{ ...hit, is: true }] }, /animator\.arrows\[0\]\.is must be .* left out for all others/],
    [{ states: good.states, point: ["plus"] }, /animator\.point must be a list of: Any State/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
  assert.throws(() => sync(good, { mode: "object" }), /animator is for a step in Unity/);
});

test("syncLessons refuses a picture of the Timeline that can't be true", (t) => {
  const root = tempRoot(t);
  const [first, ...rest] = realLesson().steps;
  const good = { frame: 19, start: 1, end: 48, keys: [1, 19, 61], selected: [61], holds: [[19, 61]], point: [19, "end"] };
  const row = { name: "Rig", depth: 0, open: true, keys: [1], point: "arrow" };
  const sync = (timeline, more) => {
    writeLesson(root, { steps: [{ ...first, timeline, ...more }, ...rest] });
    syncLessons({ root });
  };
  sync(good);
  sync({ ...good, rows: [row, { name: "Z Location", depth: 1, axis: "z", lit: true }] });
  sync({ ...good, markers: [{ frame: 12, name: "Attack" }], point: ["marker"] });
  for (const [wrong, message] of [
    [[], /timeline must be an object/],
    [{ ...good, keys: undefined }, /timeline\.keys must be a list/],
    [{ ...good, keys: [19, 1, 61] }, /timeline\.keys must be whole frames in order/],
    [{ ...good, selected: [20] }, /timeline\.selected must be some of its keys/],
    [{ ...good, holds: [[1, 61]] }, /timeline\.holds must each go from a key to the next one/],
    [{ ...good, end: undefined }, /timeline needs a start and an end after it/],
    [{ ...good, frame: undefined }, /timeline\.frame must be a whole frame/],
    [{ ...good, point: [20] }, /timeline\.point is not in the picture/],
    [{ ...good, point: ["marker"] }, /timeline\.point is not in the picture/],
    [{ ...good, markers: [] }, /timeline\.markers must be a list of names with a whole frame/],
    [{ ...good, markers: [{ frame: 1.5, name: "Attack" }] }, /timeline\.markers must be a list of names with a whole frame/],
    [{ ...good, rows: [] }, /timeline\.rows must be a list of lines/],
    [{ ...good, rows: [{ name: "Rig", depth: 0 }] }, /timeline\.rows\[0\] needs an axis, or open/],
    [{ ...good, rows: [{ ...row, open: undefined, axis: "x" }] }, /timeline\.rows\[0\]\.point must be its arrow, if it has one/],
    [{ ...good, rows: [{ ...row, selected: [2] }] }, /timeline\.rows\[0\]\.selected must be/],
    [{ ...good, frame: 300 }, /timeline\.frame is outside the frames that the lesson shows/],
    [{ ...good, rows: [row, { name: "X", depth: 1, axis: "x" }, { name: "X", depth: 1, axis: "x" }] }, /timeline\.rows\[2\]: there is a curve named X already/],
  ]) {
    assert.throws(() => sync(wrong), message);
  }
  assert.throws(() => sync(good, { clip: "hop" }), /with a clip it must be left out/);
  assert.throws(() => sync(good, { clip: "hop", graph: true }), /the Graph Editor has no fields for the frames[^]*rows is missing/);
});

test("syncLessons copies the renders that a lesson shows, and says when one is not there", (t) => {
  const root = tempRoot(t);
  const { goal, steps } = realLesson();
  const [first, ...rest] = steps;
  const render = (file) => ({ file, label: "A table in the light of a lamp" });
  const all = { goal: { ...goal, render: render("goal.webp") }, steps: [{ ...first, render: render("key.webp") }, ...rest], exerciseRender: render("bench.webp") };
  writeLesson(root, all);
  assert.throws(
    () => syncLessons({ root }),
    ({ message }) => /goal: render names goal\.webp/.test(message) && /step ".*": render names key\.webp/.test(message) && /exerciseRender names bench\.webp/.test(message),
  );
  for (const name of ["goal", "key", "bench", "unused"]) write(root, `lessons/assets/${LESSON_ID}/${name}.webp`, name);
  syncLessons({ root });
  assert.deepEqual(fs.readdirSync(path.join(root, "web/public/lessons", LESSON_ID)).sort(), ["bench.webp", "build.json", "goal.webp", "key.webp"]);
  writeLesson(root, { ...all, exerciseRender: { file: "bench.png" } });
  assert.throws(
    () => syncLessons({ root }),
    ({ message }) => /exerciseRender\.file must be a \.webp file name/.test(message) && /exerciseRender\.label must be non-empty text/.test(message),
  );
});

test("syncLessons names the lesson whose build.json is invalid and writes nothing", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  for (const [content, expected] of [
    [JSON.stringify({ ...smallBuild(), v: 2 }), /assets\/2-03-extrude\/build\.json: v must be 1/],
    ["{", /assets\/2-03-extrude\/build\.json: .*JSON/],
  ]) {
    write(root, `lessons/assets/${LESSON_ID}/build.json`, content);
    assert.throws(() => syncLessons({ root }), expected);
    assert.ok(!fs.existsSync(path.join(root, "web")));
  }
});

test("syncLessons writes extension config.json with siteUrl", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  syncLessons({ root });
  assert.deepEqual(readJson(path.join(root, "extension/blearn/config.json")), {
    siteUrl: "https://example.test",
  });
});

test("syncLessons rejects a siteUrl that a browser can't open", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  for (const siteUrl of ["blearn.example", "", "ftp://blearn.example", "https://", 5]) {
    write(root, "blearn.config.json", JSON.stringify({ siteUrl }));
    assert.throws(() => syncLessons({ root }), /siteUrl must be an address/, String(siteUrl));
  }
});

test("syncLessons works when a lesson has no starter file yet", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  assert.deepEqual(syncLessons({ root }).changed.sort(), [
    "extension/blearn/config.json",
    `extension/blearn/lessons/${LESSON_ID}.json`,
    `web/public/lessons/${LESSON_ID}/build.json`,
    SITE_JSON,
  ]);
  assert.deepEqual(syncLessons({ root }).changed, []);
});

test("check mode reports a stale copy and writes nothing", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  syncLessons({ root });
  const relative = `extension/blearn/lessons/${LESSON_ID}.json`;
  write(root, relative, "edited by hand");
  assert.deepEqual(syncLessons({ root, check: true }).changed, [relative]);
  assert.equal(fs.readFileSync(path.join(root, relative), "utf8"), "edited by hand");
});

test("syncLessons removes a copied lesson whose source was deleted", (t) => {
  const root = tempRoot(t);
  writeLesson(root, { id: "keep" });
  writeLesson(root, { id: "gone" });
  write(root, "lessons/assets/gone/starter.blend", "blend");
  syncLessons({ root });
  fs.rmSync(path.join(root, "lessons/gone.json"));
  fs.rmSync(path.join(root, "lessons/assets/gone"), { recursive: true });

  const stale = [
    "extension/blearn/lessons/assets/gone/starter.blend",
    "extension/blearn/lessons/gone.json",
    "web/public/lessons/gone/build.json",
    SITE_JSON,
  ];
  assert.deepEqual(syncLessons({ root, check: true }).changed.sort(), stale);
  assert.ok(fs.existsSync(path.join(root, stale[1])), "check mode must not delete");

  assert.deepEqual(syncLessons({ root }).changed.sort(), stale);
  assert.deepEqual(fs.readdirSync(path.join(root, "extension/blearn/lessons")), ["keep.json"]);
  assert.ok(!fs.existsSync(path.join(root, "web/public/lessons/gone")));
  assert.deepEqual(readJson(path.join(root, SITE_JSON)).map((lesson) => lesson.id), ["keep"]);
});

test("CLI: --check exits 1 for stale copies, then for a stale zip, then 0", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  write(root, "package.json", '{ "type": "module" }');
  const script = path.join(root, "scripts/sync-lessons.mjs");
  fs.mkdirSync(path.dirname(script));
  for (const name of ["sync-lessons.mjs", "extension-zip.mjs"]) {
    fs.copyFileSync(path.join(repoRoot, "scripts", name), path.join(root, "scripts", name));
  }
  const run = (...args) => spawnSync(process.execPath, [script, ...args], { encoding: "utf8" });

  const stale = run("--check");
  assert.equal(stale.status, 1);
  assert.ok(stale.stderr.includes(SITE_JSON), stale.stderr);
  assert.ok(!fs.existsSync(path.join(root, "web")));
  assert.equal(run().status, 0);

  write(root, `${DOWNLOADS}/blearn.zip`, "zip");
  write(root, ZIP_FILES_LIST, JSON.stringify({ zip: "blearn.zip", files: hashExtension(root) }));
  assert.equal(run("--check").status, 0);

  write(root, "extension/blearn/ui.py", "added after the build");
  const oldZip = run("--check");
  assert.equal(oldZip.status, 1);
  assert.match(oldZip.stderr, /npm run build:extension[^]*extension\/blearn\/ui\.py/);
});

test("result-link vector: fragment decodes to payload", () => {
  const { payload, fragment } = readJson(path.join(repoRoot, "contract/result-link.vector.json"));
  assert.match(fragment, /^v1\.[A-Za-z0-9_-]+$/);
  const json = Buffer.from(fragment.slice("v1.".length), "base64url").toString("utf8");
  assert.deepEqual(JSON.parse(json), payload);
});

/** The real build, where the feet are a bone of a rig, with a side of the slab as the ball at each end. */
const rigBuild = () => {
  const build = realBuild();
  const [root, tip] = Object.keys(build.groups).filter((name) => name !== "feet");
  build.groups = { ...build.groups, feet_root: build.groups[root], feet_tip: build.groups[tip] };
  const count = Object.values(build.shapes)[0].length / 3;
  return { ...build, rig: { object: "rig", body: "table", bones: ["feet", "feet_root", "feet_tip"], roots: { feet: "feet_root" } }, weights: { [Object.keys(build.shapes)[0]]: Array(count).fill(0.5) } };
};

test("validateLessonBuild accepts bones in the modes of a rig, and its two objects in Object Mode", () => {
  const lesson = lessonWithoutModes();
  const weighted = Object.keys(realBuild().shapes)[0];
  Object.assign(lesson.steps[0], { mode: "object", select: ["table", "rig"], active: "rig" });
  Object.assign(lesson.steps[1], { mode: "pose", select: ["feet"] });
  Object.assign(lesson.steps[2], { mode: "weight", select: ["feet"], model: weighted });
  for (const step of lesson.steps.slice(3)) if (step.mode === "edit") step.select = ["feet"];
  lesson.steps.findLast((step) => step.mode === "edit").select = ["rig"]; // all bones
  for (const hotspot of lesson.hotspots) for (const action of hotspot.make ?? []) if (action.select) action.select = ["feet"];
  assert.deepEqual(validateLessonBuild(lesson, rigBuild()), []);
});

test("validateLessonBuild reports what is wrong with a rig", () => {
  const other = Object.keys(realBuild().groups).find((name) => name !== "feet");
  const cases = [
    ["Pose Mode without a rig", (lesson, build) => { delete build.rig; Object.assign(lesson.steps[0], { mode: "pose", select: [] }); }, /mode is Pose Mode, and build\.json has no rig/],
    ["Weight Paint without weights", (lesson, build) => { delete build.weights; Object.assign(lesson.steps[0], { mode: "weight", select: [] }); }, /no weights for the shape/],
    ["the body in Pose Mode", (lesson) => { Object.assign(lesson.steps[0], { mode: "pose", select: [other] }); }, /which is not a bone of the rig/],
    ["a select mode in Pose Mode", (lesson) => { Object.assign(lesson.steps[0], { mode: "pose", select: [], selectMode: "face" }); }, /selectMode has no meaning in Pose Mode/],
    ["a rig with the name of a group", (_lesson, build) => { build.rig.object = "feet"; }, /two names that no group has/],
    ["a rig that does not say where its bones begin", (_lesson, build) => { delete build.rig.roots; }, /rig\.roots must map each bone/],
    ["a bone that begins at no ball", (_lesson, build) => { build.rig.roots.feet = "nowhere"; }, /rig\.roots must map each bone/],
    ["another ball in a shape that is not there", (_lesson, build) => { build.rig.rootsIn = { nowhere: { feet: "feet_tip" } }; }, /rig\.rootsIn must map a shape/],
    ["a rig without bones", (_lesson, build) => { build.rig.bones = []; }, /rig\.bones must be/],
    ["too few weights", (_lesson, build) => { build.weights[Object.keys(build.weights)[0]] = [1]; }, /must be a number from 0 to 1 for each vertex/],
  ];
  for (const [name, spoil, expected] of cases) {
    const [lesson, build] = [lessonWithoutModes(), rigBuild()];
    for (const step of lesson.steps) delete step.select;
    for (const hotspot of lesson.hotspots) for (const action of hotspot.make ?? []) if (action.select) action.select = [];
    spoil(lesson, build);
    assert.match([...validateBuild(build), ...validateLessonBuild(lesson, build)].join(" / "), expected, name);
  }
});

/** The real lesson and build, with a clip in the first step. */
const moving = () => {
  const [lesson, build] = [lessonWithoutModes(), realBuild()];
  const [first, second] = [lesson.steps[0].model, Object.keys(build.shapes).find((name) => name !== lesson.steps[0].model)];
  build.clips = { hop: { frames: [[1, first], [12, second], [24, first]], keys: [1, 12, 24], curves: [{ label: "Z Location", axis: "z", points: [[1, 0], [24, 1]], keys: [{ at: [1, 0], right: [4, 0] }] }] } };
  Object.assign(lesson.steps[0], { clip: "hop", graph: true });
  return [lesson, build, second];
};
const movingProblems = (lesson, build) => [...validateLesson(lesson), ...validateBuild(build), ...validateLessonBuild(lesson, build)];

test("a lesson can show a clip, with its curves", () => {
  const [lesson, build] = moving();
  assert.deepEqual(movingProblems(lesson, build), []);
  build.clips.hop.end = 23;
  build.apart = [Object.keys(build.shapes)[1]];
  assert.deepEqual(movingProblems(lesson, build), []);
});

test("the picture of the Timeline goes with its clip", () => {
  const [lesson, build] = moving();
  const rows = [{ name: "Z Location", depth: 0, axis: "z" }, { name: "X Location", depth: 0, axis: "x", hidden: true }];
  const step = lesson.steps[0];
  step.timeline = { keys: [1, 12, 24], rows };
  assert.deepEqual(movingProblems(lesson, build), []);
  delete rows[1].hidden;
  assert.match(movingProblems(lesson, build).join(), /shows X Location, and its clip has no such curve/);
  delete step.graph;
  step.timeline = { keys: [1], start: 1, end: 24 };
  assert.deepEqual(movingProblems(lesson, build), []);
  build.clips.hop.end = 23;
  assert.match(movingProblems(lesson, build).join(), /timeline goes from 1 to 24, and its clip from 1 to 23/);
});

test("what is wrong with a clip is reported", () => {
  for (const [name, spoil, expected] of [
    ["a name of nothing", (lesson) => { lesson.steps[0].clip = "jump"; }, /names the clip "jump"/],
    ["a name that is no name", (lesson) => { lesson.steps[0].clip = "Hop!"; }, /clip must be the name of a clip/],
    ["a graph without a clip", (lesson) => { delete lesson.steps[0].clip; }, /graph must be true, together with a clip/],
    ["a graph without curves", (_lesson, build) => { delete build.clips.hop.curves; }, /has no curves for a graph/],
    ["another first shape", (lesson, _build, other) => { lesson.steps[0].model = other; }, /starts with the shape/],
    ["a clip of the exercise without its shape", (lesson) => { delete lesson.exerciseModel; lesson.exerciseClip = "hop"; }, /exerciseClip needs an exerciseModel/],
    ["one frame", (_lesson, build) => { build.clips.hop.frames.length = 1; }, /clips\.hop needs frames/],
    ["frames that go back", (_lesson, build) => { build.clips.hop.frames[2][0] = 5; }, /whole frames in order/],
    ["a shape that is not there", (_lesson, build) => { build.clips.hop.frames[1][1] = "toString"; }, /which is not a shape/],
    ["an end after the last frame", (_lesson, build) => { build.clips.hop.end = 24; }, /needs an end before/],
    ["a scene of its own with every shape", (_lesson, build) => { build.apart = Object.keys(build.shapes); }, /apart must be/],
    ["a scene of its own with a shape that is not there", (_lesson, build) => { build.apart = ["nothing"]; }, /apart must be/],
    ["a key outside", (_lesson, build) => { build.clips.hop.keys = [99]; }, /needs keys/],
    ["a curve without points", (_lesson, build) => { build.clips.hop.curves[0].points = []; }, /without points/],
    ["a curve without an axis", (_lesson, build) => { delete build.clips.hop.curves[0].axis; }, /without a label or an axis/],
  ]) {
    const [lesson, build, other] = moving();
    spoil(lesson, build, other);
    assert.match(movingProblems(lesson, build).join(" / "), expected, name);
  }
});

test("validateLesson checks what the UV Editor shows", () => {
  const steps = (change) => {
    const [first, ...rest] = realLesson().steps;
    return validateLesson({ ...realLesson(), steps: [{ ...first, ...change }, ...rest] });
  };
  assert.deepEqual([{}, { map: "cross" }, { map: "cross", image: "grid", stretch: true }].flatMap((uv) => steps({ uv, seconds: 5 })), []);
  for (const [uv, message] of [
    ["cross", /uv must be an object/],
    [{ map: 1 }, /uv\.map must be a name/],
    [{ stretch: true }, /uv\.stretch must be true, together with a map/],
    [{ map: "cross", islands: 2 }, /uv has a islands/],
  ]) {
    assert.match(steps({ uv }).join(), message);
  }
  assert.match(steps({ seconds: 0 }).join(), /seconds must be a number above 0/);
  const lesson = realLesson();
  lesson.hotspots.find((hotspot) => hotspot.make).make[0].uv = [];
  assert.match(validateLesson(lesson).join(), /make\[0\]\.uv must be an object/);
});

test("validateLessonBuild wants the map and the picture of the UV Editor in the build, and a mode that has one", () => {
  const build = { ...realBuild(), uvs: { cross: [] }, images: { grid: {} } };
  const problems = (change) => {
    const [first, ...rest] = realLesson().steps;
    return validateLessonBuild({ ...realLesson(), steps: [{ ...first, ...change }, ...rest] }, build);
  };
  assert.deepEqual(problems({ uv: { map: "cross", image: "grid" } }), []);
  assert.match(problems({ uv: { map: "islands" } }).join(), /uv\.map names "islands", which the uvs of build\.json do not have/);
  assert.match(problems({ uv: { image: "wood" } }).join(), /uv\.image names "wood", which the images of build\.json do not have/);
  assert.match(problems({ mode: "paint", uv: {} }).join(), /uv has no meaning in Texture Paint/);
});

test("shapes that only say where each object is become lists of points", () => {
  const build = { v: 1, faces: [[0, 1, 2]], groups: { one: [0] }, objects: ["one"], shapes: { rest: [0, 0, 0, 3, 0, 0, 0, 3, 0] }, paints: { rest: { one: { color: "#FFFFFF" } } } };
  const half = Math.SQRT1_2;
  const { shapes, paints, moved } = expandMoved({ ...build, moved: { up: { from: "rest", to: { one: [1, 1, 5, half, 0, 0, half] } } } });
  // a quarter turn round Z brings X to Y, and the middle (1, 1, 0) goes to (1, 1, 5)
  assert.deepEqual(shapes.up.map((value) => Math.round(value * 1e6) / 1e6 + 0), [2, 0, 5, 2, 3, 5, -1, 0, 5]);
  assert.deepEqual(paints.up, paints.rest);
  assert.equal(moved, undefined);
  assert.match(expandMoved({ ...build, moved: { up: { from: "gone", to: {} } } }), /moved\.up/);
  assert.match(expandMoved({ ...build, moved: { up: { from: "rest", to: { two: [0, 0, 0, 1, 0, 0, 0] } } } }), /moved\.up\.two/);
});
