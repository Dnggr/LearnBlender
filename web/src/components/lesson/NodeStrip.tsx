import type { MaterialNode, NodePicture, NodeRow } from "@/lib/lessons";
import { type Box, dotAt, HEADER, NODE_WIDTH, nodeHeight, nodesInWords, PATH, ringAt, ROW, STRIP, stopX, topOf, wireOffset } from "@/lib/nodes";
import EditorStrip, { Ring } from "./EditorStrip";

/** The dots have the colors they have in Blender, because the steps call them by those. */
export const DOTS = { color: "#c7c729", value: "#a1a1a1", vector: "#7f7fe0", shader: "#63c763", geometry: "#00d6a3", rotation: "#a663c7", boolean: "#cca6d6", integer: "#598c5c", object: "#ed9e5c", text: "#70b2ff" };
/** The colors of the titles in the Geometry Node Editor. The rest are as dark there as here. */
export const TINTS = { geometry: "#1d725e", input: "#82354c", converter: "#246283" };

function Dot({ x, y, row }: { x: number; y: number; row: NodeRow }) {
  const paint = { fill: DOTS[row.type!], stroke: "#111" };
  if (row.shape === "bar") return <rect x={x - 3} y={y - (row.many ? 8 : 5.5)} width="6" height={row.many ? 16 : 11} rx="1" {...paint} />;
  if (row.shape === "diamond") return <path d={`M${x - 5.5} ${y}l5.5 -5.5l5.5 5.5l-5.5 5.5z`} {...paint} />;
  return <circle cx={x} cy={y} r="4.5" {...paint} />;
}

function Row({ node, row }: { node: MaterialNode; row: NodeRow }) {
  const [left] = node.at;
  const top = node.at[1] + topOf(node, row);
  const middle = top + ROW / 2;
  if (row.stops) {
    const chosen = row.chosen!;
    const id = `ramp-${node.at.join("-")}-${row.stops.flat().join("-").replaceAll("#", "")}`;
    return (
      <g>
        <linearGradient id={id}>
          {row.stops.map(([position, color], i) => (
            <stop key={i} offset={position} stopColor={color} />
          ))}
        </linearGradient>
        <rect x={left + 8} y={top + 3} width={NODE_WIDTH - 16} height={STRIP - 11} fill={`url(#${id})`} />
        {row.stops.map(([position, color], i) => (
          <g key={i}>
            <path d={`M${stopX(position, left)} ${top + 3}v${STRIP - 11}`} stroke={i === chosen ? "#fff" : "#000"} strokeWidth="1.2" />
            <rect x={stopX(position, left) - 4} y={top + STRIP - 13} width="8" height="8" rx="1.5" fill={color} stroke={i === chosen ? "#fff" : "#000"} strokeWidth="1.2" />
          </g>
        ))}
        <rect x={left + 8} y={top + STRIP + 1} width="26" height={ROW - 3} rx="3" className="fill-field" />
        <text x={left + 21} y={top + STRIP + ROW / 2} textAnchor="middle">{chosen}</text>
        <rect x={left + 38} y={top + STRIP + 1} width={NODE_WIDTH - 46} height={ROW - 3} rx="3" className="fill-field" />
        <text x={left + 44} y={top + STRIP + ROW / 2}>Pos</text>
        <text x={left + NODE_WIDTH - 13} y={top + STRIP + ROW / 2} textAnchor="end">{row.stops[chosen][0].toFixed(3)}</text>
        <rect x={left + 8} y={top + STRIP + ROW + 1} width={NODE_WIDTH - 16} height={ROW - 3} rx="3" fill={row.stops[chosen][1]} stroke="#1d1d1d" />
      </g>
    );
  }
  const out = row.side === "out";
  const field = row.value !== undefined;
  // A setting has its name beside its field, and a number has it inside.
  const from = field && !row.side && !row.bare ? 81 : 8;
  return (
    <g>
      {row.color && <rect x={left + 84} y={top + 2} width={NODE_WIDTH - 92} height={ROW - 4} rx="3" fill={row.color} stroke="#1d1d1d" />}
      {field && <rect x={left + from} y={top + 1} width={NODE_WIDTH - 8 - from} height={ROW - 3} rx="3" className="fill-field" />}
      {!row.bare && <text x={out ? left + NODE_WIDTH - 11 : left + (field && row.side ? 13 : 11)} y={middle} textAnchor={out ? "end" : "start"}>{row.name}</text>}
      {field && <text x={row.bare ? left + 14 : left + NODE_WIDTH - 13} y={middle} textAnchor={row.bare ? "start" : "end"}>{row.value}</text>}
      {row.numbers?.map((number, i) => (
        <g key={i}>
          <rect x={left + 8} y={top + ROW * (i + 1) + 1} width={NODE_WIDTH - 16} height={ROW - 2} className="fill-field" />
          <text x={left + NODE_WIDTH / 2} y={middle + ROW * (i + 1)} textAnchor="middle">{number}</text>
        </g>
      ))}
      {row.side && !out && <Dot x={left} y={middle} row={row} />}
      {(out || row.side === "both") && <Dot x={left + NODE_WIDTH} y={middle} row={{ ...row, many: undefined }} />}
    </g>
  );
}

