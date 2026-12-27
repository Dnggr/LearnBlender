import type { Mode, SelectMode, View } from "./frames";

/** A picture that Blender rendered, for what the viewer can't draw, such as light. */
export interface Render {
  /** a .webp beside the lesson's build.json */
  file: string;
  /** what is on it, for someone who can't see it */
  label: string;
}

/** One line of the Outliner, the list at the top right of the Blender window. */
export interface OutlinerRow {
  name: string;
  kind: "scene" | "collection" | "mesh" | "camera" | "light" | "armature" | "empty";
  /** how far it is indented: 0 for the Scene Collection */
  depth: number;
  selected?: true;
  /** the active one of the selected objects */
  active?: true;
  /** a collection whose lines are folded away */
  folded?: true;
  /** it is not shown: its eye is closed, or the tick of the collection is gone */
  hidden?: "eye" | "tick";
  /** what the learner uses on this line in the step */
  point?: "name" | "arrow" | "eye" | "tick";
}

/** One row of a node that a picture shows. */
export interface NodeRow {
  /** as Blender writes it on the node */
  name: string;
  /** the side its dot is on; left out for a setting, which has none. "both" is one row with a dot at each end, as on Join Geometry */
  side?: "in" | "out" | "both";
  type?: "color" | "value" | "vector" | "shader" | "geometry" | "rotation" | "boolean" | "integer" | "object" | "text";
  /** how its dot is drawn in the Geometry Node Editor, when it is no circle: a bar takes one value, a diamond another one for each point */
  shape?: "bar" | "diamond";
  /** what leaves this output is another value for each point, so its wire is dashed */
  field?: true;
  /** more than one wire may end here */
  many?: true;
  /** Blender shows only the value here, without the name */
  bare?: true;
  /** the fields X, Y and Z under its name */
  numbers?: string[];
  /** what its field says; an input with a wire has no field */
  value?: string;
  /** the Hex code in its color field */
  color?: string;
  /** the row is the strip of a Color Ramp: the place and the Hex code of each stop */
  stops?: [number, string][];
  /** which stop of the strip is chosen */
  chosen?: number;
}

export interface MaterialNode {
  /** the name of its kind, such as "Noise Texture" */
  name: string;
  /** what its title says, when that is something else */
  title?: string;
  /** where its top left corner is drawn; it says nothing about Blender */
  at: [number, number];
  /** it has the white outline of the active node */
  selected?: true;
  /** the kind that gives its title a color, in the Geometry Node Editor */
  tint?: "geometry" | "input" | "converter";
  rows: NodeRow[];
  /** the node has more rows in Blender than the picture shows */
  more?: true;
}

/** The nodes of a material, or with a `path` those of a Geometry Nodes modifier. */
export interface NodePicture {
  /** the line at the top left of the Geometry Node Editor: the object, its modifier and the node group */
  path?: string[];
  nodes: MaterialNode[];
  /** from a node and its output to a node and its input */
  wires: [string, string, string, string][];
  /** what the learner uses in the step: a node, and the name of a row, "Pos", "Stop color" or "Stop 0"; without a row its title */
  point?: [string, string?][];
}

/** An arrow in Unity's Animator window, a transition. It has a condition or an exit time, or both. */
export interface AnimatorArrow {
  /** the name of a state, or "Any State" */
  from: string;
  to: string;
  /** the parameter in its condition */
  when?: string;
  /** what the parameter must be, when that is a Bool */
  is?: boolean;
  /** Has Exit Time is on */
  exit?: true;
  /** the learner makes or clicks it in the step */
  point?: true;
}

/** Unity's Animator window. Entry, Any State and Exit are always in it. */
export interface AnimatorPicture {
  /** the first one is the default state, with an arrow from Entry */
  states: { name: string; point?: true }[];
  /** the list at the left; left out while the tab Layers is open there */
  parameters?: { name: string; kind: "Bool" | "Trigger"; point?: true }[];
  arrows?: AnimatorArrow[];
  /** what else the learner uses in the step: the tab, the plus under it, or the box */
  point?: ("Parameters" | "plus" | "Any State")[];
}

