import { Treemap, ResponsiveContainer, Tooltip } from "recharts";
import { CHART_COLORS } from "./Card";

interface TreemapNode {
  name: string;
  value: number;
}

// Recharts injects layout props (x/y/width/height/index) at render time, so
// the content renderer accepts a looser prop shape than the data node.
function Content(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  index?: number;
  name?: string;
}) {
  const { x = 0, y = 0, width = 0, height = 0, index = 0, name = "" } = props;
  const fill = CHART_COLORS[index % CHART_COLORS.length];
  return (
    <g>
      <rect
        x={x}
        y={y}
        width={width}
        height={height}
        style={{ fill, stroke: "var(--color-bg)", strokeWidth: 2 }}
      />
      {width > 60 && height > 24 && (
        <text
          x={x + 6}
          y={y + 16}
          fill="var(--color-bg)"
          fontSize={11}
          fontWeight={600}
        >
          {name.length > 18 ? name.slice(0, 17) + "…" : name}
        </text>
      )}
    </g>
  );
}

export function TreemapCard({
  data,
  format,
}: {
  data: TreemapNode[];
  format: (n: number) => string;
}) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <Treemap
          data={data}
          dataKey="value"
          nameKey="name"
          content={<Content />}
          isAnimationActive={false}
        >
          <Tooltip
            contentStyle={{
              background: "var(--color-popover)",
              border: "1px solid var(--color-border)",
              borderRadius: 10,
              color: "var(--color-text)",
            }}
            formatter={(v: number) => format(v)}
          />
        </Treemap>
      </ResponsiveContainer>
    </div>
  );
}
