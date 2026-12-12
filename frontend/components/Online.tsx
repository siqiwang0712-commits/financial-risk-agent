"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { readAnnual, type AnnualReport as Report } from "../lib/annual.mjs";
import { CompanySearch } from "./CompanySearch";
import { release } from "../lib/project";
import { useLanguage } from "./Language";
import { Recent } from "./AnnualEvidence";
import { AnnualReport, type Saved } from "./AnnualReport";
import "./online.css";

const stages: Record<string, string> = {
  Connecting: "正在连接",
  "Retrieving financial statements": "正在读取 SEC 年报",
  "Normalizing financial facts": "正在核对科目和报告期",
  "Calculating financial indicators": "正在计算财务指标",
  "Reviewing company disclosures": "正在解读披露片段",
  "Checking supporting evidence": "正在核对证据",
  "Preparing the report": "正在生成报告",
};
const help: Record<string, string> = {
  "Company name is ambiguous or unknown. Supply an exact ticker or CIK.":
    "公司名称有重名或未找到，请选择候选公司或输入准确代码。",
  "No matching annual filing. Quarterly and annual figures cannot be combined.":
    "没有匹配的美国 10-K 年报，请检查公司或报告期。",
  "No compatible USD facts in the selected annual filing.":
    "未找到可用的美元财务数据，请检查年报的披露口径。",
  "Check the key, company and period.": "请检查公司、报告期和所选服务的密钥。",
  "Check the company name or ticker.": "请检查公司名称或股票代码。",
  "Filing changed or unavailable. Refresh the basic report first.":
    "年报已变更或无法获取，请先重新查询基础报告。",
  "Busy. Try again in one minute.": "查询较多，请一分钟后重试。",
  "Review timed out.": "读取超时，请稍后重试。",
  "Unable to complete the SEC review. Check availability before retrying.":
    "暂时无法读取 SEC 年报，请检查代码或稍后重试。",
};

type RequestBody = {
  company: string;
  year: number | null;
  provider?: string;
  key?: string;
  snapshot?: string;
};
function OptionalAI({
  r,
  busy,
  send,
}: {
  r: Report;
  busy: boolean;
  send: (body: RequestBody) => void;
}) {
  const { t } = useLanguage(),
    key = useRef<HTMLInputElement>(null);
  const [provider, set] = useState("openai");
  const clear = () => {
    if (key.current) key.current.value = "";
  };
  useEffect(() => {
    window.addEventListener("pagehide", clear);
    return () => window.removeEventListener("pagehide", clear);
  }, []);
  useEffect(() => {
    if (busy) clear();
  }, [busy]);
  const f = r.filing;
  if (!f.snapshot || f.text_unavailable) return null;
  return (
    <details
      className="optional"
      onToggle={(e) => {
        if (!e.currentTarget.open) clear();
      }}
    >
      <summary>{t("可选 AI 披露解读", "Optional AI review")}</summary>
      <form
        autoComplete="off"
        onSubmit={(e) => {
          e.preventDefault();
          if (busy || !key.current) return;
          const value = key.current.value.trim();
          clear();
          send({
            company: f.cik,
            year: Number(f.period.slice(0, 4)),
            provider,
            key: value,
            snapshot: f.snapshot,
          });
        }}
      >
        <small>
          {t(
            "只发送本期年报片段和密钥至所选服务。每次可能收费，提交后清空密钥。",
            "Your provider receives excerpts from this filing and your key. Each request may cost money. The key clears on submission.",
          )}
        </small>
        <label>
          {t("服务商", "Provider")}
          <select
            value={provider}
            disabled={busy}
            onChange={(e) => {
              clear();
              set(e.target.value);
            }}
          >
            <option value="openai">OpenAI</option>
            <option value="deepseek">DeepSeek</option>
          </select>
        </label>
        <label>
          API Key
          <input
            ref={key}
            disabled={busy}
            minLength={23}
            maxLength={303}
            type="password"
            autoComplete="off"
            required
          />
        </label>
        <button disabled={busy}>
          {t("确认并解读，可能收费", "Confirm billable review")}
        </button>
      </form>
    </details>
  );
}

