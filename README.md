<p align="center">
  <a href="#zh-cn">
    <img alt="Chinese" src="https://img.shields.io/badge/LANGUAGE-%E4%B8%AD%E6%96%87-E74C3C?style=for-the-badge&logo=googletranslate&logoColor=white">
  </a>
  <a href="#english">
    <img alt="English" src="https://img.shields.io/badge/LANGUAGE-ENGLISH-2F80ED?style=for-the-badge&logo=googletranslate&logoColor=white">
  </a>
</p>

---

<a id="zh-cn"></a>

# 简体中文

<p>
  <strong>当前语言：</strong>中文 | <a href="#english">Switch to English</a>
</p>

![FinLens Demo App](docs/images/demo.png)

> 本 README 中的图片占位符默认从 `docs/images/` 目录读取，请将图片文件放到该目录下。

# FinLens — 在你承诺之前，看懂日常金融优惠

FinLens 是一个以本地优先（local-first）为核心的日常金融决策透明化助手。

它帮助用户在同意条款之前，读懂分期优惠、类似发薪日贷款（payday-style）的借贷文案、订阅续费条款和信用卡促销内容。与单一、笼统的摘要不同，FinLens 会输出结构化分析，清晰区分：

- 来自原文的已知事实
- 估算成本及其所基于的假设
- 缺失或不清晰的信息
- 带严重程度的风险标记
- 通俗易懂的总结
- 承诺前应执行的下一步核查
- 置信度与局限性

本项目构建于 **Kaggle Gemma 4 Good Hackathon**。

---

## 为什么要做这个项目

金融营销文案通常为了转化率优化，而不是为了信息清晰。最可能造成成本损失的细节，往往被拆散在大量细则中：

- 前期优惠 APR 在后续突然上升
- 费用隐藏在冗长密集的条款里
- 自动续费与取消流程存在阻力
- 展期/滚动（rollover）措辞可能导致债务陷阱

FinLens 将这些信息转化为一份实用的“承诺前核查清单”，让非专业用户也能理解并使用。

---

## 核心产品定位

**FinLens — 在你承诺之前，看懂日常金融优惠**

设计原则：

1. **先看清，再承诺**：明确哪些信息是已知、哪些存在不确定、哪些具有风险。
2. **本地优先隐私**：默认通过本地 Ollama 完成分析。
3. **确定性规则 + LLM 混合**：用正则提取和规则检查支撑模型推理。
4. **结果可执行**：每次分析都给出可直接用于咨询服务方的问题。

---

## 本次重构内容

![FinLens UI Overview](docs/images/ui-overview.png)

### 1) 更完善的 Streamlit 体验
- 更强的首屏展示（hero）与更清晰的视觉层级
- 优化侧边栏，展示运行健康状态、模型状态和引导式示例流程
- 结构化结果布局，独立分区展示：
  - 已知事实
  - 估算成本
  - 缺失/不清晰信息
  - 风险标记（含严重程度）
  - 通俗总结
  - 下一步核查
  - 置信度与局限性

### 2) 更新 Gemma + Ollama 集成（`llm/`）
- 默认模型设为 `gemma4:e4b`
- 当本地模型可用性不一致时自动回退到同家族模型
- 采用 JSON-first 提示并使用严格输出 schema
- 更安全的解析与标准化路径
- 更稳健的超时与离线降级行为

### 3) 面向 MCP 的工具化结构（`tools/` 与 `utils/`）
- 提取与风险模块输出更干净的结构化结果
- 确定性成本估算返回假设与局限性
- 增加轻量级本地术语检索层（`utils/glossary.py`）以提供术语感知上下文
- 改进弹性 JSON 解析（`utils/parsing.py`）

### 4) 更完善的示例流程
- 更贴近真实场景的示例，覆盖分期、payday-style、订阅和信用卡促销场景
- 侧边栏增加有帮助的说明，便于演示讲解

---

## 仓库结构

```text
app.py                    # Streamlit 界面与流程编排
llm/ollama_client.py      # Ollama 连接、提示构造、响应标准化
tools/extract.py          # 确定性条款提取
tools/costs.py            # 确定性成本估算
tools/risk.py             # 基于规则的风险检测
utils/parsing.py          # 从模型输出中进行稳健 JSON 提取/解析
utils/glossary.py         # 轻量级本地术语检索
assets/examples.py        # 演示用精选场景
requirements.txt
README.md
```

---

## 环境准备

