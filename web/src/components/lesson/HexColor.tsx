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
      <button type="button" onClick={copy} title="Copy this color code" aria-label={`Copy the color code ${code}`} className="cursor-pointer rounded-sm font-semibold underline decoration-dotted underline-offset-4 hover:decoration-solid">
        <span aria-hidden className="mr-1.5 inline-block size-3.5 rounded-sm border border-field align-[-0.1em]" style={{ background: `#${code}` }} />
        {code}
      </button>
      <span role="status" className="text-base text-muted">{copied ? " Copied" : ""}</span>
    </span>
  );
}
