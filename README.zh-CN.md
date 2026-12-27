<img align="right" src="docs/assets/finrisk-guardian-logo.png" width="96" height="96" alt="FinRisk Guardian">

# FinRisk v0.5.1

[生产验证、203 家在线试跑与 26 家定向复核](research/annual_panel/EXTENSION.md) · [生产数据库与独立核验操作](docs/ANNUAL_ARCHITECTURE.md#hosted-validation)

[前瞻验证、真实补证试跑与 31 家企业复核](research/annual_panel/PROSPECTIVE.md) · [持久化与独立核验](docs/ANNUAL_ARCHITECTURE.md#prospective-recovery-operations)

[补证策略学习、53 家企业复核与 43 份年报对照](research/annual_panel/FOLLOWUP.md) · [在线学习与存储](docs/ANNUAL_ARCHITECTURE.md#learning-from-verified-recovery)

[130 家分歧企业逐家复核](research/annual_panel/REVIEW.md) · [双证据实验、自动补证与批量复核调度](docs/ANNUAL_ARCHITECTURE.md#joint-evidence-loss-and-follow-up)

[完整队列研究](research/annual_panel/SELECTION.md) · [复算与故障处理](docs/ANNUAL_ARCHITECTURE.md#verification-loss-and-offline-replay)

展开筛查结论，可查看单项财务证据失去核验时的复算结果。下载记录可离线验证，无需再次调用模型。首页研究区可切换排名模型与复核名额，查看全部 823 家留出企业的结局覆盖情况。

[候选版本变更与验证范围](RELEASE_NOTES_v0.5.1.md) · 线上站点及已保存样例可能仍使用之前的版本。

如果流动资产折减 5%，苹果还能覆盖流动负债吗？首页可直接模拟。输入公司后，可展开[六项核验](docs/ANNUAL_CHECKS.md)查阅原始金额和触发条件。缺少数据时，系统会在条件允许时给出足以判断的上下界，或算出改变结果所需的临界金额。

[查公司](https://financial-risk-agent.vercel.app/analyze) · [看样例](https://financial-risk-agent.vercel.app/examples) · [帮助](https://financial-risk-agent.vercel.app/help) · [English](README.md)

1. 在支持本版接口的站点输入公司名或股票代码，例如“苹果”或 AAPL。基础查询无需注册或模型密钥，默认查找最新的美元美国会计准则 10-K 年报。
2. 先看决定与优先复核项，展开提示即可看到计算依据和年报出处。可以切换截止日期，在本页对照最近四份报告。
3. 下载 PDF 阅读结论，下载 CSV 查看原始指标。分析 JSON 和证书在技术文件里。刷新或离开页面前请先下载。
4. 需要核对披露片段时，可选择使用自己的 OpenAI 或 DeepSeek 密钥，单独确认可能收费的请求。

**马上看样例**　[苹果的流动比率](frontend/public/examples/apple.pdf) · [家得宝的债务与速动比率](frontend/public/examples/home-depot.pdf)。[微软的证据敏感性](frontend/public/examples/microsoft.pdf) · [摩根大通的资金来源与准备金](frontend/public/examples/jpmorgan.pdf)。四份报告均由存档金额复算，未调用付费模型。

**6/6 表示六项都有答案，包含触发的警示。** 有充分证据的未触发项也进入复算。系统保留原有警示，逐项移除证据，检查结论能否保持稳定。行业位置使用排除本公司的历史分布。年报筛查通过不授权自动授信。[适用范围、复算方法与独立校准限制](docs/ANNUAL_CHECKS.md#annual-decision)。

## 先看结论，再核对证据

[系统架构](docs/ANNUAL_ARCHITECTURE.md) · [公开数据、验证与复现](research/annual_panel/README.md) · [同业样本和适用范围](docs/ANNUAL_CHECKS.md#reference-coverage)

| 未来十二个月财务恶化排序 | 公司数 | 基线 AUROC | 梯度提升树 AUROC |
| --- | ---: | ---: | ---: |
| 已用于开发的 E4-S 后期样本 | 248 | 原规则 0.5722 | 0.8464 |
| 新留出组中两者均有评分 | 236 | 原规则 0.6145 | 0.8595 |
| 新留出组中结果可确认 | 267 | 逻辑回归 0.8156 | 0.8674 |

823 家留出企业中，只有 267 家能确认结果。这部分企业的 AUROC 95% 自助法区间为 0.8224–0.9116，存在选择偏差。校准组只有 92 家有标签，E5 前瞻验证尚未完成。页面只显示相对历史排名，不输出违约概率。

报告将筛查结论、风险排序、行业位置和监管数据分开。行业数据覆盖八个 SIC 大类的 4,850 家企业，五类可用于适用性判断。批发、建筑与农业只展示分布。银行按控股公司匹配 2024、2025 年末 FR Y-9C 报表，可查看四项资本比率。

## 本地运行

准备 Python 3.11 或 3.12、Node.js 22 或 24 和 npm。以下命令适用于 POSIX 终端。

```sh
git clone -b v0.5.1 https://github.com/siqiwang0712-commits/financial-risk-agent.git
cd financial-risk-agent
python -m venv .venv
. .venv/bin/activate
python -m pip install -c requirements.lock -e .
npm ci --prefix frontend
python -m scripts.annual
```

打开 [本地页面](http://127.0.0.1:3000) 即可体验样例。要实时查询，启动前将环境变量 `FINRISK_SEC_USER_AGENT` 设置为应用名和真实的运维联系邮箱。无需数据库。详见[在线部署说明](docs/ONLINE.md)。

上传私有 PDF、持久保存报告或分派复核任务，请使用[私有工作区](docs/WORKSPACE.md)。公共站不接收私密文件。

<details>
<summary>研究方法、复现与贡献</summary>

## 两项证据同时出错会增加多少成本？

[双信号实验](https://financial-risk-agent.vercel.app/lab)中，每项读数都有 20% 的概率出错，查询费用分别为 1 和 2。要求覆盖一半案例，且已作判断的条件错误率不超过 10%。已知共同错误率为 4% 时，最低期望成本为 41/24。若同一策略必须适用于 0–4% 的整个区间，成本升至 41/22，增加约 9.09%。

```python
from finrisk.assurance.sdk import robust_pair

print(robust_pair(.2, 0, .04, .1, .5))  # expected fee, single-read mass, two-read mass
```

返回值依次为期望费用、只读一次的概率和读两次的概率。费用采用[理论模型](research/robust/THEORY.md)中的单位。把覆盖率提高到 70%，每种依赖关系都有各自可行的策略，却没有一个策略能同时满足全部要求。

在[历史开发实验](FINAL_ROBUST_ASSURANCE_REPORT.md)中，RACE 与名义规划各有 5/9 组在正覆盖率下同时满足风险和预算约束。风险上限设为 10% 时，RACE 在所有受测预算下的条件错误率均超过 20%。这些公司已参与开发，不能据此推断独立验证表现。

## 证据与授权

SEC 适配器标准化财务事实，规则提出判断。最终授权必须取得有效的 `AssuranceResult`。运行时采用启发式策略，风险指数未经概率校准，研究规划器没有授权权限。证书摘要用于核对内容，无法证明发行人身份。

[FinRiskBench](research/finriskbench/README.md)分开评价历史提取任务、人为植入的错误和预算受限的决策。[E5](research/e5/README.md)仍缺少经核实的 270 家历史公司排除名单。

## 复现与参与

执行 `python -m research.v050.core --check` 检查已保存的证据获取实验。使用 Node.js 22 或 24，依次运行 `cd frontend`、`npm ci` 和 `npm run dev` 启动网站。

[研究指南](research/v050/README.md) · [实验索引](research/EXPERIMENT_OVERVIEW.md) · [SDK](backend/finrisk/assurance/sdk.py) · [API](docs/API_REFERENCE.md) · [容器](docs/CONTAINER_RELEASE.md) · [迁移](research/v050/MIGRATION_GUIDE.md)

[参与贡献](CONTRIBUTING.md) · [安全报告](SECURITY.md) · [Apache 2.0](LICENSE) · [版本历史](CHANGELOG.md)

</details>

<details>
<summary>历史排名研究及统计审计</summary>

E4 的主要分析采用 674 个符合核验标准的结果。E4-S 使用 675 条观测。两者的排名指标均不能衡量 RACE 的授权错误率。


v0.4.1 新增可复现、仅用于研究的 `StrongTabularReference-v1`。在**设计已暴露**且标签
可得性具有选择性的 E4-S 开发子集（675 条观测 / 675 家公司、235 个事件和 440 个非事件）上，预先规定的流程机械选择了
`VO` + Histogram Gradient Boosting。其折外**回顾性开发** AUROC 为 **0.881789**，
PR-AUC 为 **0.828968**。这些不是独立验证估计。分数仍为 `UNCALIBRATED`，不能授权决策，
也没有接入生产评分路径。

可观测性诊断的 AUROC 分别为：财务值 `V` 0.872060、仅报告可观测性 `O` 0.835933、
显式组合 `VO` 0.881789，以及 154 条完整案例敏感性子集 `CC` 0.676736。CC 仅含 10 个
事件，因此只是小样本敏感性结果，不能与全队列估计直接比较。报告可得性在该历史队列中
携带回顾性预测信息，但这不是因果结论，也不是财务严重程度。详见
[规范结果](research/strong_tabular_reference/artifacts/canonical_results.json)、
[诊断报告](research/strong_tabular_reference/OBSERVABILITY_DIAGNOSTIC.md)和
[v0.4.1 发布说明](RELEASE_NOTES_v0.4.1.md)。

[完整历史结果与 E4-R 稳健性分析](README.md#research-results)

</details>
