"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Robust } from "./Robust";
import { Guardian } from "./Guardian";
import { source as repo } from "../lib/project";
import { useState } from "react";
import data from "../lib/core.json";
import { bound } from "../lib/bounds.mjs";

const pct = (n: number | null) => (n === null ? "Undefined" : (n * 100).toFixed(2) + "%");
function Range({
  label,
  n,
  set,
  max,
  min = 0,
}: {
  label: string;
  n: number;
  set: (v: number) => void;
  max: number;
  min?: number;
}) {
  return (
    <label>
      {label} <b>{n}</b>
      <input type="range" min={min} max={max} value={n} onChange={(e) => set(+e.target.value)} />
    </label>
  );
}
function Graph() {
  const [lost, set] = useState<number[]>([]);
  const active = [0, 1, 2, 3].filter((i) => !lost.includes(i));
  return (
    <>
      <div>
        <h3>Four facts, one filing</h3>
        <p>
          This example requires two facts. Select a fact to remove it, or withdraw their common
          source.
        </p>
        <button onClick={() => set([0, 1, 2, 3])}>Withdraw filing</button>{" "}
        <button onClick={() => set([])}>Restore all</button>
      </div>
      <div>
        <div className="rootNode">10-K · shared source</div>
        <div className="branches">
          {["Cash", "Debt", "Sales", "Income"].map((x, i) => (
            <button
              key={i}
              aria-pressed={active.includes(i)}
              onClick={() => set(active.includes(i) ? [...lost, i] : lost.filter((j) => j !== i))}
            >
              {x}
              <br />
              {active.includes(i) ? "Present" : "Removed"}
            </button>
          ))}
        </div>
        <output>
          {active.length} / 4 · {active.length >= 2 ? "Support retained" : "Withhold proposal"}
        </output>
        <p>
          Missing inputs affect{" "}
          {lost.length
            ? [...new Set(lost.map((i) => (i < 2 ? "liquidity" : "profitability")))].join(" and ")
            : "neither dimension"}
          . This diagram tests support only.
        </p>
      </div>
    </>
  );
}
function Acquire() {
  const [n, N] = useState(8),
    [k, K] = useState(3),
    [b, B] = useState(4),
    [fee, F] = useState(1),
    [aware, A] = useState(false);
  const m = Math.min(n, Math.floor(b / fee)),
    offers = Array.from({ length: n }, (_, i) => Math.max(0, i - n + k));
  const order = offers.map((_, i) => i);
  if (aware)
    order.sort(
      (a, b) => Number(offers.indexOf(offers[a]) !== a) - Number(offers.indexOf(offers[b]) !== b),
    );
  const taken = order.slice(0, m),
    d = new Set(taken.map((i) => offers[i])).size;
  const hidden =
    m < k
      ? 0
      : Array.from({ length: k - 1 }, (_, i) => (m - i) / (n - i)).reduce((x, y) => x * y, 1);
  return (
    <>
      <div>
        <h3>Finding distinct sources</h3>
        <Range
          label="Offers"
          n={n}
          set={(v) => {
            N(v);
            K(Math.min(v, k));
          }}
          min={2}
          max={16}
        />
        <Range label="Sources" n={k} set={K} min={2} max={n} />
        <Range label="Budget" n={b} set={B} max={32} />
        <details>
          <summary>Advanced settings</summary>
          <Range label="Unit cost" n={fee} set={F} min={1} max={4} />
        </details>
      </div>
      <div>
        <label>
          Query order
          <select value={+aware} onChange={(e) => A(!!+e.target.value)}>
            <option value={0}>Blind · label order</option>
            <option value={1}>Visible · new source first</option>
          </select>
        </label>
        <p>
          {n === k ? (
            "Each offer has its own source."
          ) : (
            <>The first {n - k + 1} offers share a source. Each remaining offer has its own.</>
          )}{" "}
          All sources are valid. The list pairs each purchase with its source.
        </p>
        {taken.map((i) => (
          <code key={i}>
            #{i + 1} → S{offers[i] + 1}{" "}
          </code>
        ))}
        <output>
          {d} / {k} · {d === k ? "Complete" : "Incomplete"}
        </output>
        <p>
          Remaining budget: {b - m * fee}. With labels visible, the planner can find{" "}
          {Math.min(k, m)} of {k} sources. If labels are randomly assigned and hidden, the chance of
          finding all sources is {pct(hidden)}. The list shows one fixed order.
        </p>
      </div>
    </>
  );
}
function Risk() {
  const [n, N] = useState(200),
    [m, M] = useState(100),
    [x, X] = useState(1),
    [e, E] = useState(5),
    [c, C] = useState(95),
    [k, K] = useState(1);
  const alpha = (100 - c) / 100 / k,
    u = bound(m, x, alpha);
  return (
    <>
      <div>
        <h3>Conditional error bound</h3>
        <Range
          label="Cases"
          n={n}
          set={(v) => {
            N(v);
            M(Math.min(v, m));
            X(Math.min(v, x));
          }}
          max={1000}
        />
        <Range
          label="Issued"
          n={m}
          set={(v) => {
            M(v);
            X(Math.min(v, x));
          }}
          max={n}
        />
        <Range label="Errors" n={x} set={X} max={m} />
        <Range label="Risk cap (%)" n={e} set={E} min={1} max={50} />
        <details>
          <summary>Advanced settings</summary>
          <Range label="Confidence (%)" n={c} set={C} min={80} max={99} />
          <Range label="Fixed policies" n={k} set={K} min={1} max={100} />
        </details>
      </div>
      <div>
        <small>One-sided Clopper–Pearson bound</small>
        <output>{pct(u)}</output>
        <strong>
          {u === null
            ? "No issued cases. Risk is undefined."
            : u <= e / 100
              ? "Within the limit"
              : "Above the limit"}
        </strong>
        <p>
          Unadjusted upper bound {pct(bound(m, x, (100 - c) / 100))}. With zero errors, at least{" "}
          {Math.ceil(Math.log(alpha) / Math.log1p(-e / 100))} issued cases are needed to meet this
          cap after Bonferroni correction.
        </p>
        <p>
          Requires independent and identically distributed cases, reliable labels and policies fixed
          before sampling. This calculation cannot qualify a live policy.
        </p>
      </div>
    </>
  );
}
const rules = ["exact", "information", "gain", "static"],
  names = ["Optimal flow", "Information gain", "Error reduction", "Cheapest first"];