/** The Shader Editor, or the Geometry Node Editor, as it is when the step is done, in the place where Blender has it: under the 3D viewport. */
export default function NodeStrip({ picture, bounds, hidden }: { picture: NodePicture; bounds: Box; hidden: boolean }) {
  const pointed = picture.point ?? [];
  const isPointed = (name: string, row: string) => pointed.some(([node, what]) => node === name && what === row);
  return (
    <EditorStrip bounds={bounds} words={nodesInWords(picture)} hidden={hidden}>
      {picture.path && <text x={bounds.x + 14} y={bounds.y + PATH / 2 + 3} className="fill-muted">{picture.path.join("  ›  ")}</text>}
      {/* Before the nodes, so a wire passes behind one that is in its way, as in Blender. */}
      {picture.wires.map(([from, output, to, input], index) => {
        const [a, b] = [dotAt(picture, from, output, "out"), dotAt(picture, to, input, "in")];
        b.y += wireOffset(picture, index);
        const sent = picture.nodes.find((node) => node.name === from)!.rows.find((row) => row.name === output && row.side !== "in")!;
        const bend = Math.max(18, (b.x - a.x) / 2);
        const used = isPointed(from, output) && isPointed(to, input);
        return <path key={`${from} ${to} ${input}`} d={`M${a.x} ${a.y}C${a.x + bend} ${a.y} ${b.x - bend} ${b.y} ${b.x} ${b.y}`} fill="none" className={used ? "stroke-accent-text" : "stroke-muted"} style={picture.path && !used ? { stroke: DOTS[sent.type!] } : undefined} strokeWidth={used ? 3 : 2} strokeDasharray={sent.field ? "5 3" : undefined} />;
      })}
      {picture.nodes.map((node) => (
        <g key={node.name}>
          <rect x={node.at[0]} y={node.at[1]} width={NODE_WIDTH} height={nodeHeight(node)} rx="5" className="fill-panel" stroke={node.selected ? "#fff" : "#111"} strokeWidth={node.selected ? 1.8 : 1} />
          {node.tint && <path d={`M${node.at[0] + 1} ${node.at[1] + HEADER}v-${HEADER - 5}q0 -4 4 -4h${NODE_WIDTH - 10}q4 0 4 4v${HEADER - 5}z`} fill={TINTS[node.tint]} />}
          <path d={`M${node.at[0] + 1} ${node.at[1] + HEADER}h${NODE_WIDTH - 2}`} stroke="#1a1a1a" />
          <text x={node.at[0] + 10} y={node.at[1] + HEADER / 2} fontWeight="600" {...((node.title ?? node.name).length > 24 && { textLength: NODE_WIDTH - 20, lengthAdjust: "spacingAndGlyphs" })}>{node.title ?? node.name}</text>
        </g>
      ))}
      {picture.nodes.map((node) => (
        <g key={node.name}>
          {node.rows.map((row) => (
            <Row key={`${row.side} ${row.name}`} node={node} row={row} />
          ))}
          {node.more && <text x={node.at[0] + 11} y={node.at[1] + nodeHeight(node) - 14} className="fill-muted">…</text>}
        </g>
      ))}
      {pointed.map((what) => (
        <Ring key={what.join()} {...ringAt(picture, what)} />
      ))}
    </EditorStrip>
  );
}
