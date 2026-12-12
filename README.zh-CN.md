<img align="right" src="docs/assets/finrisk-guardian-logo.png" width="96" height="96" alt="FinRisk Guardian">

# FinRisk v0.5.1

[候选版本变更与验证范围](RELEASE_NOTES_v0.5.1.md) · 线上站点及已保存样例可能仍使用之前的版本。

基于财报证据的企业财务分析与风险复核。

[在线分析](https://financial-risk-agent.vercel.app/analyze) · [完整样例](https://financial-risk-agent.vercel.app/examples) · [私有工作区](docs/WORKSPACE.md) · [研究索引](research/v050/README.md) · [English](README.md)

选择 OpenAI 或 DeepSeek，输入对应服务的 API Key 和股票代码（例如 AAPL），点击 **Analyze company**。系统读取 SEC 年报、比较两期数据并核对披露原文。无需注册或安装软件。离开页面前可下载 PDF 报告、指标 CSV、分析 JSON 和决策证书。

Apple 和 Home Depot 样例无需密钥，采用真实财报和确定性分析，未调用付费模型。Apple 经营现金流同比增长 30.2%，但流动比率仅为 1.02 倍。报告说明了为什么短期流动性仍值得复核。

[使用与部署](docs/ONLINE.md) · [v0.5 验收记录](V050_FINAL_PRODUCT_AUDIT.md) · [v0.5 更新说明](RELEASE_NOTES_v0.5.0.md)

## 在私有工作区分析企业

按照[工作区指南](docs/WORKSPACE.md)启动本地服务和 PostgreSQL。选择公司或上传可搜索的 PDF，确认报告期后点击 **Analyze**。可以提交复核问题，或下载管理报告 PDF、指标 CSV、分析记录 JSON 和决策证书。

管理员配置一枚 OpenAI 密钥即可启用适用的披露分析。员工使用个人登录口令，无需填写 API Key 或实体编号。[开发者接口](docs/API_REFERENCE.md)使用独立的 FinRisk 访问密钥。实时 SEC 查询还需要管理员提供联系信息。公开演示站不接收私有文件。

## 本地运行

在新的 Python 3.11 或 3.12 虚拟环境中执行以下命令。离线示例无需 API 密钥。

```sh
git clone -b preview/v0.5-statistical-assurance https://github.com/siqiwang0712-commits/financial-risk-agent.git
cd financial-risk-agent
python -m pip install -c requirements.lock ".[research]"
python examples/preview.py
```

示例会计算假设策略的错误率上界，比较查询顺序，并核验一份拒答证书。软件包版本号仍与稳定版一致。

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
