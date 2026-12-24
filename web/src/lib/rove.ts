/**
 * Where a key moves the focus in a group of controls that is one Tab stop: to an index, or null for a key that does
 * nothing here. Left and Right go round the ends of a row. Up and Down stop at the ends of a list.
 */
export function rove(key: string, index: number, count: number, shape: "row" | "list"): number | null {
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  if (shape === "row") {
    if (key === "ArrowRight") return (index + 1) % count;
    if (key === "ArrowLeft") return (index - 1 + count) % count;
  } else {
    if (key === "ArrowDown") return Math.min(count - 1, index + 1);
    if (key === "ArrowUp") return Math.max(0, index - 1);
  }
  return null;
}
