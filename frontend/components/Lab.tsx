"use client";
import {Guardian} from "./Guardian";
import site from "../lib/research.json";
import {paired} from "../lib/paired.mjs";
import { useState } from "react";
import data from "../lib/core.json";
import { bound } from "../lib/bounds.mjs";

const repo =
  "https://github.com/siqiwang0712-commits/financial-risk-agent/blob/preview/v0.5-statistical-assurance/";
const pct = (n: number | null) =>
  n === null ? "Undefined" : (n * 100).toFixed(2) + "%";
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
      <input
        type="range"
        min={min}
        max={max}
        value={n}
        onChange={(e) => set(+e.target.value)}
      />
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
          Synthetic support rule · any two facts. Remove a fact or withdraw the
          entire filing.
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
              onClick={() =>
                set(
                  active.includes(i)
                    ? [...lost, i]
                    : lost.filter((j) => j !== i),
                )
              }
            >
              {x}
              <br />
              {active.includes(i) ? "Present" : "Removed"}
            </button>
          ))}
        </div>
        <output>
          {active.length} / 4 ·{" "}
          {active.length >= 2 ? "Support retained" : "Withhold proposal"}
        </output>
        <p>
          Missing inputs affect{" "}
          {lost.length
            ? [
                ...new Set(
                  lost.map((i) => (i < 2 ? "liquidity" : "profitability")),
                ),
              ].join(" and ")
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
      (a, b) =>
        Number(offers.indexOf(offers[a]) !== a) -
        Number(offers.indexOf(offers[b]) !== b),
    );
  const taken = order.slice(0, m),
    d = new Set(taken.map((i) => offers[i])).size;
  const hidden =
    m < k
      ? 0
      : Array.from({ length: k - 1 }, (_, i) => (m - i) / (n - i)).reduce(
          (x, y) => x * y,
          1,
        );
  return (
    <>
      <div>
        <h3>Buy distinct sources</h3>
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
        <Range label="Unit cost" n={fee} set={F} min={1} max={4} />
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
          One large block and {k - 1} singletons. All sources valid. Each chip
          shows the purchased offer and revealed source.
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
          {b - m * fee} units left. Visible oracle finds {Math.min(k, m)}{" "}
          sources. Under random label assignment the exact blind probability of
          finding all is {pct(hidden)}. The chips show a fixed ordering.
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
        <h3>Screen a fixed policy</h3>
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
        <Range label="Confidence (%)" n={c} set={C} min={80} max={99} />
        <Range label="Fixed policies" n={k} set={K} min={1} max={100} />
      </div>
      <div>
        <small>ONE-SIDED CLOPPER–PEARSON</small>
        <output>{pct(u)}</output>
        <strong>
          {u === null
            ? "No issues · risk undefined"
            : u < e / 100
              ? "Below cap"
              : "At or above cap"}
        </strong>
        <p>
          Unadjusted upper bound {pct(bound(m, x, (100 - c) / 100))}. With zero
          errors, at least {Math.ceil(Math.log(alpha) / Math.log1p(-e / 100))}{" "}
          issued cases are needed to meet this cap after Bonferroni correction.
        </p>
        <p>
          Requires independent and identically distributed cases, reliable
          labels and policies fixed before sampling. This calculation cannot
          qualify a live policy.
        </p>
      </div>
    </>
  );
}
const rules = ["exact", "information", "gain", "static"],
  names = [
    "Optimal flow",
    "Information gain",
    "Error reduction",
    "Cheapest first",
  ];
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
          {data.n} exposed historical cases · model access simulation. Each
          method knows the empirical joint distribution and optimizes stopping.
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
        <small>COVERAGE AT BUDGET {budgets[j]}</small>
        {rules.map((r, i) => {
          const row = rows.find(
            (x) => x.rule === r && x.budget === budgets[j],
          )!;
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
          Review floor 0. At a 10% cap, a small subset can drive the difference.
          No independent validation.
        </p>
      </div>
    </>
  );
}
function Robust() {
  const [p,P]=useState(20), [l,L]=useState(0), [u,U]=useState(4), [e,E]=useState(10),
    [q,Q]=useState(50), [low,A]=useState(1), [high,B]=useState(2), [budget,D]=useState(180),
    [visible,V]=useState(false);
  const at=(lower:number)=>paired(p,lower,u,e,q,low,high,budget/100);
  const known=at(u), robust=at(l), plan=visible?known:robust;
  const cost=(c:number|null)=>c===null?"infeasible":c.toFixed(3);
  const path=(r:typeof plan)=>`M 0 160 L ${320*r.ceiling} ${160-160*r.price*r.ceiling/(low+high)}`;
  return <>
    <div>
      <h3>Two readings, one decision</h3>
      <Range label="Single error (%)" max={49} n={p} set={v=>{P(v);U(Math.min(v,u));L(Math.min(v,l));}} />
      <Range label="Joint error · L (%)" max={u} n={l} set={L}/>
      <Range label="Joint error · U (%)" min={l} max={p} n={u} set={U}/>
      <Range label="Risk limit (%)" max={50} n={e} set={E}/>
      <Range label="Target coverage (%)" max={100} n={q} set={Q}/>
      <Range label="First source fee" min={1} max={6} n={low} set={A}/>
      <Range label="Second source fee" min={1} max={6} n={high} set={B}/>
      <Range label="Expected budget (hundredths)" max={1200} n={budget} set={D}/>
      <label>Dependence information<select value={visible?"known":"interval"} onChange={ev=>V(ev.target.value==="known")}>
        <option value="interval">Only the interval is visible</option><option value="known">Joint error known at U</option>
      </select></label>
    </div>
    <div>
      <small>ROBUST DECISION LAB · PROVED WITHIN MODEL</small>
      <output aria-live="polite">{pct(plan.max)} attainable coverage</output>
      <p>At a budget of {(budget/100).toFixed(2)}, the target is {plan.cost===null?"impossible even with more budget":plan.max+1e-12<q/100?"over budget":"feasible"}. {q===0 || !plan.max?"Risk at zero coverage is undefined.":""}</p>
      <p>Cost at U alone · {cost(known.cost)}<br/>Cost across the interval · {cost(robust.cost)}<br/>Extra cost · {known.cost!==null && robust.cost!==null?cost(robust.cost-known.cost):"undefined"}</p>
      <h3>Cost by coverage</h3>
      <small>Expected fee · 0 to {low+high}</small>
      <svg className="pricePlot" viewBox="-2 -4 326 172" role="img" aria-label="Expected cost against coverage. Lines end at the largest feasible coverage.">
        <path d="M0 0 V160 H320 M0 80 H320" fill="none" stroke="#729a90"/>
        <path d={path(robust)} fill="none" stroke="#9cebd0" strokeWidth="4"/>
        <path d={path(known)} fill="none" stroke="#ffc57a" strokeWidth="3" strokeDasharray="6 5"/>
        <circle cx={320*plan.max} cy={160-160*plan.price*plan.max/(low+high)} r="4" fill="white"/>
      </svg>
      <small>0 — Coverage — 100%</small>
      <p>Solid green covers the interval. Dashed orange assumes U. Each line stops at its feasibility limit. The dot marks your budget optimum.</p>
      <p>For a tight risk limit, agreement is least frequent at L. Conditional error is highest at U. The optimal mix buys the cheaper reading alone or buys both and issues only on agreement.</p>
      <a href={repo+"research/robust/THEORY.md"}>Assumptions, proof and counterexample ↗</a>
    </div>
  </>;
}

function Filings(){
  const [idx,I]=useState(0),[b,B]=useState(2);
  const row=site.filings[idx], [a,d]=row.values;
  return <div className="labGrid"><div>
    <h3>Audit a cached filing</h3>
    <label>Issuer and period<select value={idx} onChange={ev=>I(+ev.target.value)}>
      {site.filings.map((r,i)=><option key={r.accession} value={i}>{r.ticker} · {r.period}</option>)}
    </select></label>
    <Range label="Read budget" n={b} max={2} set={B}/>
    <a href={row.url}>SEC · {row.accession} ↗</a>
    <p>CIK {row.cik} · USD · cache date {row.period}</p>
    {row.check?<p><a href={row.check.document}>Original statement · {row.check.statement} ↗</a><br/>{row.check.status.replaceAll("_"," ")}{row.check.status==="DATE_MISMATCH"?" · Withhold pending date reconciliation.":""}</p>:<p>Statement date has not been independently checked.</p>}
  </div><div>
    <small>CACHED SEC FACTS · NO LIVE REQUEST</small>
    <p>AssetsCurrent · {b?a?.toLocaleString("en-US")??"missing":"unread"}<br/>
    LiabilitiesCurrent · {b===2&&a!=null?d?.toLocaleString("en-US")??"missing":"unread"}</p>
    <output>{b===2&&a!=null&&d?(a/d).toFixed(3)+"×":"Insufficient evidence"}</output>
    <p>Cached current assets divided by current liabilities. Both inputs depend on one filing. This calculation has no decision authority.</p>
    <details><summary>Source version</summary><code>{row.version}</code></details>
  </div></div>;
}

const tools = [Robust, Graph, Acquire, Risk, Compare];
export function Lab() {
  const [tab, T] = useState(0),
    [id, I] = useState(0);
  const Tool = tools[tab],
    item = data.cases[id];
  return (
    <div className="lab">
      <section id="lab">
        <Guardian /> <small>01 / RESEARCH PREVIEW · LEVEL 1</small>
        <h2>Evidence &amp; Decision Lab</h2>
        <div className="labNav">
          {["Robust cost", "Dependency", "Acquisition", "Risk control", "Cost & coverage"].map(
            (s, i) => (
              <button key={s} aria-pressed={tab === i} onClick={() => T(i)}>
                {s}
              </button>
            ),
          )}
        </div>
        <div className="labGrid">
          <Tool />
        </div>
        <p>
          <a href={repo + "research/v050/CORE_THEORY.md"}>Read the proof</a> ·{" "}
          <a href={repo + "frontend/lib/core.json"}>Inspect all 144 results</a>{" "}
          · <a href={repo + "research/v050/CORE_PROTOCOL.md"}>Study design</a>
        </p>
      </section>
      <section id="filings">
        <small>02 / HISTORICAL SEC FILINGS · OFFLINE REPLAY</small>
        <h2>What the filing supports</h2><Filings/><h3 id="certificates">Certificate explorer</h3>
        <div className="labNav">
          {data.cases.map((v, i) => (
            <button key={v.id} aria-pressed={i === id} onClick={() => I(i)}>
              {v.id.toUpperCase()}
            </button>
          ))}
        </div>
        <div className="labGrid">
          <div>
            <a href={item.url}>{item.accession} ↗</a>
            <h3>Current ratio</h3>
            <p>
              01 · Current assets{" "}
              {item.fields.current_assets.toLocaleString("en-US")} USD
              <br />
              02 · Current liabilities{" "}
              {item.fields.current_liabilities.toLocaleString("en-US")} USD
            </p>
            <output>
              {(
                item.fields.current_assets / item.fields.current_liabilities
              ).toFixed(3)}
              ×
            </output>
            <p>
              {item.id==="aapl-2021"?"The cache date differs from the statement date. See the audit above. ":""}Two reads share one filing. Withdrawing it removes both inputs.
            </p>
          </div>
          <div>
            <small>FULL FILING SNAPSHOT · v0.4.2</small>
            <h3>
              {item.proposal} → {item.full}
            </h3>
            <p>
              {item.reasons
                .map((r) => r.toLowerCase().replaceAll("_", " "))
                .join(" · ")}
            </p>
            <p>
              Two-field replay · {item.partial}
              <br />
              Shadow check · {item.shadow}
            </p>
            <a href={repo + "research/v050/cases/" + item.id + ".json"}>
              Certificate · {item.certificate} ↗
            </a>
          </div>
        </div>
      </section>
      <section id="bench">
        <small>03 / DEVELOPMENT DATA</small>
        <h2>FinRiskBench</h2>
        <h3>2.0 preview · Interactive challenges</h3>
        <p>Rule baseline on reused filings with controlled changes. Each count shows supported answers issued out of 87 attempts.</p>
        <div className="benchRows">{Object.entries(site.bench).map(([name,v])=><div key={name}><small>{name.toUpperCase()}</small><strong>{v.issued} / {v.n}</strong>{v.cost} paid reads</div>)}</div>
        <a href={repo+"research/finriskbench/interactive.py"}>Run a custom agent ↗</a>
        <div className="labGrid">
          <div>
            <h3>{data.tasks.toLocaleString("en-US")} extraction tasks</h3>
            <p>
              {data.filings} filings from {data.firms} companies. Machine
              references, exposed to development. The cached liquidity check
              supported {data.supported} ratios in {data.attempts} reads.
            </p>
            <a href={repo + "research/finriskbench/README.md"}>
              Dataset card &amp; scoring
            </a>
          </div>
          <div id="developers">
            <h3>Developers</h3>
            <p>From the preview checkout, run the offline replay.</p>
            <pre>
              python -m pip install &apos;.[research]&apos;{"\n"}python -m
              research.v050.core --check
            </pre>
            <a href={repo + "README.md"}>Documentation</a> ·{" "}
            <a href={repo + "research/v050/CORE_CLOSURE_MATRIX.md"}>
              Project status
            </a>
          </div>
        </div>
      </section>
      <section id="independent">
        <small>04 / INDEPENDENT EVALUATION · BLOCKED</small>
        <h2>What remains untested?</h2>
        <p>We have no independent calibration or evaluation cohort for the filing audit. The 675 historical predictions and public benchmark have already informed development. E5 still lacks its verified 270-company exclusion list. No production calibration certificate has been issued.</p>
        <a href={repo+"FINAL_ROBUST_ASSURANCE_REPORT.md"}>Read the research report ↗</a>
      </section>
    </div>
  );
}
