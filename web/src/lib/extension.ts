/** The version of the extension that the site offers. `version` in extension/blearn/blender_manifest.toml is the same. */
export const EXTENSION_VERSION = "0.2.0";

/** Whether a version such as "0.1.0" is older than another. Text that is not a version is not older. */
export function isOlder(version: string, than: string = EXTENSION_VERSION): boolean {
  if (!/^\d+\.\d+\.\d+$/.test(version)) return false;
  const [a, b] = [version, than].map((text) => text.split(".").map(Number));
  const differs = a.findIndex((part, i) => part !== b[i]);
  return differs !== -1 && a[differs] < b[differs];
}
