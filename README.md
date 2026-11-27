# FinLens

**Read the fine print. Spot the costs.**

FinLens reviews English-language installment plans, short-term loans, subscriptions, and credit card offers. Paste the terms to see quoted details, a payment subtotal when supported by the text, risk flags, and questions to take back to the provider.

[简体中文](#简体中文)

[Desktop workspace](docs/screenshots/desktop-home.png) · [Desktop report](docs/screenshots/desktop-report.png) · [Mobile workspace](docs/screenshots/mobile-home.png) · [Mobile report](docs/screenshots/mobile-report.png)

## Run locally

Use Python 3.12 for the verified setup. From the repository root, create and activate a virtual environment, then run:

```shell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open the address Streamlit prints. Load an example or paste your terms, then select **Analyze offer**. The report opens with the price, the key condition and a question for the provider. Expand **Original offer** to verify the wording. **Edit offer** restores the text for a fresh analysis. **Download report** saves the report and the submitted text as JSON.

For model-assisted explanations, install [Ollama](https://ollama.com/) on the same host and pull the recommended model.

```shell
ollama pull gemma4:e4b
```

FinLens prefers that model and can use another installed local Gemma model. Rule checks still run if the model is unavailable or returns an unusable response. Select **Analysis settings → Use local Gemma** to switch to rules only.

## Costs and coverage

- FinLens accepts English-language text of up to 12,000 characters. The cost calculation recognizes a dollar payment and its term stated together, such as `$39.99 per month for 30 months`.
- The advertised payment subtotal multiplies that payment by the stated number of months. Fees, taxes, down payments, and later rate changes are excluded. Ask the provider for the full amount payable.
- Risk flags identify wording worth reviewing. The model can miss conditions or misunderstand them, so verify the final terms with the provider. FinLens provides general information only.

## Self-hosting

- Streamlit runs on the application host. In a shared deployment, browser inputs travel to that host. Serve it behind your HTTPS reverse proxy and existing access controls, and forward WebSocket upgrades. Keep the Streamlit port and Ollama’s `127.0.0.1:11434` endpoint private.
- To keep Ollama in local-only mode, start its server with `OLLAMA_NO_CLOUD=1`. Set that variable in the Ollama service environment. Configure the service to run as an unprivileged user.
- FinLens keeps offer and report state in the active Streamlit session. The app does not save submitted offers to a database. Configure your proxy and inference service to leave request bodies out of logs. Exported JSON includes the submitted offer.
- Check `/_stcore/health` for Streamlit availability. Run an example in the browser after deployment to verify application and model behavior.

Run the regression checks with `python -m unittest discover -s tests`.

## License

The FinLens source is distributed under the [MIT License](LICENSE). See the [Gemma 4 model documentation](https://gemma.ai/models/gemma-4/) and [Ollama license](https://github.com/ollama/ollama/blob/main/LICENSE) for the corresponding dependencies.

## 简体中文

FinLens 用于阅读英文分期、短期贷款、订阅和信用卡优惠条款。粘贴原文后，报告会整理条款摘录、可计算的付款小计、风险提示和需要向服务商确认的问题。

### 本地使用

建议使用已验证的 Python 3.12。在仓库根目录创建并激活虚拟环境，然后运行：

```shell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

载入示例或粘贴自己的条款，选择 **Analyze offer** 即可查看金额、关键条件和要向服务商确认的问题。展开 **Original offer** 可以核对原文。下载的 JSON 包含报告和本次提交的完整条款。若要启用模型解读，请在同一台主机启动 [Ollama](https://ollama.com/)，并执行 `ollama pull gemma4:e4b`。模型不可用时，应用会给出规则分析，并在报告里说明原因。

付款小计仅在原文同时明确写出美元月供和对应月数时计算，费用、税费、首付款和后续利率变化均未计入。请以服务商确认的应付总额为准。

### 自托管

多人使用时，提交内容会从浏览器发送到 FinLens 主机。请通过现有的 HTTPS 反向代理和鉴权接入，转发 WebSocket，并保持 Streamlit 和 Ollama 端口在私网。给 Ollama 服务设置 `OLLAMA_NO_CLOUD=1` 可启用本地模式。FinLens 在当前会话中保留条款和报告，请同时配置代理与推理服务不记录请求正文。

可通过 `/_stcore/health` 检查 Streamlit 服务是否可达，并在部署后用内置示例验证分析流程。
