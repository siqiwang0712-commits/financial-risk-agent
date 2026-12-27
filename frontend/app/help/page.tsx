"use client";
import Link from "next/link";
import { useLanguage } from "../../components/Language";
export default function Help() {
  const { t } = useLanguage();
  const questions = [
    [
      t("我可以查哪些公司？", "Which companies can I review?"),
      t(
        "输入公司名、股票代码或 SEC 的 CIK 编号。系统读取以美元列报、采用美国会计准则的近期 10-K 年报。默认显示最近一期，可在报告中切换截止日期。部分海外发行人、季度报表和私有文件不在公开查询范围内。",
        "Enter a company name, ticker or SEC CIK. We look for recent US GAAP 10-K filings in USD. The latest period opens first. Change dates in the report. Quarterly reports, private uploads and some international issuers are outside this search.",
      ),
    ],
    [
      t("需要密钥吗？", "Do I need a key?"),
      t(
        "查财务数据、核对原始金额、下载文件都无需密钥。只有主动选择 AI 解读时，才会向所选服务发送年报片段及你的密钥，可能收费。每次提交后清空密钥，超时或取消后请先查账单。",
        "Basic reports, source checks and downloads need no key. Optional AI review sends excerpts and your key to your chosen provider for a potentially billable request. The key field clears on submission. Check usage before retrying after cancellation or timeout.",
      ),
    ],
    [
      t("为什么有单项结果，整体却仍要复核？", "Why can individual checks resolve while a decision is withheld?"),
      t(
        "每项只使用同一报告期、经过年报核对的美元金额。若所有合理取值都触发规则，就显示上界或下界。例如经营现金流为负时，即使资本支出未知，自由现金流也一定为负。单项未触发不代表公司安全。压力测试只改变流动资产，下载报告保留原始值。",
        "Each check uses matched USD amounts from the same period. A bound is shown only when every admissible value triggers a screen. Negative operating cash flow implies negative free cash flow even if capital spending is unknown. An individual result cannot clear a company. The stress test changes current assets only and never changes downloads.",
      ),
    ],
    [
      t("6/6 就能通过吗？","Does 6/6 guarantee a pass?"),
      t("6/6 表示六个问题都有答案，可能包含警示。系统同时检查其余规则、证据冲突、单项证据被移除后的稳定性和行业可比性。通过仅指本期年报筛查，不能自动授信。银行采用贷款、存款、收益及准备金指标，仍需另查监管报告。",
        "6/6 counts answered questions, including alerts. Other rules, conflicting facts, sensitivity to individual sources and peer coverage matter. A pass is limited to this filing. Bank diagnostics cover funding, earnings and allowances. Check regulatory disclosures separately."),
    ],
    [
      t("行业位置代表什么？","How are peers compared?"),
      t("参考组使用2022 年 7 月至 2025 年 6 月期间各企业最近一份非金融年报，按 SIC 大类分组并排除本公司。每项至少 10 家才展示。四项均达到 80 家才用于适用性判断。百分位是指标位置，不代表风险高低或违约概率。",
        "The development benchmark uses the latest eligible nonfinancial SEC filing per company from July 2022 through June 2025, grouped by broad SIC division and excluding this issuer. Display requires 10 observations. Applicability requires at least 80 per ratio. Percentiles describe values, not risk."),
    ],
    [
      t("风险排序和银行监管数据如何使用？","How are ranks and regulatory figures used?"),
      t("财务恶化排序基于非金融企业历史数据，P90 表示高于约九成训练记录，不能读成 90% 违约概率。银行单独匹配 2024、2025 年末的 FR Y-9C 控股公司数据。两者均不改变年报判断。",
        "P90 ranks above about 90% of historical training records. It cannot estimate default probability. Banks use matched 2024 and 2025 year-end FR Y-9C holding company data instead. Neither changes the screen."),
    ],
    [
      t("如何理解复核结论？", "How should I read the decision?"),
      t(
        "需人工复核表示先核对相关假设与证据。暂不判断表示证据不足。未触发规则也不能排除风险。筛查线是项目规则，不能解释成违约概率。金额单位为百万美元，利润率变化用百分点表示。",
        "REVIEW calls for human checks. ABSTAIN means evidence is insufficient. No triggered rule does not guarantee safety. Thresholds are screening rules and cannot estimate default probability. Amounts are USD millions. Margins change in percentage points.",
      ),
    ],
    [
      t("报告保存在哪里？", "Where is my report?"),
      t(
        "完整报告只保留在当前页面。服务端会记录公开申报的补证结果、相关公开财务数值、耗时和决策摘要，供策略评估和独立核验。补证记录不含查询词、密钥或报告正文。下载 PDF 阅读结论，下载 CSV 复算指标，技术文件包含分析 JSON 和核验证书。离开或重新加载页面前请先保存。公开站不接收私密文件。",
        "Full reports stay on this page. The service logs public filing references, relevant public amounts, recovery outcomes, latency and decision summaries for evaluation and independent review. The recovery journal excludes search terms, keys and report text. Save the PDF for reading and the CSV for calculations. Technical downloads include the analysis and certificate. Save before navigating away or reloading. The public site does not accept private files.",
      ),
    ],
  ];
  return (
    <div className="wrap" style={{ maxWidth: 740, paddingBlock: 48 }}>
      <h1>{t("使用帮助", "Using FinRisk")}</h1>
      {questions.map(([q, a]) => (
        <section key={q} style={{ marginBlock: 36 }}>
          <h3>{q}</h3>
          <p>{a}</p>
        </section>
      ))}
      <Link className="primary" href="/analyze">
        {t("查一家公司的年报", "Review a company")}
      </Link>
      　<Link href="/examples">{t("先看样例", "Explore examples")}</Link>
    </div>
  );
}
