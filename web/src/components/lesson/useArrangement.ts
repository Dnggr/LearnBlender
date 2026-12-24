import { useLayoutEffect, useState } from "react";

/**
 * How the lesson is laid out. `wide`: picture, timeline and side panel. `sheet`: picture on top, a sheet under it.
 * `beside`: a phone on its side, with the panel beside the picture.
 */
export type Arrangement = "wide" | "sheet" | "beside";

/** The same as Tailwind's `lg:`, and as `beside:` in globals.css. */
const QUERIES = {
  wide: "(width >= 64rem)",
  beside: "(width >= 35rem) and (width < 64rem) and (height < 30rem)",
};

/**
 * Null on the server and until the page is hydrated, because only the browser knows its size. Until then the areas
 * already have the right size and place through CSS, so nothing moves when the answer is there.
 */
export function useArrangement(): Arrangement | null {
  const [arrangement, setArrangement] = useState<Arrangement | null>(null);
  // before the browser paints, so the controls don't show up a frame late
  useLayoutEffect(() => {
    const wide = window.matchMedia(QUERIES.wide);
    const beside = window.matchMedia(QUERIES.beside);
    const read = () => setArrangement(wide.matches ? "wide" : beside.matches ? "beside" : "sheet");
    read();
    wide.addEventListener("change", read);
    beside.addEventListener("change", read);
    return () => {
      wide.removeEventListener("change", read);
      beside.removeEventListener("change", read);
    };
  }, []);
  return arrangement;
}
