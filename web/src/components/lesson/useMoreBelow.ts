import { useEffect, useRef, useState } from "react";

/** Whether an area that scrolls has more under its lower edge. `end` goes on an element after the last line in it. */
export function useMoreBelow() {
  const end = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => setMore(!entry.isIntersecting), { root: end.current!.closest("[role=region]") });
    observer.observe(end.current!);
    return () => observer.disconnect();
  }, []);
  return { end, more };
}
