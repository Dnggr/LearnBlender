// Builds the installable extension zip: `npm run build:extension`.
// Writes dist/blearn-<version>.zip and copies it to web/public/downloads/, with a
// list of what is in it so that `npm run sync:check` can tell when it is out of date.
import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { DOWNLOADS, EXTENSION, hashExtension, hashFile, isLocalAddress, ZIP_FILES_LIST, zipFileNames } from "./extension-zip.mjs";
import { findBlender } from "./find-blender.mjs";
import { readSiteUrl } from "./sync-lessons.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function run(command, args) {
  const { status, error } = spawnSync(command, args, { cwd: root, stdio: "inherit" });
  if (error) throw new Error(`Could not start ${command}: ${error.message}`);
  if (status !== 0) throw new Error(`Failed (exit code ${status}): ${args.join(" ")}`);
}

function build() {
  run(process.execPath, ["scripts/sync-lessons.mjs"]);

  const manifest = readFileSync(join(root, EXTENSION, "blender_manifest.toml"), "utf8");
  const version = manifest.match(/^version = "(.+)"$/m)?.[1];
  if (!version) throw new Error(`No version in ${EXTENSION}/blender_manifest.toml`);
  const zip = `blearn-${version}.zip`;

  const blender = findBlender();
  const extension = ["--factory-startup", "--command", "extension"];
  run(blender, [...extension, "validate", EXTENSION]);

  mkdirSync(join(root, "dist"), { recursive: true });
  // So that a build which writes nothing cannot pass off an old zip as new.
  rmSync(join(root, "dist", zip), { force: true });
  run(blender, [...extension, "build", "--source-dir", EXTENSION, "--output-dir", "dist"]);

  const files = hashExtension(root);
  const packed = zipFileNames(readFileSync(join(root, "dist", zip)));
  if (packed.join() !== Object.keys(files).join()) {
    throw new Error(`The zip holds other files than scripts/extension-zip.mjs expects:\n${packed.join("\n")}`);
  }

  mkdirSync(join(root, DOWNLOADS), { recursive: true });
  copyFileSync(join(root, "dist", zip), join(root, DOWNLOADS, zip));
  writeFileSync(join(root, ZIP_FILES_LIST), `${JSON.stringify({ zip, sha256: hashFile(join(root, DOWNLOADS, zip)), files }, null, 2)}\n`);
  console.log(`Built dist/${zip} and copied it to ${DOWNLOADS}/${zip}`);

  const siteUrl = readSiteUrl(root);
  if (isLocalAddress(siteUrl)) {
    console.warn(
      `\nWARNING: "Send to site" in this zip opens ${siteUrl}, which only works on this PC.\n` +
        "Before anyone else downloads it, put the deployed address in blearn.config.json and build again.",
    );
  }
}

try {
  build();
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
