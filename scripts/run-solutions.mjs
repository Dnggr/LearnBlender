// Runs the solution scripts in Blender, a few at a time, then syncs:
//   node scripts/run-solutions.mjs                every lesson
//   node scripts/run-solutions.mjs 2-08 2-03      only these, by the start of their id
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

/** The solution scripts among `files` that `wanted` names, or all of them. Throws on a name that fits none. */
export function pickSolutions(files, wanted) {
  const scripts = files.filter((file) => /^\d+-\d+-[a-z0-9-]+\.py$/.test(file)).sort();
  if (wanted.length === 0) return scripts;
  const fits = (file, id) => file === `${id}.py` || file.startsWith(`${id}-`);
  const unknown = wanted.filter((id) => !scripts.some((file) => fits(file, id)));
  if (unknown.length > 0) {
    throw new Error(`No solution script for ${unknown.join(", ")}. There are: ${scripts.map((file) => file.slice(0, -3)).join(", ")}`);
  }
  return scripts.filter((file) => wanted.some((id) => fits(file, id)));
}

/** Runs a Node script and gathers what it prints, so scripts side by side don't mix their lines. */
function run(root, args) {
  return new Promise((done) => {
    const child = spawn(process.execPath, args, { cwd: root });
    let output = "";
    for (const stream of [child.stdout, child.stderr]) stream.on("data", (data) => (output += data));
    child.on("error", (error) => done({ ok: false, output: `${output}${error.message}\n` }));
    child.on("close", (code) => done({ ok: code === 0, output }));
  });
}

async function main() {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const waiting = pickSolutions(fs.readdirSync(path.join(root, "solutions")), process.argv.slice(2));
  const failed = [];
  const worker = async () => {
    while (waiting.length > 0) {
      const file = waiting.shift();
      const { ok, output } = await run(root, ["scripts/run-blender.mjs", `solutions/${file}`]);
      process.stdout.write(output);
      if (!ok) failed.push(file);
    }
  };
  // Each Blender takes about one core and 500 MB.
  await Promise.all(Array.from({ length: Math.min(4, os.availableParallelism()) }, worker));
  if (failed.length > 0) throw new Error(`Failed: ${failed.sort().join(", ")}. Nothing was synced.`);
  const { ok, output } = await run(root, ["scripts/sync-lessons.mjs"]);
  process.stdout.write(output);
  if (!ok) throw new Error("The sync failed");
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
