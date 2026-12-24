// Runs a Python script in Blender without a window:
//   node scripts/run-blender.mjs <script.py> [args...]
// Set BLENDER to the path of blender.exe to use a specific install.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";

const INSTALLS = [
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe",
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe",
];

function fail(message) {
  console.error(message);
  process.exit(1);
}

const [script, ...args] = process.argv.slice(2);
if (!script) fail("Usage: node scripts/run-blender.mjs <script.py> [args...]");
if (!existsSync(script)) fail(`Script not found: ${script}`);

const blender = process.env.BLENDER || INSTALLS.find((path) => existsSync(path));
if (!blender) fail(`Blender not found. Set BLENDER to its path. Looked in:\n${INSTALLS.join("\n")}`);
console.log(`Using Blender: ${blender}`);

const { status, error } = spawnSync(
  blender,
  [
    "--background",
    "--factory-startup",
    // Without this, Blender exits 0 when the script raises.
    "--python-exit-code", "1",
    "--python", resolve(script),
    "--", ...args,
  ],
  { stdio: "inherit" },
);
if (error) fail(`Could not start Blender: ${error.message}`);
process.exit(status ?? 1);
