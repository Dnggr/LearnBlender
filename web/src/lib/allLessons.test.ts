import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { expect, test } from "vitest";

const SRC = join(__dirname, "..");
const files = readdirSync(SRC, { recursive: true, encoding: "utf8" }).filter((file) => /\.tsx?$/.test(file) && !/\.test\./.test(file)).map((file) => join(SRC, file));

/** The files of the site that a file imports for more than types. */
const importsOf = (file: string) =>
  [...readFileSync(file, "utf8").matchAll(/(?:from |import\()"((?:@\/|\.)[^"]+)"/g)]
    .filter((found) => !/import type [^;]*$/.test(readFileSync(file, "utf8").slice(0, found.index)))
    .map(([, name]) => (name.startsWith("@/") ? join(SRC, name.slice(2)) : join(dirname(file), name)))
    .flatMap((path) => [`${path}.ts`, `${path}.tsx`].filter(existsSync));

const reaches = (file: string, wanted: string, seen = new Set<string>()): boolean => {
  if (file === wanted) return true;
  if (seen.has(file)) return false;
  seen.add(file);
  return importsOf(file).some((next) => reaches(next, wanted, seen));
};

test("only the result page brings the text of all lessons to the browser", () => {
  const inBrowser = files.filter((file) => readFileSync(file, "utf8").startsWith('"use client"'));
  expect(inBrowser.length).toBeGreaterThan(5);
  const heavy = inBrowser.filter((file) => reaches(file, join(SRC, "lib/allLessons.ts")));
  expect(heavy.map((file) => file.slice(SRC.length + 1))).toEqual(["components/ResultApp.tsx"]);
});
