import type { Build } from "./build";
import type { Frame } from "./frames";
import { canSelect } from "./selection";
import type { Timeline } from "./timeline";

/** Everything the viewer is asked to draw of a build. */
export interface Asked {
  frame: Frame;
  /** the shape of what comes next */
  ghost: string | null;
  /** the animation of the open part */
  timeline?: Timeline | null;
  /** groups of faces shown in orange */
  highlight?: string[];
}

/**
 * Whether the build has every shape, group, UV map and image the picture names, of a kind that can be drawn there. A lesson and its
 * build can come from different deployments. Drawing what is missing throws inside an effect, and that would take the
 * whole page down, so the viewer asks this first.
 */
export function canShow(build: Build, { frame, ghost, timeline, highlight = [] }: Asked): boolean {
  const frames = [frame, ...(timeline?.actions.flatMap(({ from, to }) => [from, to]) ?? [])];
  const shapes = [...frames.map(({ model }) => model), ...(ghost === null ? [] : [ghost])];
  return (
    shapes.every((name) => Object.hasOwn(build.shapes, name)) &&
    (frame.clip === undefined || Object.hasOwn(build.clips ?? {}, frame.clip)) &&
    frames.every((each) => canSelect(build, each)) &&
    frames.every(({ uv }) => (!uv?.map || Object.hasOwn(build.uvs ?? {}, uv.map)) && (!uv?.image || Object.hasOwn(build.images ?? {}, uv.image))) &&
    [...highlight, ...frames.flatMap(({ closeup = [], inwards = [] }) => [...closeup, ...inwards])].every((name) => Object.hasOwn(build.groups, name))
  );
}
