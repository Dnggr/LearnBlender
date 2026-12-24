// Builds the installable extension zip: `npm run build:extension`.
// Writes dist/blearn-<version>.zip and copies it to web/public/downloads/.
import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { findBlender } from "./find-blender.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const source = "extension/blearn";
const downloads = "web/public/downloads";

function run(command, args) {
  const { status, error } = spawnSync(command, args, { cwd: root, stdio: "inherit" });
  if (error) throw new Error(`Could not start ${command}: ${error.message}`);
  if (status !== 0) throw new Error(`Failed (exit code ${status}): ${args.join(" ")}`);
}

function build() {
  run(process.execPath, ["scripts/sync-lessons.mjs"]);

  const manifest = readFileSync(join(root, source, "blender_manifest.toml"), "utf8");
  const version = manifest.match(/^version = "(.+)"$/m)?.[1];
  if (!version) throw new Error(`No version in ${source}/blender_manifest.toml`);
  const zip = `blearn-${version}.zip`;

  const blender = findBlender();
  const extension = ["--factory-startup", "--command", "extension"];
  run(blender, [...extension, "validate", source]);

  mkdirSync(join(root, "dist"), { recursive: true });
  // So that a build which writes nothing cannot pass off an old zip as new.
  rmSync(join(root, "dist", zip), { force: true });
  run(blender, [...extension, "build", "--source-dir", source, "--output-dir", "dist"]);

  mkdirSync(join(root, downloads), { recursive: true });
  copyFileSync(join(root, "dist", zip), join(root, downloads, zip));
  console.log(`Built dist/${zip} and copied it to ${downloads}/${zip}`);
}

try {
  build();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
