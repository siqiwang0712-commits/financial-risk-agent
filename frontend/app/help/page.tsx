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
      t("如何理解复核结论？", "How should I read the decision?"),
      t(
        "需人工复核表示先核对相关假设与证据。暂不判断表示证据不足。未触发规则也不能排除风险。筛查线是项目规则，不能解释成违约概率。金额单位为百万美元，利润率变化用百分点表示。",
        "REVIEW calls for human checks. ABSTAIN means evidence is insufficient. No triggered rule does not guarantee safety. Thresholds are screening rules and cannot estimate default probability. Amounts are USD millions. Margins change in percentage points.",
      ),
    ],
    [
      t("报告保存在哪里？", "Where is my report?"),
      t(
        "实时报告只保留在当前页面。下载 PDF 阅读结论，下载 CSV 复算指标，技术文件包含分析 JSON 和核验证书。离开或重新加载页面前请先保存。公开站不接收私密文件。",
        "Live reports stay in the current page. Save the PDF for reading and the CSV for calculations. Technical downloads include the analysis and certificate. Save before navigating away or reloading. The public site does not accept private files.",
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
