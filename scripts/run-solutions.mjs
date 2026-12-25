// Runs every lesson's solution script in Blender, in order, then copies the lessons:
//   node scripts/run-solutions.mjs
// A solution script is a file in solutions/ whose name starts with a lesson number, such as 2-03-extrude.py.
import { spawnSync } from "node:child_process";
import { readdirSync } from "node:fs";

const scripts = readdirSync("solutions")
  .filter((name) => /^\d+-\d+-.*\.py$/.test(name))
  .sort();

function run(args) {
  const { status } = spawnSync(process.execPath, args, { stdio: "inherit" });
  if (status !== 0) process.exit(status ?? 1);
}

for (const script of scripts) run(["scripts/run-blender.mjs", `solutions/${script}`]);
run(["scripts/sync-lessons.mjs"]);
