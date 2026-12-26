const SPACE = "\u00a0";

/**
 * The same text, in which no line ends inside a lesson number such as "1-02", a key combination such as "Alt + R", a
 * row of keys with its number such as "R, X, -15", or a number and its unit.
 */
export const unbroken = (text: string) =>
  text
    .replace(/\b(\d\d?)-(\d\d)\b/g, "$1\u2011$2")
    .replace(/(?<=\S) \+ (?=\S)/g, `${SPACE}+${SPACE}`)
    .replace(/\b[A-Z], (?:[XYZ], )?-?\d[\d.]*/g, (keys) => keys.replaceAll(" ", SPACE))
    .replace(/(\d) (?=(?:m|cm|mm|W|K|px)\b)/g, `$1${SPACE}`);
