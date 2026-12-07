import { paired } from "../lib/paired.mjs";
type Series = ReturnType<typeof paired>;
export function Frontier({
  known,
  robust,
  q,
  limit,
  dark = false,
}: {
  known: Series;
  robust: Series;
  q: number;
  limit: number;
  dark?: boolean;
}) {
  const ink = dark ? "#f3f8f4" : "#18372f",
    muted = dark ? "#c1d6ce" : "#425f54",
    grid = dark ? "#416058" : "#cedbd4";
  const green = dark ? "#9de9c5" : "#17674f",
    ochre = dark ? "#f3bc78" : "#a45019";
  const x = (v: number) => 48 + 392 * v,
    y = (v: number) => 238 - (184 * v) / limit;
  const point = (s: Series) => [x(s.ceiling), y(s.price * s.ceiling)];
  const target = q / 100;
  return (
    <svg
      viewBox="0 0 466 304"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label={`Minimum expected fee by required coverage. Known dependence reaches ${(100 * known.ceiling).toFixed(2)}%, interval policy reaches ${(100 * robust.ceiling).toFixed(2)}%.`}
      fontFamily="Arial, sans-serif"
      fontSize="14"
      fill={ink}
    >
      <title>Expected query fee by coverage</title>
      <desc>
        Solid line: one policy across the interval. Dashed line: known dependence at the upper
        endpoint. Lines end at the maximum feasible coverage.
      </desc>
      <rect width="466" height="304" fill={dark ? "#102e27" : "#ffffff"} />
      <text x="2" y="17" fill={muted}>
        Expected fee (units)
      </text>
      {[0, 1, 2, 3, 4].map((i) => {
        const v = (limit * i) / 4;
        return (
          <g key={i}>
            <path d={`M48 ${y(v)}H440`} stroke={grid} />
            <text x="37" y={y(v) + 5} textAnchor="end" fill={muted}>
              {+v.toFixed(2)}
            </text>
            <text x={x(i / 4)} y="261" textAnchor="middle" fill={muted}>
              {25 * i}%
            </text>
          </g>
        );
      })}
      <path d="M48 54V238H440" stroke={muted} fill="none" />
      <path d={`M${x(target)} 47V238`} stroke={muted} strokeDasharray="2 4" />
      <text x={Math.min(417, Math.max(70, x(target)))} y="38" textAnchor="middle" fill={ink}>
        {q}%
      </text>
      {[robust, known].map((s, i) => {
        const [cx, cy] = point(s);
        const color = i ? ochre : green;
        return (
          <g key={i}>
            {s.ceiling > 0 && (
              <>
                <path
                  d={`M48 238L${cx} ${cy}`}
                  stroke={color}
                  strokeWidth="3"
                  strokeDasharray={i ? "7 5" : undefined}
                  fill="none"
                />
                <circle cx={cx} cy={cy} r="4" fill={color} />
              </>
            )}
            {s.cost !== null && q > 0 && (
              <circle
                cx={x(target)}
                cy={y(s.cost)}
                r={i ? 3.8 : 5.8}
                stroke={color}
                strokeWidth="2"
                fill={dark ? "#102e27" : "white"}
              />
            )}
          </g>
        );
      })}
      <text x="244" y="293" textAnchor="middle" fill={muted}>
        Required coverage
      </text>
    </svg>
  );
}
export function Legend() {
  return (
    <div className="legend">
      <span>Across the interval</span>
      <span>Known at U</span>
    </div>
  );
}
