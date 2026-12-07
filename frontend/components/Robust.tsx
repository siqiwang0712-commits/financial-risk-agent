"use client";
import { useRef } from "react";
import { useSearchParams } from "next/navigation";
import { decode, experiment, presets } from "../lib/experiments.mjs";
import { source } from "../lib/project";
import { Frontier, Legend } from "./Frontier";
import { Copy, download } from "./Actions";

const scenarios: Record<string, string> = {
  interval: "Unknown dependence",
  independent: "Independent errors",
  shared: "Shared failure",
  duplicate: "Perfect duplication",
  separation: "Pointwise feasible only",
};
const units = (v: number | null) => (v === null ? "Infeasible" : v.toFixed(3));
const percent = (v: number) => (100 * v).toFixed(2) + "%";
export function Robust() {
  const params = useSearchParams();
  const values = decode(params.get("v"));
  const [p, l, u, e, q, a, b, budget] = values;
  const selected =
    Object.keys(presets).find((k) => presets[k].join() === values.join()) ?? "custom";
  const { known, robust, extra, premium } = experiment(values);
  const chart = useRef<HTMLDivElement>(null);
  function update(next: number[]) {
    const search = new URLSearchParams(location.search);
    search.set("v", next.join());
    history.replaceState(null, "", "?" + search);
  }
  function control(i: number, title: string, min: number, max: number, step = 1) {
    return (
      <label>
        {title}
        <b>{i === 7 ? values[i].toFixed(2) : values[i] + (i < 5 ? "%" : "")}</b>
        <input
          type="range"
          aria-label={title}
          min={min}
          max={max}
          step={step}
          value={values[i]}
          onChange={(ev) => {
            const next = values.slice();
            next[i] = ev.target.valueAsNumber;
            next[2] = Math.min(next[0], next[2]);
            next[1] = Math.min(next[1], next[2]);
            update(next);
          }}
        />
      </label>
    );
  }
  const text = JSON.stringify(
    {
      model: "fair binary truth, symmetric flips",
      percent: { p, l, u, e, q },
      fees: [a, b],
      budget,
      known,
      robust,
      extra,
      premium,
    },
    null,
    2,
  );
  return (
    <div className="labGrid">
      <div>
        <h3>Two paid readings</h3>
        <label>
          Scenario
          <select value={selected} onChange={(ev) => update(presets[ev.target.value])}>
            {Object.entries(scenarios).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
            <option disabled value="custom">
              Custom parameters
            </option>
          </select>
        </label>
        {control(4, "Target coverage", 0, 100)}
        {control(2, "Joint error ceiling (U)", l, p)}
        {control(7, "Expected budget", 0, 12, 0.01)}
        <details>
          <summary>Advanced settings</summary>
          {control(0, "Error per reading", 0, 49)}
          {control(1, "Joint error floor (L)", 0, u)}
          {control(3, "Conditional error limit", 0, 50)}
          {control(5, "Source A fee", 1, 6)}
          {control(6, "Source B fee", 1, 6)}
        </details>
        <p className="note">
          Both readings have {p}% error. Their joint error lies between {l}% and {u}%. Query fees
          (units): A = {a}, B = {b}. The error limit on issued decisions is {e}%.
        </p>
        <div className="actions">
          <button onClick={() => update(presets.interval)}>Reset</button>
          <Copy label="Copy link" />
        </div>
      </div>
      <div className="plot">
        <small>Minimum expected fee at {q}% coverage</small>
        <output>
          {robust.cost === null
            ? "No common policy"
            : units(robust.cost) + (units(robust.cost) === "1.000" ? " unit" : " units")}
        </output>
        <p>
          {!q
            ? "No decision is required. Conditional error is undefined at zero coverage."
            : robust.cost === null
              ? known.cost !== null
                ? "Each law is feasible on its own. No single policy can reach this target across the interval."
                : "Even the upper endpoint rules out this target. A larger budget cannot resolve it."
              : robust.max + 1e-12 < q / 100
                ? "The target exceeds the budget. Raise the budget or reduce coverage."
                : "The interval policy meets the target within budget."}
        </p>
        <Legend />
        <div ref={chart}>
          <Frontier known={known} robust={robust} q={q} limit={a + b} />
        </div>
        <table>
          <thead>
            <tr>
              <th>Dependence</th>
              <th>Fee</th>
              <th>Coverage at budget</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Known at U</th>
              <td>{units(known.cost)}</td>
              <td>{percent(known.max)}</td>
            </tr>
            <tr>
              <th>Interval</th>
              <td>{units(robust.cost)}</td>
              <td>{percent(robust.max)}</td>
            </tr>
          </tbody>
        </table>
        <p className="note">
          {extra === null
            ? "The cost difference is undefined."
            : `Extra fee (units): ${extra.toFixed(3)}${premium === null ? "" : " (" + percent(premium) + ")"}.`}{" "}
          Lines end at the largest feasible coverage. A missing line means no positive coverage is
          possible.
        </p>
        <div className="actions">
          <button onClick={() => download(text, "paired.json", "application/json")}>
            Download data
          </button>
          <button
            onClick={() => {
              const svg = chart.current?.querySelector("svg");
              if (svg) {
                const copy = svg.cloneNode(true) as SVGSVGElement;
                copy.setAttribute("viewBox", "0 0 466 344");
                copy.insertAdjacentHTML(
                  "beforeend",
                  '<rect y="304" width="466" height="40" fill="white"/><path d="M20 324h28" stroke="#17674f" stroke-width="3"/><text x="56" y="329">Across the interval</text><path d="M246 324h28" stroke="#a45019" stroke-width="3" stroke-dasharray="7 5"/><text x="282" y="329">Known at U</text>',
                );
                download(
                  new XMLSerializer().serializeToString(copy),
                  "cost-frontier.svg",
                  "image/svg+xml",
                );
              }
            }}
          >
            Save SVG
          </button>
        </div>
      </div>
      <details className="math">
        <summary>Model, formula and reproduction</summary>
        <p>
          Truth is a fair bit. The two errors have the same marginal probability p and are
          independent of truth. For an error cap ε below p, a feasible agreement policy has its
          lowest coverage at L and highest conditional error at U. If ε ≥ p, buying the cheaper
          reading on a random fraction q costs q × min(fees).
        </p>
        <p>
          Use fractions in the following formula. Let a(t) = 1 − 2p + 2t, k = p − ε, r = εa(U) − U
          and D = ka(L) + r. Positive coverage in the tight regime requires r ≥ 0 and q(r + k) ≤ D.
        </p>
        <pre>C(q) = q [min(fees)(r + k) + max(fees)k] / D</pre>
        <p>
          The published proof assumes free abstention and one fixed law for the entire decision.
          Exact model values have no sampling intervals.
        </p>
        <a href={source + "research/robust/THEORY.md"}>Proof and boundary cases</a>
        <pre>python -m research.robust.run</pre>
      </details>
    </div>
  );
}
