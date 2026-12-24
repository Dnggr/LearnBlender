import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { DOWNLOADS, hashExtension, ZIP_FILES_LIST } from "./extension-zip.mjs";
import { syncLessons, validateLesson } from "./sync-lessons.mjs";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const LESSON_ID = "2-03-extrude";
const SITE_JSON = "web/src/generated/lessons.json";

const readJson = (file) => JSON.parse(fs.readFileSync(file, "utf8"));
const realLesson = () => readJson(path.join(repoRoot, "lessons", `${LESSON_ID}.json`));

function write(root, relative, content) {
  const file = path.join(root, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, content);
}

function writeLesson(root, overrides = {}) {
  const lesson = { ...realLesson(), ...overrides };
  write(root, `lessons/${lesson.id}.json`, JSON.stringify(lesson, null, 2));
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
  lesson.hotspots[1].models = ["slab.glb", "goal.glb"];
  delete lesson.hotspots[0].models;
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson reports hotspot models that the lesson does not show", () => {
  for (const models of ["goal.glb", null, [], ["other.glb"], ["goal.glb", 3]]) {
    const lesson = realLesson();
    lesson.hotspots[1].models = models;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(models));
    assert.match(problems[0], /hotspots\[1\]\.models/);
  }
});

test("validateLesson accepts a hotspot with a do list", () => {
  const lesson = realLesson();
  for (const lines of [["Press Tab."], ["1", "2", "3", "4", "5"], undefined]) {
    lesson.hotspots[1].do = lines;
    assert.deepEqual(validateLesson(lesson), []);
  }
});

test("validateLesson reports a do that is empty, too long, not an array, or holds a non-string, naming the hotspot", () => {
  for (const lines of [[], ["1", "2", "3", "4", "5", "6"], "Press E", null, {}, ["Press Tab.", 3], ["Press Tab.", " "]]) {
    const lesson = realLesson();
    lesson.hotspots[1].do = lines;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(lines));
    assert.match(problems[0], /hotspot "leg".*\bdo\b.*1 to 5/);
  }
});

test("validateLesson reports an unknown view", () => {
  for (const view of ["above", "", null, 1]) {
    const lesson = realLesson();
    lesson.steps[2].view = view;
    const problems = validateLesson(lesson);
    assert.equal(problems.length, 1, JSON.stringify(view));
    assert.match(problems[0], /steps\[2\]\.view.*below/);
  }
});

test("validateLesson accepts a model for the exercise, or none", () => {
  const lesson = { ...realLesson(), exerciseModel: "bench.glb" };
  assert.deepEqual(validateLesson(lesson), []);
  delete lesson.exerciseModel;
  assert.deepEqual(validateLesson(lesson), []);
});

test("validateLesson reports an exerciseModel that is not a .glb file name", () => {
  for (const exerciseModel of [5, "", null, "bench", "bench.blend"]) {
    const problems = validateLesson({ ...realLesson(), exerciseModel });
    assert.equal(problems.length, 1, JSON.stringify(exerciseModel));
    assert.match(problems[0], /^exerciseModel must be a \.glb file name/);
  }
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

test("syncLessons copies .glb to web/public and .blend to the extension, not the other way round", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  const glb = Buffer.from([0x67, 0x6c, 0x54, 0x46, 0xff, 0x00, 0x0d, 0x0a]);
  const blend = Buffer.from([0x42, 0x4c, 0x00, 0xfe]);
  write(root, `lessons/assets/${LESSON_ID}/goal.glb`, glb);
  write(root, `lessons/assets/${LESSON_ID}/starter.blend`, blend);
  syncLessons({ root });
  const web = path.join(root, "web/public/lessons", LESSON_ID);
  const extension = path.join(root, "extension/blearn/lessons/assets", LESSON_ID);
  assert.deepEqual(fs.readdirSync(web), ["goal.glb"]);
  assert.deepEqual(fs.readdirSync(extension), ["starter.blend"]);
  assert.deepEqual(fs.readFileSync(path.join(web, "goal.glb")), glb);
  assert.deepEqual(fs.readFileSync(path.join(extension, "starter.blend")), blend);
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

test("syncLessons works when a lesson has no assets folder yet", (t) => {
  const root = tempRoot(t);
  writeLesson(root);
  assert.deepEqual(syncLessons({ root }).changed.sort(), [
    "extension/blearn/config.json",
    `extension/blearn/lessons/${LESSON_ID}.json`,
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
  write(root, "lessons/assets/gone/goal.glb", "glb");
  write(root, "lessons/assets/gone/starter.blend", "blend");
  syncLessons({ root });
  fs.rmSync(path.join(root, "lessons/gone.json"));
  fs.rmSync(path.join(root, "lessons/assets/gone"), { recursive: true });

  const stale = [
    "extension/blearn/lessons/assets/gone/starter.blend",
    "extension/blearn/lessons/gone.json",
    "web/public/lessons/gone/goal.glb",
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
