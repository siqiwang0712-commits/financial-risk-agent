<img align="right" src="docs/assets/finrisk-guardian-logo.png" width="96" height="96" alt="FinRisk Guardian">

# FinRisk v0.6.0

**财务决策分析 · v0.6.0 预览分支**

FinRisk 从 SEC 年报中提取财务数据，比较现金流、盈利和偿债能力，列出风险成因、缓释因素及值得继续核查的原文证据。

[阅读苹果报告](frontend/public/examples/apple.pdf) · [十家企业样例](frontend/public/examples) · [v0.5 正式站](https://financial-risk-agent.vercel.app/) · [English](README.md)

## 如何使用

公开样例无需注册或密钥。账户服务启用后，使用用户名和密码注册，妥善保存恢复码。进入 **Analyze**，选择 OpenAI 或 DeepSeek，输入自己的 API Key 和公司名称、股票代码或 CIK。分析完成后，可在历史记录中下载 PDF、CSV、JSON 和证书。

当前托管预览可以阅读样例，个人账户仍需接通 PostgreSQL。详见[部署指南](docs/ONLINE.md)与[验收记录](V060_FINAL_PRODUCT_AUDIT.md)。

## 如何理解结果

模型阅读相关披露，Python 核验引文并计算指标和风险评分。报告分别呈现正常检查、异常信号、证据缺口与工作流授权。敏感性区间反映缺失信息可能带来的评分变化。分数未经违约概率校准。

[企业对照表](benchmarks/paired.csv) · [私有工作区](docs/WORKSPACE.md) · [研究索引](research/v050/README.md) · [参与开发](CONTRIBUTING.md) · [安全反馈](SECURITY.md)
