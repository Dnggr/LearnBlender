// What went into the downloadable zip, so a stale one is noticed without starting Blender.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export const EXTENSION = "extension/blearn";
export const DOWNLOADS = "web/public/downloads";
/** Written by `npm run build:extension`, compared by `npm run sync:check`. */
export const ZIP_FILES_LIST = `${DOWNLOADS}/blearn-files.json`;

// The same files paths_exclude_pattern in blender_manifest.toml leaves out.
// The build compares this with the real zip, so the two can't drift apart.
const isLeftOut = (name) => name === "__pycache__" || name.startsWith(".") || /\.blend[1-9]$/.test(name);

export const hashFile = (file) => createHash("sha256").update(fs.readFileSync(file)).digest("hex");

/** Maps every file that belongs in the zip to its SHA-256. Paths are relative to extension/blearn. */
export function hashExtension(root) {
  const base = path.join(root, EXTENSION);
  const hashes = {};
  const visit = (folder) => {
    for (const entry of fs.readdirSync(path.join(base, folder), { withFileTypes: true })) {
      if (isLeftOut(entry.name)) continue;
      const relative = path.posix.join(folder, entry.name);
      if (entry.isDirectory()) visit(relative);
      else hashes[relative] = hashFile(path.join(base, relative));
    }
  };
  visit("");
  return Object.fromEntries(Object.entries(hashes).sort(([a], [b]) => (a < b ? -1 : 1)));
}

/** Names every file that differs between extension/blearn and the zip built from it. Empty means up to date. */
export function staleZipFiles(root) {
  const list = path.join(root, ZIP_FILES_LIST);
  if (!fs.existsSync(list)) return [ZIP_FILES_LIST];
  const { zip, sha256, files } = JSON.parse(fs.readFileSync(list, "utf8"));
  const file = path.join(root, DOWNLOADS, zip);
  // The zip itself too: a new list that was committed without its zip must not pass.
  const stale = fs.existsSync(file) && hashFile(file) === sha256 ? [] : [`${DOWNLOADS}/${zip}`];
  const now = hashExtension(root);
  for (const name of new Set([...Object.keys(files), ...Object.keys(now)])) {
    if (files[name] !== now[name]) stale.push(`${EXTENSION}/${name}`);
  }
  return stale;
}

/** The names of the files in a zip, read from its central directory. */
export function zipFileNames(zip) {
  const names = [];
  const end = zip.lastIndexOf("PK\x05\x06", undefined, "latin1");
  if (end < 0) throw new Error("Not a zip file");
  let at = zip.readUInt32LE(end + 16);
  for (let left = zip.readUInt16LE(end + 10); left > 0; left--) {
    const nameLength = zip.readUInt16LE(at + 28);
    const name = zip.toString("utf8", at + 46, at + 46 + nameLength);
    if (!name.endsWith("/")) names.push(name);
    at += 46 + nameLength + zip.readUInt16LE(at + 30) + zip.readUInt16LE(at + 32);
  }
  return names.sort();
}

/** True for an address that only works on the PC it was typed on. */
export function isLocalAddress(siteUrl) {
  const { hostname } = new URL(siteUrl);
  return hostname === "localhost" || hostname.endsWith(".localhost") || hostname.startsWith("127.") || hostname === "[::1]";
}
