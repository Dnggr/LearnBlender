import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const file = (relative: string) => fileURLToPath(new URL(relative, import.meta.url));
const manifest = file("../../../extension/blearn/blender_manifest.toml");
const version = /^const VERSION = "(.+)";$/m.exec(readFileSync(file("../app/extension/page.tsx"), "utf8"))?.[1];

describe("the extension download", () => {
  it("exists for the version the page offers", () => {
    expect(version).toBeDefined();
    expect(existsSync(file(`../../public/downloads/blearn-${version}.zip`))).toBe(true);
  });

  // Only web/ is guaranteed to be there when the site is deployed.
  it.skipIf(!existsSync(manifest))("is the version in blender_manifest.toml", () => {
    expect(/^version = "(.+)"$/m.exec(readFileSync(manifest, "utf8"))?.[1]).toBe(version);
  });
});
