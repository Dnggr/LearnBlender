import { animatorInWords, boxOf, FIXED, HEAD, LINE, lineOf, LIST_WIDTH, STATE_HEIGHT, STATE_WIDTH } from "@/lib/animator";
import type { Box } from "@/lib/nodes";
import type { AnimatorArrow, AnimatorPicture } from "@/lib/lessons";
import EditorStrip, { Ring } from "./EditorStrip";

/**
 * The boxes have the colors they have in Unity, a little darker. The learner looks for the orange box there, and here it
 * does not mean "selected": what is selected in the Animator window is blue.
 */
const COLORS: Record<string, string> = { Entry: "#1c7a33", "Any State": "#3a7a70", Exit: "#8f3030", default: "#b0610f", state: "#565656" };

function Arrow({ picture, arrow, color, pointed = false }: { picture: AnimatorPicture; arrow: Pick<AnimatorArrow, "from" | "to">; color?: string; pointed?: boolean }) {
  const { from, to, middle, turn } = lineOf(picture, arrow);
  const look = pointed ? "fill-accent-text stroke-accent-text" : "fill-fg stroke-fg";
  return (
    <g className={color ? undefined : look} fill={color} stroke={color}>
      <path d={`M${from}L${to}`} strokeWidth={pointed ? 2.5 : 1.5} />
      <path d="M-5 -5.5L6 0L-5 5.5z" transform={`translate(${middle}) rotate(${turn})`} stroke="none" />
      {pointed && <circle cx={middle[0]} cy={middle[1]} r="10" fill="none" strokeWidth="2" />}
    </g>
  );
}

function State({ box, name, color, pointed }: { box: Box; name: string; color: string; pointed: boolean }) {
  return (
    <g>
      <rect {...box} rx="4" fill={color} stroke="#1a1a1a" />
      <text x={box.x + STATE_WIDTH / 2} y={box.y + STATE_HEIGHT / 2} textAnchor="middle" fill="#fff">{name}</text>
      {pointed && <Ring x={box.x - 3} y={box.y - 3} width={box.width + 6} height={box.height + 6} />}
    </g>
  );
}

/** The left side: the layers, as in a new window, or the parameters. */
function List({ parameters, point, height }: { parameters: AnimatorPicture["parameters"]; point: string[]; height: number }) {
  const middle = HEAD + LINE / 2;
  const rows = parameters?.map((parameter, i) => ({ ...parameter, top: HEAD + (i + 1) * LINE + 2 }));
  return (
    <g>
      <rect width={LIST_WIDTH} height={height} className="fill-panel" />
      <rect x={parameters ? 58 : 6} y="3" width={parameters ? 76 : 48} height={HEAD - 5} rx="3" className="fill-field" />
      <text x="30" y={HEAD / 2} textAnchor="middle">Layers</text>
      <text x="96" y={HEAD / 2} textAnchor="middle">Parameters</text>
      {point.includes("Parameters") && <Ring x={57} y={2} width={78} height={HEAD - 3} />}
      <path d={`M${LIST_WIDTH - 22} ${middle}h9M${LIST_WIDTH - 17.5} ${middle - 4.5}v9`} className="stroke-fg" strokeWidth="1.5" />
      {point.includes("plus") && <Ring x={LIST_WIDTH - 26} y={HEAD + 2} width={17} height={LINE - 4} />}
      {!rows && <text x="24" y={HEAD + 1.5 * LINE + 2}>Base Layer</text>}
      {rows?.map(({ name, kind, top, point: pointed }) => (
        <g key={name}>
          <path d={`M8 ${top + 9}h8M8 ${top + 13}h8`} className="stroke-muted" />
          <text x="24" y={top + LINE / 2}>{name}</text>
          {kind === "Bool" ? <rect x={LIST_WIDTH - 24} y={top + 5} width="12" height="12" rx="2" className="fill-card stroke-muted" /> : <circle cx={LIST_WIDTH - 18} cy={top + 11} r="6" className="fill-card stroke-muted" />}
          {pointed && <Ring x={4} y={top + 1} width={LIST_WIDTH - 9} height={LINE - 2} />}
        </g>
      ))}
    </g>
  );
}

/** Unity's Animator window as it is when the step is done, under the model. */
export default function AnimatorStrip({ picture, bounds }: { picture: AnimatorPicture; bounds: Box }) {
  const { states, parameters, arrows = [], point = [] } = picture;
  return (
    <EditorStrip bounds={bounds} words={animatorInWords(picture)}>
      <defs>
        <pattern id="animator-grid" x={LIST_WIDTH} y={HEAD} width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M0 .5H20M.5 0V20" stroke="#fff" strokeOpacity="0.05" />
        </pattern>
      </defs>
      <rect x={LIST_WIDTH} y={HEAD} width={bounds.width - LIST_WIDTH} height={bounds.height - HEAD} fill="url(#animator-grid)" />
      <text x={LIST_WIDTH + 12} y={HEAD / 2}>Base Layer</text>
      <text x={bounds.width - 12} y={HEAD / 2} textAnchor="end" className="fill-muted">Animator</text>
      <path d={`M0 ${HEAD - 0.5}H${bounds.width}`} stroke="#1a1a1a" />
      <List parameters={parameters} point={point} height={bounds.height} />
      {/* The boxes lie over the ends of the arrows. */}
      {states.length > 0 && <Arrow picture={picture} arrow={{ from: "Entry", to: states[0].name }} color={COLORS.default} />}
      {arrows.map((arrow) => (
        <Arrow key={`${arrow.from} ${arrow.to}`} picture={picture} arrow={arrow} pointed={arrow.point} />
      ))}
      {FIXED.map((name) => (
        <State key={name} box={boxOf(picture, name)} name={name} color={COLORS[name]} pointed={name === "Any State" && point.includes(name)} />
      ))}
      {states.map(({ name, point: pointed = false }, i) => (
        <State key={name} box={boxOf(picture, name)} name={name} color={i === 0 ? COLORS.default : COLORS.state} pointed={pointed} />
      ))}
    </EditorStrip>
  );
}
