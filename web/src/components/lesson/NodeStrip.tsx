import type { MaterialNode, NodePicture, NodeRow } from "@/lib/lessons";
import { type Box, dotAt, HEADER, NODE_WIDTH, nodeHeight, nodesInWords, ringAt, ROW, STRIP, stopX, topOf } from "@/lib/nodes";

/** The dots have the colors they have in Blender, because the steps call them by those. */
const DOTS = { color: "#c7c729", value: "#a1a1a1", vector: "#7f7fe0", shader: "#63c763" };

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
  const from = field && !row.side ? 81 : 8;
  return (
    <g>
      {row.color && <rect x={left + 84} y={top + 2} width={NODE_WIDTH - 92} height={ROW - 4} rx="3" fill={row.color} stroke="#1d1d1d" />}
      {field && <rect x={left + from} y={top + 1} width={NODE_WIDTH - 8 - from} height={ROW - 3} rx="3" className="fill-field" />}
      <text x={out ? left + NODE_WIDTH - 11 : left + (field && row.side ? 13 : 11)} y={middle} textAnchor={out ? "end" : "start"}>{row.name}</text>
      {field && <text x={left + NODE_WIDTH - 13} y={middle} textAnchor="end">{row.value}</text>}
      {row.side && <circle cx={left + (out ? NODE_WIDTH : 0)} cy={middle} r="4.5" fill={DOTS[row.type!]} stroke="#111" />}
    </g>
  );
}

/** The Shader Editor as it is when the step is done, in the place where Blender has it: under the 3D viewport. */
export default function NodeStrip({ picture, bounds, hidden }: { picture: NodePicture; bounds: Box; hidden: boolean }) {
  const pointed = picture.point ?? [];
  const isPointed = (name: string, row: string) => pointed.some(([node, what]) => node === name && what === row);
  return (
    // While a part is open the strip keeps its room, so the model keeps its size.
    <div className={`shrink-0 overflow-x-auto border-t border-gap bg-card ${hidden ? "invisible" : ""}`}>
      <svg
        viewBox={`${bounds.x} ${bounds.y} ${bounds.width} ${bounds.height}`}
        role="img"
        aria-label={nodesInWords(picture)}
        className="mx-auto block max-h-[38vh] w-full min-w-[38rem] fill-fg"
        fontSize="11.5"
        dominantBaseline="central"
      >
        {/* Before the nodes, so a wire passes behind one that is in its way, as in Blender. */}
        {picture.wires.map(([from, output, to, input]) => {
          const [a, b] = [dotAt(picture, from, output, "out"), dotAt(picture, to, input, "in")];
          const bend = Math.max(18, (b.x - a.x) / 2);
          const used = isPointed(from, output) && isPointed(to, input);
          return <path key={`${to} ${input}`} d={`M${a.x} ${a.y}C${a.x + bend} ${a.y} ${b.x - bend} ${b.y} ${b.x} ${b.y}`} fill="none" className={used ? "stroke-accent-text" : "stroke-muted"} strokeWidth={used ? 3 : 2} />;
        })}
        {picture.nodes.map((node) => (
          <g key={node.name}>
            <rect x={node.at[0]} y={node.at[1]} width={NODE_WIDTH} height={nodeHeight(node)} rx="5" className="fill-panel" stroke={node.selected ? "#fff" : "#111"} strokeWidth={node.selected ? 1.8 : 1} />
            <path d={`M${node.at[0] + 1} ${node.at[1] + HEADER}h${NODE_WIDTH - 2}`} stroke="#1a1a1a" />
            <text x={node.at[0] + 10} y={node.at[1] + HEADER / 2} fontWeight="600">{node.title ?? node.name}</text>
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
        {pointed.map((what) => {
          const { x, y, width, height } = ringAt(picture, what);
          return <rect key={what.join()} x={x} y={y} width={width} height={height} rx="4" fill="none" className="stroke-accent-text" strokeWidth="2" />;
        })}
      </svg>
    </div>
  );
}