/** One row of a panel in the Properties editor, in the export window, or in Unity's Inspector. It has one control, or a box with a number behind it. */
export interface PanelRow {
  /** the title of a panel; the rows after it are in it */
  header?: string;
  /** with `header`: it is a panel inside the one above */
  inside?: true;
  /** with `header`: it is folded, so its rows don't show */
  closed?: true;
  /** with `header`: it is the title of a list, which can't be folded */
  list?: true;
  /** what stands left of the control; left out when nothing does */
  label?: string;
  /** what stands behind a box or before a number */
  name?: string;
  tick?: boolean;
  /** as its field shows it, with the unit */
  number?: string;
  /** a row of buttons of which one or more are `on` */
  buttons?: string[];
  on?: string[];
  /** the buttons stand under each other */
  stacked?: true;
  /** a warning sign behind the box */
  warning?: true;
  /** the choice that a menu shows */
  menu?: string;
  /** the choice in a second menu beside it, as in a condition in Unity */
  is?: string;
  /** what is typed in a field */
  typed?: string;
  /** the X, the Y and the Z of a line under Transform in Unity */
  xyz?: [string, string, string];
  /** the action of an object; empty when it has none, and then Blender has the button New */
  action?: string;
  /** with `action`: its shield, Fake User, is on */
  shield?: boolean;
  /** the slot of the action, in the row under it */
  slot?: string;
  /** a line of a list, which may be the one that is chosen; under an action it is the open list of all actions */
  item?: string;
  /** the plus and the minus under a list, or behind a menu; `point` is about the plus */
  plus?: true;
  /** the name in a field for an object or a bone; empty when nothing is chosen */
  object?: string;
  bone?: string;
  /** The field for a vertex group. */
  group?: string;
  button?: string;
  /** a sign that Blender has more rows here */
  more?: true;
  /** the list of material slots, with the plus and the minus beside it; an empty slot has an empty name */
  slots?: { name: string; color?: string }[];
  /** the list of layers of a drawing, from the top, with its small buttons beside it */
  layers?: { name: string; hidden?: true }[];
  /** with `slots` and `layers`: which of them is chosen, counted from 0 */
  chosen?: true | number;
  /** the material of the chosen slot; empty when it has none, and then Blender has the button New */
  material?: string;
  /** the texture of a modifier, in the same way */
  texture?: string;
  /** with `material` and `texture`: how many use it, when it is more than one */
  users?: number;
  /** a field with a color, as a Hex code */
  color?: string;
  /** the node that an input of a material is connected to */
  node?: string;
  /** what the learner uses in the step, or a list of that: the control of the row, or the name of one of its `buttons`; in a title "arrow", and in that of a modifier "menu", "cage", its On Cage button, or "dots", what it is dragged by; in an action "list", "name", "shield" or "X"; behind a menu "plus"; in `slots` "plus", "minus" or a name; in `layers` also "up", "down" and "the eye of Sketch"; in a `material` or a `texture` "name", "users" or "New"; before a color or a node "dot" */
  point?: true | string | string[];
}

/** One tab of the Properties editor, the settings at the right side of an export window, or Unity's Inspector. */
export interface PanelPicture {
  /** as Blender calls it when the mouse is over it, the name of the button that exports, or "Inspector" */
  tab: "Modifiers" | "Bone Constraints" | "Bone" | "Data" | "Output" | "Inspector" | "Render" | "World" | "Object" | "Export FBX" | "Material" | "Physics" | "Scene" | "Texture";
  /** what the Inspector is about, as its top line says it */
  of?: string;
  /** for the Data tab: what the active object is, which gives the tab its picture */
  kind?: "camera" | "light" | "armature" | "mesh" | "curve" | "lattice" | "empty" | "image" | "greasepencil";
  /** the learner clicks the tab itself in the step */
  point?: true;
  /** the step takes away what the learner clicks, so the panel is shown as it was before */
  before?: true;
  rows: PanelRow[];
}

/** The UV Editor, at the left of the 3D view in the UV Editing workspace. Empty when it has neither. */
export interface UvPicture {
  /** one of the `uvs` of build.json; left out while the model has no UV map */
  map?: string;
  /** one of the `images` of build.json, when a picture is open behind the map */
  image?: string;
  /** UV Stretch is on, and no face is stretched: all are blue */
  stretch?: true;
}

