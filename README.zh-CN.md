<img align="right" src="docs/assets/finrisk-guardian-logo.png" width="96" height="96" alt="FinRisk Guardian">

# FinRisk v0.6.0

**财务决策分析 · v0.6.0 预览分支**

FinRisk 从 SEC 年报、近期季报和部分重大事项公告中提取证据，比较现金流、盈利和偿债能力，列出风险成因、缓释因素及值得继续核查的原文证据。

[阅读苹果报告](frontend/public/examples/apple.pdf) · [13 份公开样例](frontend/public/examples) · [v0.5 正式站](https://financial-risk-agent.vercel.app/) · [English](README.md)

## 如何使用

公开样例无需注册或密钥。账户服务启用后，使用用户名和密码注册，妥善保存恢复码。进入 **Analyze**，选择 OpenAI 或 DeepSeek，输入自己的 API Key 和公司名称、股票代码或 CIK。分析完成后，可在历史记录中下载 PDF、CSV、JSON 和证书。

当前托管预览可以阅读样例，个人账户仍需接通 PostgreSQL。详见[部署指南](docs/ONLINE.md)与[验收记录](V060_FINAL_PRODUCT_AUDIT.md)。

参照[自托管指南](docs/SELF_HOST.md)可部署网站、Python 网关、PostgreSQL 和 HTTPS。[财务回放](benchmarks/README.md)中 109 家企业均得到暂定评级。考虑所有未解决的重大风险情形后，原有 10 份样例的评级均不稳定。

## 如何理解结果

模型阅读相关披露，Python 核验引文并计算指标和风险评分。报告分别呈现正常检查、异常信号、证据缺口与工作流授权。敏感性区间反映缺失信息可能带来的评分变化。分数未经违约概率校准。

[企业对照表](benchmarks/paired.csv) · [私有工作区](docs/WORKSPACE.md) · [研究索引](research/v050/README.md) · [参与开发](CONTRIBUTING.md) · [安全反馈](SECURITY.md)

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
