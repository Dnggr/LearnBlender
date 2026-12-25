import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { EXTENSION_VERSION as version, isOlder } from "./extension";

const file = (relative: string) => fileURLToPath(new URL(relative, import.meta.url));
const manifest = file("../../../extension/blearn/blender_manifest.toml");

describe("the extension download", () => {
  it("exists for the version the page offers", () => {
    expect(readdirSync(file("../../public/downloads")).filter((name) => name.endsWith(".zip"))).toEqual([`blearn-${version}.zip`]);
  });

  // Only web/ is guaranteed to be there when the site is deployed.
  it.skipIf(!existsSync(manifest))("is the version in blender_manifest.toml", () => {
    expect(/^version = "(.+)"$/m.exec(readFileSync(manifest, "utf8"))?.[1]).toBe(version);
  });
});

describe("isOlder", () => {
  it("compares the parts as numbers", () => {
    expect(isOlder("0.1.0", "0.2.0")).toBe(true);
    expect(isOlder("0.9.5", "0.10.0")).toBe(true);
    expect(isOlder("0.2.0", "0.2.0")).toBe(false);
    expect(isOlder("1.0.0", "0.9.9")).toBe(false);
  });

  it("does not call text that is not a version old", () => {
    expect(isOlder("", "0.2.0")).toBe(false);
    expect(isOlder("0.1", "0.2.0")).toBe(false);
  });
});
