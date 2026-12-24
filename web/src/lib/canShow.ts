import type { Build } from "./build";
import type { Frame } from "./frames";
import { canSelect } from "./selection";
import type { Timeline } from "./timeline";

/** Everything the viewer is asked to draw of a build. */
export interface Asked {
  frame: Frame;
  /** the shape the Ghost tool draws */
  ghost: string | null;
  /** the frame to compare with */
  before?: Frame | null;
  /** the animation of the open part */
  timeline?: Timeline | null;
  /** groups of faces shown in orange */
  highlight?: string[];
  /** the groups that are the open part, to point at */
  partFaces?: string[];
}

/**
 * Whether the build has every shape and group the picture names, of a kind that can be drawn there. A lesson and its
 * build can come from different deployments. Drawing what is missing throws inside an effect, and that would take the
 * whole page down, so the viewer asks this first.
 */
export function canShow(build: Build, { frame, ghost, before, timeline, highlight = [], partFaces = [] }: Asked): boolean {
  const frames = [frame, ...(before ? [before] : []), ...(timeline?.actions.flatMap(({ from, to }) => [from, to]) ?? [])];
  const shapes = [...frames.map(({ model }) => model), ...(ghost === null ? [] : [ghost])];
  return (
    shapes.every((name) => Object.hasOwn(build.shapes, name)) &&
    frames.every((each) => canSelect(build, each)) &&
    [...highlight, ...partFaces].every((name) => Object.hasOwn(build.groups, name))
  );
}
