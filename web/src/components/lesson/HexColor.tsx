"use client";

import { useEffect, useState } from "react";

/** A color code in a text, with the color beside it. A click copies the code, to paste it at Hex in Blender. */
export default function HexColor({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(timer);
  }, [copied]);
  // Without the right to use the clipboard, the code can still be read and typed.
  const copy = () => navigator.clipboard?.writeText(code).then(() => setCopied(true), () => {});
  return (
    <span className="whitespace-nowrap">
      <button type="button" onClick={copy} title="Copy this color code" aria-label={`Copy the color code ${code}`} className="group cursor-pointer rounded-sm font-semibold">
        <span aria-hidden className="mr-1.5 inline-block size-3.5 rounded-sm border border-field align-[-0.1em]" style={{ background: `#${code}` }} />
        {/* The word takes the place of the code for a moment, so no line of the text moves. */}
        <span className="inline-grid justify-items-center underline decoration-dotted underline-offset-4 group-hover:decoration-solid">
          <span className={`[grid-area:1/1] ${copied ? "invisible" : ""}`}>{code}</span>
          {copied && <span aria-hidden className="[grid-area:1/1]">Copied</span>}
        </span>
      </button>
      <span role="status" className="sr-only">{copied ? "Copied" : ""}</span>
    </span>
  );
}