### 前置条件
1. Python 3.9+
2. 已安装并运行 [Ollama](https://ollama.com/)
3. 已拉取本地 Gemma 模型（推荐）：
   ```bash
   ollama pull gemma4:e4b
   ```

若本地不可用 `gemma4:e4b`，应用会尝试回退到 Gemma 家族的其他模型。

### 安装与运行
```bash
pip install -r requirements.txt
streamlit run app.py
```

随后打开 Streamlit 输出的本地地址即可。

---

## 分析如何工作

![Architecture](docs/images/architecture.png)

### 第 1 步 — 确定性信息提取
`tools/extract.py` 识别：
- 金额
- 百分比利率及 APR 上下文标签
- 时长
- 类费用指示项

### 第 2 步 — 确定性成本基线
`tools/costs.py` 在信号充分时计算保守的成本基线估算，并明确给出假设与局限。

### 第 3 步 — 确定性风险规则检查
`tools/risk.py` 检查常见风险模式：
- 前期优惠利率“断崖”
- 过高 APR
- 自动续费陷阱
- 展期/债务陷阱措辞
- 费用/罚金与紧迫性话术

### 第 4 步 — Gemma 结构化分析
`llm/ollama_client.py` 将原始文本与确定性上下文发送到本地 Ollama，并请求按 FinLens schema 输出严格 JSON。

### 第 5 步 — 安全标准化与界面渲染
响应会被校验、标准化，并以分区结果卡片形式渲染。若模型超时或失败，FinLens 会优雅降级为确定性兜底输出。

---

## 输出 schema（高层）

![Output Schema](docs/images/output-schema.png)

FinLens 返回的结构化对象包含：

- `offer_type`
- `known_facts[]`
- `estimated_costs[]`
- `missing_or_unclear[]`
- `risk_flags[]`
- `plain_language_summary`
- `next_checks[]`
- `confidence_and_limitations`

这使应用更容易与未来 MCP 工具和下游工作流集成。

---

## Hackathon 演示流程

![Hackathon Demo Flow](docs/images/demo-flow.png)

1. 打开应用并在侧边栏选择一个示例。
2. 点击 **Analyze offer**。
3. 按以下顺序向评委讲解：
   - 通俗总结
   - 已知事实 vs 缺失/不清晰
   - 估算成本 + 假设
   - 按严重程度排序的风险标记
   - 下一步核查与置信度局限
4. 切换到另一个示例并重复，以展示覆盖广度。

---

## 隐私与安全

- 本地优先：核心分析不依赖外部金融 API
- 输出仅用于信息参考，不构成法律或金融建议
- 用户在做出承诺前应向服务提供方核实最终条款

---

## 故障排查

- **Ollama 离线**：启动 Ollama 后刷新应用
- **模型未找到**：执行 `ollama pull gemma4:e4b`
- **响应慢/超时**：应用会展示确定性兜底结果并继续可用
- **估算不清晰**：原文可能缺少还款周期或期限；请将“缺失/不清晰”分区作为后续核查清单

---

## 当前状态

该仓库现已成为一个经过打磨的、本地优先的 Hackathon 版本，聚焦于实用消费者保护与可解释决策支持。

---

<a id="english"></a>

# English

<p>
  <strong>Current Language:</strong> English | <a href="#zh-cn">切换到中文</a>
</p>

![FinLens Demo App](docs/images/demo.png)

> Image placeholders in this README assume files are placed in `docs/images/`.

# FinLens — Understand Everyday Financial Offers Before You Commit

FinLens is a local-first transparency assistant for everyday financial decisions.

It helps people decode installment offers, payday-style loan messages, subscription renewals, and credit card promos before they agree to terms. Instead of a single generic summary, FinLens produces a structured analysis that clearly separates:

- Known facts from the source text
- Estimated costs and what assumptions were used
- Missing or unclear details
- Risk flags with severity
- Plain-language summary
- Next checks to run before committing
- Confidence and limitations

Built for the **Kaggle Gemma 4 Good Hackathon**.

---

## Why this exists

Financial marketing copy is optimized for conversion, not clarity. The most costly details are often fragmented across fine print:

- temporary intro APRs that later jump
- fees buried in dense conditions
- auto-renewal and cancellation friction
- rollover language that can drive debt traps

FinLens turns that into a practical pre-commit checklist that is understandable for non-experts.

---

## Core product positioning

**FinLens — Understand Everyday Financial Offers Before You Commit**

Design principles:

1. **Clarity before commitment**: highlight what is known, uncertain, and risky.
2. **Local-first privacy**: analysis runs against local Ollama by default.
3. **Deterministic + LLM hybrid**: regex extraction and rule-based checks support model reasoning.
4. **Actionable outputs**: every run ends with concrete questions to ask providers.

---

## What’s in this revamp

![FinLens UI Overview](docs/images/ui-overview.png)

### 1) Polished Streamlit experience
- Strong hero section and clearer visual hierarchy
- Improved sidebar with runtime health, model status, and guided example flows
- Structured results layout with dedicated sections for:
  - known facts
  - estimated costs
  - missing/unclear information
  - risk flags (severity-aware)
  - plain-language summary
  - next checks
  - confidence and limitations

### 2) Updated Gemma + Ollama integration (`llm/`)
- Default model set to `gemma4:e4b`
- Automatic fallback model resolution when local model availability differs
- Robust JSON-first prompting with a strict output schema
- Safer parsing and normalization path
- Graceful timeout and offline fallback behavior

### 3) MCP-ready tooling shape (`tools/` and `utils/`)
- Cleaner structured outputs from extraction and risk modules
- Deterministic cost estimation returns assumptions and limitations
- Lightweight local glossary retrieval layer (`utils/glossary.py`) for term-aware context
- Improved resilient JSON parsing (`utils/parsing.py`)

### 4) Better example flows
- More realistic examples covering installment, payday-style, subscription, and card-promo scenarios
- Helpful descriptions in sidebar to guide demo walkthroughs

---

## Repository structure

```text
app.py                    # Streamlit UI + orchestration
llm/ollama_client.py      # Ollama connectivity, prompting, response normalization
tools/extract.py          # Deterministic term extraction
tools/costs.py            # Deterministic cost estimation
tools/risk.py             # Rule-based risk detection
utils/parsing.py          # Robust JSON extraction/parsing from model output
utils/glossary.py         # Lightweight local glossary retrieval
assets/examples.py        # Curated demo scenarios
requirements.txt
README.md
```

---

## Setup

### Prerequisites
1. Python 3.9+
2. [Ollama](https://ollama.com/) installed and running
3. Local Gemma model pulled (preferred):
   ```bash
   ollama pull gemma4:e4b
   ```

If `gemma4:e4b` is unavailable locally, the app will attempt a Gemma-family fallback model.

### Install and run
```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the local URL printed by Streamlit.

---

## How analysis works

![Architecture](docs/images/architecture.png)

### Step 1 — Deterministic extraction
`tools/extract.py` identifies:
- currency amounts
- percentage rates and APR context labels
- durations
- fee-like indicators

### Step 2 — Deterministic cost baseline
`tools/costs.py` computes a conservative baseline estimate when enough signals exist, and explicitly reports assumptions + limitations.

### Step 3 — Deterministic risk rules
`tools/risk.py` checks for common risk patterns:
- intro-rate cliffs
- very high APRs
- auto-renewal traps
- rollover/debt-trap language
- fees/penalties and urgency framing

### Step 4 — Gemma structured analysis
`llm/ollama_client.py` sends source text + deterministic context to local Ollama and asks for strict JSON in the FinLens schema.

### Step 5 — Safe normalization and UI rendering
Responses are validated, normalized, and rendered in sectioned result cards. If the model times out or fails, FinLens degrades gracefully to deterministic fallback output.

---

## Output schema (high level)

![Output Schema](docs/images/output-schema.png)

FinLens returns a structured object with:

- `offer_type`
- `known_facts[]`
- `estimated_costs[]`
- `missing_or_unclear[]`
- `risk_flags[]`
- `plain_language_summary`
- `next_checks[]`
- `confidence_and_limitations`

This makes the app easier to integrate with future MCP tools and downstream workflows.

---

## Hackathon demo flow

![Hackathon Demo Flow](docs/images/demo-flow.png)

1. Open app and select an example from the sidebar.
2. Click **Analyze offer**.
3. Walk judges through sections in this order:
   - Plain-language summary
   - Known facts vs Missing/Unclear
   - Estimated costs + assumptions
   - Risk flags by severity
   - Next checks and confidence limitations
4. Switch to another example and repeat to show coverage breadth.

---

## Privacy & safety

- Local-first: no external financial API required for core analysis
- Output is informational, not legal/financial advice
- Users should verify final terms directly with providers before committing

---

## Troubleshooting

- **Ollama offline**: start Ollama and refresh app
- **Model not found**: run `ollama pull gemma4:e4b`
- **Slow/timeout response**: app will show deterministic fallback and continue functioning
- **Unclear estimate**: offer text may omit payment schedule or duration; use “missing/unclear” section as follow-up checklist

---

## Current status

This repository is now a polished, local-first hackathon build centered on practical consumer protection and explainable decision support.

---
