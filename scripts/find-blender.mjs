// Finds the Blender to use. Set BLENDER to the path of blender.exe to use a specific install.
import { existsSync } from "node:fs";

const INSTALLS = [
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe",
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe",
];

export function findBlender() {
  const blender = process.env.BLENDER || INSTALLS.find((path) => existsSync(path));
  if (!blender) {
    throw new Error(`Blender not found. Set BLENDER to its path. Looked in:\n${INSTALLS.join("\n")}`);
  }
  console.log(`Using Blender: ${blender}`);
  return blender;
}
