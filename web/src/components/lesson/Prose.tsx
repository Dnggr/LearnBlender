import { unbroken } from "@/lib/unbroken";
import HexColor from "./HexColor";

/** A line in which each color code can be copied. With the group in the pattern, every second part is a code. */
const withColors = (line: string) => line.split(/\b([0-9A-F]{6})\b/).map((part, i) => (i % 2 ? <HexColor key={i} code={part} /> : part));

/** A text of a lesson: each line is a paragraph, and lines that begin with "- " are a list together. */
export default function Prose({ text }: { text: string }) {
  const parts: (string | string[])[] = [];
  for (const line of unbroken(text).split("\n")) {
    const last = parts.at(-1);
    if (!line.startsWith("- ")) parts.push(line);
    else if (Array.isArray(last)) last.push(line.slice(2));
    else parts.push([line.slice(2)]);
  }
  return (
    <div className="grid gap-3 text-lg leading-normal">
      {parts.map((part, i) =>
        Array.isArray(part) ? (
          <ul key={i} className="grid list-disc gap-1.5 pl-5 marker:text-muted">
            {part.map((line, k) => (
              <li key={k}>{withColors(line)}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{withColors(part)}</p>
        ),
      )}
    </div>
  );
}
