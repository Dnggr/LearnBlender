import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { DOWNLOADS, hashExtension, hashFile, isLocalAddress, staleZipFiles, ZIP_FILES_LIST, zipFileNames } from "./extension-zip.mjs";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ZIP = "blearn-9.9.9.zip";

function write(root, relative, content) {
  const file = path.join(root, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, content);
}

/** A temp root with a small extension and an up-to-date zip list, deleted when the test ends. */
function builtRoot(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "blearn-zip-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  write(root, "extension/blearn/ui.py", "ui");
  write(root, "extension/blearn/lessons/a.json", "{}");
  write(root, `${DOWNLOADS}/${ZIP}`, "zip");
  write(root, ZIP_FILES_LIST, JSON.stringify({ zip: ZIP, sha256: hashFile(path.join(root, DOWNLOADS, ZIP)), files: hashExtension(root) }));
  return root;
}

test("a zip built from the current files is up to date", (t) => {
  assert.deepEqual(staleZipFiles(builtRoot(t)), []);
});

test("changed, new and deleted files are named", (t) => {
  const root = builtRoot(t);
  write(root, "extension/blearn/ui.py", "changed");
  assert.deepEqual(staleZipFiles(root), ["extension/blearn/ui.py"]);
  write(root, "extension/blearn/rules.py", "new");
  fs.rmSync(path.join(root, "extension/blearn/lessons/a.json"));
  assert.deepEqual(staleZipFiles(root).sort(), [
    "extension/blearn/lessons/a.json",
    "extension/blearn/rules.py",
    "extension/blearn/ui.py",
  ]);
});

test("files that Blender leaves out of the zip do not count", (t) => {
  const root = builtRoot(t);
  write(root, "extension/blearn/__pycache__/ui.pyc", "x");
  write(root, "extension/blearn/.hidden", "x");
  write(root, "extension/blearn/lessons/assets/a/starter.blend1", "x");
  assert.deepEqual(staleZipFiles(root), []);
});

test("another zip than the one in the list is reported", (t) => {
  const root = builtRoot(t);
  write(root, `${DOWNLOADS}/${ZIP}`, "an older zip");
  assert.deepEqual(staleZipFiles(root), [`${DOWNLOADS}/${ZIP}`]);
});

test("a missing zip or list is reported", (t) => {
  const root = builtRoot(t);
  fs.rmSync(path.join(root, DOWNLOADS, ZIP));
  assert.deepEqual(staleZipFiles(root), [`${DOWNLOADS}/${ZIP}`]);
  fs.rmSync(path.join(root, ZIP_FILES_LIST));
  assert.deepEqual(staleZipFiles(root), [ZIP_FILES_LIST]);
});

test("the committed zip is the one in its list, and holds exactly the files in its list", () => {
  const { zip, sha256, files } = JSON.parse(fs.readFileSync(path.join(repoRoot, ZIP_FILES_LIST), "utf8"));
  assert.equal(hashFile(path.join(repoRoot, DOWNLOADS, zip)), sha256);
  assert.deepEqual(zipFileNames(fs.readFileSync(path.join(repoRoot, DOWNLOADS, zip))), Object.keys(files).sort());
});

test("isLocalAddress spots addresses that only work on this PC", () => {
  for (const url of ["http://localhost:3000", "http://127.0.0.1:3000/", "http://[::1]:3000"]) {
    assert.equal(isLocalAddress(url), true, url);
  }
  for (const url of ["https://blearn.example", "https://localhost.example"]) {
    assert.equal(isLocalAddress(url), false, url);
  }
});