function ExampleLinks({ selected }: { selected?: string }) {
  const { t } = useLanguage();
  return (
    <div className="inline sampleLinks">
      <Link
        aria-current={selected === "apple" ? "page" : undefined}
        href="/examples?company=apple"
      >
        {t("苹果", "Apple")} · AAPL
      </Link>
      <Link
        aria-current={selected === "home-depot" ? "page" : undefined}
        href="/examples?company=home-depot"
      >
        {t("家得宝", "Home Depot")} · HD
      </Link>
    </div>
  );
}

function Examples() {
  const params = useSearchParams(),
    slug = params.get("company") === "home-depot" ? "home-depot" : "apple",
    item = params.get("focus");
  const [saved, save] = useState<Saved>(),
    [error, fail] = useState(false),
    [attempt, retry] = useState(0);
  const { t } = useLanguage();
  useEffect(() => {
    const ctl = new AbortController();
    fail(false);
    fetch("/examples/" + slug + ".json", {
      signal: AbortSignal.any([ctl.signal, AbortSignal.timeout(12000)]),
    })
      .then((res) => res.json())
      .then((report) => {
        if (!report.brief) throw new Error();
        if (!ctl.signal.aborted) save({ report, files: {}, sample: slug });
      })
      .catch(() => {
        if (!ctl.signal.aborted) fail(true);
      });
    return () => ctl.abort();
  }, [slug, attempt]);
  useEffect(() => {
    if (!saved || saved.sample !== slug || !item) return;
    const el = document.getElementById("finding-" + item);
    if (el instanceof HTMLDetailsElement) {
      el.open = true;
      el.querySelector("summary")?.focus();
      el.scrollIntoView({ block: "start" });
    }
  }, [saved, item, slug]);
  return (
    <div className="wrap online">
      <div className="sampleBar">
        <h1>{t("年报样例", "Sample reports")}</h1>
        <ExampleLinks selected={slug} />
        <Link href="/analyze">
          {t("查其他公司", "Analyze another company")} →
        </Link>
      </div>
      {error ? (
        <div role="alert">
          {t("样例加载失败。", "Could not load the sample.")}{" "}
          <button onClick={() => retry(attempt + 1)}>
            {t("重试", "Retry")}
          </button>
        </div>
      ) : saved?.sample !== slug ? (
        <p role="status">{t("正在打开样例…", "Loading sample…")}</p>
      ) : (
        <AnnualReport saved={saved} />
      )}
    </div>
  );
}