function Compare() {
  const [e, E] = useState(10),
    [j, J] = useState(3),
    [cost, C] = useState(1);
  const budgets = [0.25, 0.5, 1, 1.5, 2, 3],
    rows = data.grid.filter((x) => x.epsilon === e / 100 && x.fees[1] === cost);
  return (
    <>
      <div>
        <h3>Same budget, different queries</h3>
        <p>
          {data.n} historical cases reused for development. Each method knows the empirical joint
          distribution and optimizes stopping.
        </p>
        <label>
          Risk cap
          <select value={e} onChange={(v) => E(+v.target.value)}>
            {[10, 20, 30].map((v) => (
              <option value={v} key={v}>
                {v}%
              </option>
            ))}
          </select>
        </label>
        <label>
          Query costs
          <select value={cost} onChange={(v) => C(+v.target.value)}>
            <option value={1}>1 / 1 / 1 / 1</option>
            <option value={2}>1 / 2 / 1 / 2</option>
          </select>
        </label>
        <label>
          Expected budget
          <select value={j} onChange={(v) => J(+v.target.value)}>
            {budgets.map((v, i) => (
              <option key={v} value={i}>
                {v}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div>
        <small>Coverage at budget {budgets[j]}</small>
        {rules.map((r, i) => {
          const row = rows.find((x) => x.rule === r && x.budget === budgets[j])!;
          return (
            <div key={r} className="resultRow">
              <b>
                {names[i]} · {pct(row.coverage)}
              </b>
              <progress max={1} value={row.coverage} aria-label={names[i]} />
              <span>
                Risk {pct(row.risk)} · spend {row.cost.toFixed(3)}
              </span>
            </div>
          );
        })}
        <p>
          The review floor is zero. At the 10% error limit, a small subset can account for the
          difference in coverage.
        </p>
      </div>
    </>
  );
}
const tools = [
  { name: "Robust cost", id: "cost", Tool: Robust },
  { name: "Dependency", id: "dependency", Tool: Graph },
  { name: "Acquisition", id: "acquisition", Tool: Acquire },
  { name: "Risk control", id: "risk", Tool: Risk },
  { name: "Cost & coverage", id: "coverage", Tool: Compare },
];
export function Lab() {
  const params = useSearchParams();
  const [reset, setReset] = useState(0);
  const { name, id, Tool } = tools.find((t) => t.id === params.get("tool")) ?? tools[0];
  return (
    <div className="lab">
      <nav className="selector" aria-label="Experiments">
        {tools.map((t) => (
          <Link
            key={t.id}
            href={"/lab?tool=" + t.id}
            scroll={false}
            aria-current={t.id === id ? "page" : undefined}
          >
            {t.name}
          </Link>
        ))}
      </nav>
      <section aria-label={name}>
        <h2 className="silent">{name}</h2>
        {id === "cost" ? (
          <Robust />
        ) : (
          <>
            <div key={reset} className="labGrid">
              <Tool />
            </div>
            <button onClick={() => setReset((r) => r + 1)}>Reset</button>
          </>
        )}
      </section>
      <aside className="guide">
        <Guardian size={38} />
        <div>
          <b>Reproduce the experiments</b>
          <p>
            <a href={repo + "research/v050/CORE_PROTOCOL.md"}>Study design</a> ·{" "}
            <a href={repo + "frontend/lib/core.json"}>144 model comparisons</a> ·{" "}
            <Link href="/developers">Run locally</Link>
          </p>
        </div>
      </aside>
    </div>
  );
}