/** The diamonds in a line of the Timeline, by frame. */
export interface Diamonds {
  keys?: number[];
  selected?: number[];
  /** from a keyframe to the next one, where nothing moves: Blender draws a bar there */
  holds?: [number, number][];
}

/** A line in the list at the left of the Timeline or of the Graph Editor. The names in the list are those of Blender. */
export interface ChannelRow extends Diamonds {
  name: string;
  /** how far it is indented */
  depth: number;
  /** the state of its arrow. A single value, such as "Z Location", has none */
  open?: boolean;
  /** the axis of a single value, which gives the color */
  axis?: "x" | "y" | "z";
  /** its name is selected */
  lit?: true;
  /** its curve is hidden */
  hidden?: true;
  /** what of the line the learner clicks in the step */
  point?: "arrow" | "name";
}

/**
 * The editor under the 3D viewport. That is the Timeline, or with `graph` on the step the Graph Editor, which has no
 * fields for the frames. Without `rows` the Timeline has one line, which stands for everything that is selected.
 */
export interface TimelinePicture extends Diamonds {
  keys: number[];
  /** where the playhead is. With a clip it is left out, because then it moves */
  frame?: number;
  start?: number;
  end?: number;
  rows?: ChannelRow[];
  /** the markers of the scene, with their names. Only the Timeline shows them here */
  markers?: { frame: number; name: string }[];
  /** what the learner uses in the step. A number is the diamond at that frame, and "marker" the menu with that name */
  point?: ("start" | "end" | "frame" | "playhead" | "view" | "marker" | number)[];
}

export interface Step {
  id: string;
  /** each line is a paragraph, and lines that begin with "- " are a list */
  text: string;
  key?: string;
  menu?: string;
  /** a shape in the lesson's build.json */
  model: string;
  /** the mode Blender is in at the end of the step, or "unity" for a step in Unity */
  mode: Mode;
  /** what a click selects, only in Edit Mode; needed to select groups of edges or vertices */
  selectMode?: SelectMode;
  /** groups that are selected, in Edit Mode. In Object Mode of a build that names its objects: the selected objects */
  select?: string[];
  /** the object in `select` that is the active one. In Edit Mode: the object that is edited, and the others are plain */
  active?: string;
  /** where the camera starts; left out means from above */
  view?: Exclude<View, "above">;
  /** how far the learner has turned the view from there, in degrees; only without a `view` */
  turn?: number;
  /** how far the learner has slid the picture to the right and up; 1 is the height of the picture */
  pan?: [number, number];
  /** groups of faces the camera comes close to, as they are in `model`; left out means the whole lesson fits */
  closeup?: string[];
  /** groups of faces that look inwards, while Face Orientation shows them in red */
  inwards?: string[];
  /** a picture for Blender or a script for Unity that the step needs: the name of a file beside the lesson's build.json */
  download?: string;
  /** shown in place of the model, until the learner chooses that */
  render?: Render;
  /** an animation in the lesson's build.json that plays over and over; it starts with the shape `model` */
  clip?: string;
  /** shows the curves of the clip too, as the Graph Editor does */
  graph?: true;
  /** the lines of the Outliner when the step is done, for a step that is about them */
  outliner?: OutlinerRow[];
  /** the panel of the Properties editor or of Unity's Inspector when the step is done, for a step that sets something in it */
  panel?: PanelPicture;
  /** the Shader Editor when the step is done, for a step in the Shading workspace */
  nodes?: NodePicture;
  /** Unity's Animator window when the step is done; a clip then plays without its bar */
  animator?: AnimatorPicture;
  /** the UV Editor when the step is done, for a step in the UV Editing workspace */
  uv?: UvPicture;
  /** how long its change plays, when that needs more time than others */
  seconds?: number;
  /** the Timeline or the Graph Editor when the step is done; the page shows it under the model */
  timeline?: TimelinePicture;
}