type State = "checking" | "ready" | "version" | "offline" | "config";
type Featured = {
  date: string;
  priorDate: string;
  ratio: string;
  growth: string;
  current: number;
  prior: number;
};
function Live({ featured: a }: { featured: Featured }) {
  const { zh, t } = useLanguage();
  const [service, setService] = useState<State>("checking"),
    [attempt, retry] = useState(0);
  const [stage, setStage] = useState(""),
    [error, fail] = useState(""),
    [recent, setRecent] = useState<Saved[]>([]);
  const [saved, ...history] = recent;
  const basic = history.find(
    (x) =>
      x.report.filing.model === "disabled" &&
      x.report.filing.snapshot === saved.report.filing.snapshot,
  );
  function openReport(next: Saved) {
    // Bounded, per-page history. Never store request bodies or credentials.
    setRecent((prev) =>
      [next, ...prev.filter((x) => x.report.id !== next.report.id)].slice(0, 4),
    );
    fail("");
  }
  const active = useRef<AbortController | null>(null);
  const ready = service === "ready",
    busy = !!stage;
  const alert = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const ctl = new AbortController();
    setService("checking");
    fetch("/api/online", {
      cache: "no-store",
      signal: AbortSignal.any([ctl.signal, AbortSignal.timeout(9000)]),
    })
      .then((res) => {
        if (!res.ok) throw new Error();
        return res.json();
      })
      .then((data) => {
        if (!ctl.signal.aborted)
          setService(
            !data.basic || "v" + data.runtime !== release
              ? "version"
              : !data.ready
                ? "config"
                : location.protocol === "https:" ||
                    ["127.0.0.1", "localhost"].includes(location.hostname)
                  ? "ready"
                  : "offline",
          );
      })
      .catch(() => {
        if (!ctl.signal.aborted) setService("offline");
      });
    return () => ctl.abort();
  }, [attempt]);
  useEffect(() => {
    function stop() {
      active.current?.abort();
    }
    window.addEventListener("pagehide", stop);
    return () => {
      stop();
      window.removeEventListener("pagehide", stop);
    };
  }, []);
  useEffect(() => {
    const target = error
      ? alert.current
      : saved
        ? document.getElementById("result-title")
        : null;
    if (target && !busy) {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "start" });
    }
  }, [error, saved, busy]);
  async function send(body: RequestBody) {
    if (!ready || active.current) return;
    const ctl = new AbortController();
    active.current = ctl;
    const paid = !!body.provider;
    if (paid)
      document.querySelector(".compact")?.scrollIntoView({ block: "start" });
    setStage("Connecting");
    fail("");
    try {
      const signal = AbortSignal.any([ctl.signal, AbortSignal.timeout(175000)]);
      const res = await fetch("/api/online", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID(),
        },
        credentials: "same-origin",
        redirect: "error",
        cache: "no-store",
        signal,
        body: JSON.stringify(body),
      });
      const result = res.ok
        ? await readAnnual<Report>(res.body, setStage)
        : { error: String((await res.json()).error) };
      signal.throwIfAborted();
      if ("error" in result) {
        fail(
          zh
            ? help[result.error] ||
                t("查询未完成，请检查公司或稍后重试。", "Request failed.")
            : result.error,
        );
        return;
      }
      if (
        !result.report.brief ||
        (paid && body.snapshot !== result.report.filing.snapshot)
      )
        throw new Error();
      openReport(result);
    } catch {
      fail(
        ctl.signal.aborted
          ? t("本次查询已取消。", "Review cancelled.")
          : t(
              "连接中断或报告不完整，请重试。",
              "Connection interrupted or report incomplete. Retry when ready.",
            ),
      );
    } finally {
      if (paid)
        fail((old) =>
          old
            ? old +
              " " +
              t(
                "再次提交前请核对服务商用量。",
                "Check provider usage before retrying.",
              )
            : "",
        );
      setStage("");
      active.current = null;
    }
  }
  const r = saved?.report,
    f = r?.filing;
  const message = {
    checking: t("正在检查查询服务…", "Checking availability…"),
    ready: "",
    offline: t(
      "暂时无法连接查询服务，可直接查看存档样例。",
      "Live service unavailable. Explore an archived sample.",
    ),
    config: t(
      "服务尚未配置 SEC 联系信息，样例可正常使用。",
      "SEC access is not configured. Samples are available.",
    ),
    version: t(
      "网页和查询服务版本不匹配，请稍后重试。",
      "The website and review service versions differ.",
    ),
  }[service];
  const search = (
    <>
      {!ready && (
        <div className="service" role="status">
          {message}{" "}
          {service !== "checking" && (
            <button onClick={() => retry(attempt + 1)}>
              {t("重试", "Retry")}
            </button>
          )}
        </div>
      )}
      <CompanySearch
        ready={ready}
        busy={busy}
        run={(company) => send({ company, year: null })}
      />
      <div className="progress" role="status">
        {stage ? (
          zh ? (
            stages[stage] || stage
          ) : (
            stage
          )
        ) : saved && !error ? (
          <span className="sr">
            {t("已生成报告", "Report ready")} · {r?.assessment.company} ·{" "}
            {f?.period}
          </span>
        ) : null}
        {busy && (
          <button onClick={() => active.current?.abort()}>
            {t("取消", "Cancel")}
          </button>
        )}
      </div>
      {error && (
        <div ref={alert} role="alert" tabIndex={-1}>
          {error}{" "}
          {saved &&
            t(
              "下方仍为上次成功的报告。",
              "Your previous report is still available below.",
            )}
        </div>
      )}
    </>
  );
  return (
    <div className="wrap online">
      {saved && r && f ? (
        <>
          <div className="compact">{search}</div>
          {basic && (
            <button
              className="restore"
              disabled={busy}
              onClick={() => {
                openReport(basic);
              }}
            >
              {t("返回本期基础报告", "Return to the basic report")}
            </button>
          )}
          <AnnualReport
            saved={saved}
            key={r.id}
            recent={
              history.length > 0 ? (
                <Recent
                  current={saved}
                  history={history}
                  open={openReport}
                  clear={() => setRecent([saved])}
                  busy={busy}
                />
              ) : null
            }
            period={
              f.available_periods &&
              f.available_periods.length > 1 && (
                <label className="period">
                  {t("切换截止日期", "Period end")}
                  <select
                    disabled={busy}
                    value={f.period}
                    onChange={(e) =>
                      send({
                        company: f.cik,
                        year: Number(e.target.value.slice(0, 4)),
                      })
                    }
                  >
                    {f.available_periods.map((date) => (
                      <option key={date}>{date}</option>
                    ))}
                  </select>
                </label>
              )
            }
          >
            <OptionalAI key={r.id} r={r} busy={busy} send={send} />
          </AnnualReport>
        </>
      ) : (
        <div className="start">
          <div className="introSearch">
            <div className="eyebrow">
              {t("SEC 公开年报", "SEC annual filings")}
            </div>
            <h1>
              {t("读懂一家公司的年报", "Understand a company’s annual report")}
            </h1>
            <p>
              {t(
                "对比两年财务数据，找出值得复核的问题，直接核对年报原文。",
                "Compare two years, spot risks and trace each figure back to the filing.",
              )}
            </p>
            {search}
            <p className="fine">
              {t(
                "免注册、免密钥 · 最新 10-K · 美元 / US GAAP",
                "No account or API key · Latest 10-K · US GAAP · USD",
              )}
            </p>
            <div className="try">
              <b>{t("先看完整样例", "Explore a saved report")}</b>
              <ExampleLinks />
            </div>
          </div>
          <aside className="spotlight">
            <div className="spotTop">
              <b>Apple Inc.</b>
              <span>AAPL · 10-K</span>
            </div>
            <h2>
              {t(
                "经营现金流涨了 " + a.growth + "%，短期资金还紧吗？",
                "Cash flow rose " +
                  a.growth +
                  "%. Is there room to pay the bills?",
              )}
            </h2>
            <small>
              {t("经营现金流，十亿美元", "Operating cash flow, USD billions")}
            </small>
            <div className="bars">
              {[
                [a.priorDate.slice(0, 4), a.prior.toFixed(2)],
                [a.date.slice(0, 4), a.current.toFixed(2)],
              ].map(([year, num]) => (
                <div key={year}>
                  <span>{year}</span>
                  <span>
                    <i
                      style={{
                        width:
                          (Number(num) / Math.max(a.prior, a.current)) * 100 +
                          "%",
                      }}
                    />
                  </span>
                  <b>{num}</b>
                </div>
              ))}
            </div>
            <p>
              {t(
                "截至 " +
                  a.date +
                  "，每 1 美元流动负债对应约 " +
                  a.ratio +
                  " 美元流动资产。",
                "On " +
                  a.date +
                  ", Apple held $" +
                  a.ratio +
                  " in current assets for every $1 of current liabilities.",
              )}
            </p>
            <Link href="/examples?company=apple&focus=LIQ_002">
              {t("核对苹果的流动比率", "Inspect Apple’s liquidity")} →
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}
export function Online(props: { sample: true } | { featured: Featured }) {
  return "sample" in props ? <Examples /> : <Live featured={props.featured} />;
}