/** One thing the learner does to make a part. What it leaves out stays as the action before left it. */
export interface MakeAction {
  text: string;
  /** the labels of the keys to press, shown while the action plays */
  keys?: string[];
  /** the shape at the end of the action */
  model?: string;
  mode?: Mode;
  selectMode?: SelectMode;
  /** the groups that are selected at the end of the action; an empty list clears the selection */
  select?: string[];
  /** with `select` in Object Mode: the object in it that is the active one; `select` without it leaves none active. In Edit Mode: the edited object, which stays */
  active?: string;
  /** what `select` adds is selected all at once, as Alt + Click does with a loop, not one after another */
  together?: true;
  view?: View;
  /** as in a step, at the end of the action; an empty list goes back to the whole lesson */
  closeup?: string[];
  /** as in a step, at the end of the action; an empty list takes the red away */
  inwards?: string[];
  /** as in a step, at the end of the action */
  uv?: UvPicture;
  /** how long the action plays */
  seconds?: number;
  /** the one action that matters most, which repeats at the end */
  main?: true;
}

export interface Hotspot {
  id: string;
  label: string;
  /** a point on every model in `models`, in Blender coordinates (Z up, metres) */
  at: [number, number, number];
  /** more points that select this hotspot when clicked, without a dot of their own */
  also?: [number, number, number][];
  /** the shapes this hotspot is true for; left out means only the goal model */
  models?: string[];
  /** the groups of faces that are this part */
  faces?: string[];
  /** 1 to 5 short actions that make this part, listed before `how` and played in the viewer */
  make?: MakeAction[];
  /** the step whose shape and selected objects the animation of `make` starts with; left out means the first step, with nothing selected */
  from?: string;
  /** with `make`, the reason behind it; without, the whole explanation */
  how: string;
  key?: string;
  menu?: string;
  step?: string;
}

/** Every key other than rule, label and hint is an argument for the rule. */
export interface Check {
  rule: string;
  label: string;
  hint?: string;
  [param: string]: unknown;
}

/** A question about how the exercise looks, which no check can answer. `fix` is what to do after a No. */
export interface SelfQuestion {
  ask: string;
  fix: string;
}

/** What the learner must see in Unity, where no check of the extension can look. `fix` is what to do when it is not so. */
export interface Tick {
  see: string;
  fix: string;
}

export interface Lesson {
  id: string;
  level: number;
  order: number;
  title: string;
  manual: string;
  why: string;
  goal: { model: string; caption: string; render?: Render; clip?: string; graph?: true; uv?: UvPicture; /** the last step with the dashed outline of the goal, when something else shows it after that */ dashesUntil?: string };
  steps: Step[];
  hotspots: Hotspot[];
  mistakes: { problem: string; fix: string }[];
  /** written like the text of a step, with lines and lists */
  exercise: string;
  /** the shape of what the exercise asks for */
  exerciseModel?: string;
  /** the animation of what the exercise asks for */
  exerciseClip?: string;
  exerciseRender?: Render;
  /** pictures that the exercise needs, such as drawings to build from */
  exerciseDownloads?: string[];
  starter?: string;
  /** the exercise goes on in the file of the steps, with a model that the starter brought, so nobody loads it twice */
  exerciseContinues?: true;
  /** the exercise is built from an empty file, so the starter is only for the steps */
  exerciseFromNothing?: true;
  checks: Check[];
  selfCheck?: SelfQuestion[];
  tickList?: Tick[];
  hints: string[];
  cards: { q: string; a: string }[];
}

/** Where a file is that a step or the exercise lets the learner download. */
export const downloadUrl = (lesson: Lesson, file: string): string => `/lessons/${lesson.id}/${file}`;

/** The thing the exercise asks for, such as "bench": the object its checks look for, in lower case. */
export const exerciseName = (lesson: Lesson): string => {
  const name = lesson.checks.find((c) => c.rule === "object_exists")?.name;
  return typeof name === "string" ? name.toLowerCase() : "model";
};

/** "2-03" */
export const lessonNumber = (lesson: Lesson): string => `${lesson.level}-${String(lesson.order).padStart(2, "0")}`;

/** What a list of lessons shows, so the browser does not get the whole lessons for it. */
export interface LessonRow {
  id: string;
  level: number;
  order: number;
  number: string;
  title: string;
  /** more words to find it by, only on the page with the search */
  about?: string;
  /** how many review cards it has */
  cards: number;
}

/** The start of a text, to recognise it by. */
export function firstWords(text: string, count = 7): string {
  const [line] = text.split("\n");
  const words = line.split(" ");
  return words.length <= count && line === text ? text : `${words.slice(0, count).join(" ").replace(/[.,:;]$/, "")}…`;
}
