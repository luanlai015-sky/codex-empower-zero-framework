# Codex Empower Zero Framework · V3.0

[English](#english) · [简体中文](#简体中文) · [日本語](#日本語)

An independent, MIT-licensed community project for building and reviewing portable, text-only AI agent packages. Not affiliated with or endorsed by OpenAI.

## English

**From an idea to a reviewable agent package, not just a prompt.**

V3.0 retains the original agent blueprint, idea expansion, prompt generation, multilingual interface, interactive preview, A/B model comparison and ZIP export. It adds executable text assertions, an offline integrity verifier and explicit human review/approval records.

- **Design:** generate a validated blueprint, system prompt, AGENTS.md and editable JSON test contract with a compatible model.
- **Test:** run the contract against the requested model and endpoint. Exact/contains/not-contains assertions are computed in Python. Failed or missing responses produce HOLD, not a guessed score.
- **Review and approve:** a reviewer examines the actual prompt, tests and outputs; a separate owner label records approval for the exact package and report.
- **Export:** download a draft or a locally approved ZIP, with a SHA-256 manifest and portable verifier. Drafts are useful for inspection but the bundled text runner refuses to start until the gate passes.

### Quickstart (Python 3.10+)

Download the source from [Releases](https://github.com/luanlai015-sky/codex-empower-zero-framework/releases), extract it, and open a terminal in the project directory.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Windows users may double-click `一键启动_Windows.bat`. On macOS/Linux run `bash Start_Mac_Linux.command`. These local launchers also enable optional compatible API endpoints.

1. Click **Load synthetic demo** to inspect a sample without an API key or model calls. No tests or approvals are fabricated.
2. For a new package, enter your own authorized API key and select/import a supported model. Generate an agent or use the sample.
3. In **Tests / Gate**, inspect and optionally edit the JSON contract; apply changes and run the tests. Model requests may incur charges.
4. Have a real reviewer examine the results, then record review and owner approval. HOLD remains HOLD until all required checks pass.
5. Export the ZIP. Unzip your own reviewed package into a clean directory.

### Run your approved package

The package is portable. Install its included requirements, set `OPENAI_API_KEY` in your environment, and, if the package was tested against a compatible endpoint, set the same `OPENAI_BASE_URL`.

```bash
python -m pip install -r requirements.txt
python governance.py verify .
python starter_openai.py
```

Use the trusted verifier from this repository when checking untrusted packages; do not execute code from unknown ZIPs. The bundled runner is a text-only API client, not an autonomous tool executor.

### Package contents

| File | Purpose |
| --- | --- |
| system_prompt.md, AGENTS.md | Model instructions (not permission enforcement) |
| agent_config.json | Agent blueprint |
| contract.json, test_cases.md | Executable text assertions and human-readable view |
| runtime_config.json | Requested model and endpoint digest |
| starter_openai.py, governance.py, requirements.txt | Text runner and offline verifier |
| manifest.json | SHA-256 and byte length for each payload file |
| test_report.json | Test outputs, deterministic results and verdict, when run |
| review.json, approval.json | Human attestations, when recorded |

### Safety and hosting

The default application only sends requests to the official OpenAI API endpoint. Other compatible endpoints require explicit local opt-in (`CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT=1`); never enable that option on an untrusted public/shared host. Use HTTPS except for trusted local loopback HTTP. The host and provider receive your API key and inputs. Use local execution for sensitive work, and never include secrets in prompts, test cases or review notes. Test outputs are included in exported evidence.

Local SHA-256 checks detect accidental changes and stale approvals; they are **not signatures or authenticated provenance**. Reviewer and owner labels are self-declared, not proof of independent identities. Text assertions are limited behavior checks, not safety certification, authorization for external actions, or proof of correct model identity. An approved package applies to selected tests and the requested runtime only. A model can still behave differently on future inputs. The interactive preview and A/B comparison are for evaluation only.

### Development

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The suite uses synthetic data, a loopback HTTP fixture and Streamlit AppTest; it does not require a real API key or paid requests. CI runs the tests on Python 3.10 and 3.12. See [CHANGELOG.md](CHANGELOG.md), [governance design](docs/governance.md), [SECURITY.md](SECURITY.md) and [LICENSE](LICENSE).

---

## 简体中文

**从自然语言需求，生成能够测试、审核和导出的智能体工程包。**

V3.0 在旧版的蓝图生成、需求扩写、提示词、在线试聊、双模型对比、多语言及 ZIP 导出基础上，新增真实执行的文本断言、SHA256 完整性校验、人工审核和明确授权。模型自评仅供参考；自评失败时不再给出虚假分数。

### 本地启动

安装 Python 3.10 或更新版本，从 Releases 下载源码并解压。Windows 可双击 `一键启动_Windows.bat`；macOS/Linux 可运行 `bash Start_Mac_Linux.command`。也可按照英文 Quickstart 手动创建虚拟环境。

- 点击「加载示例」可不使用 API Key 体验草稿工程包；不会生成虚假的测试通过记录。
- 输入自己的合法 API Key，生成或选择示例，审查并应用测试合同。
- 在「测试 / Gate」执行实际模型测试；不满足断言、报错或证据不完整时保持 HOLD。
- 由真实审核人员查看提示词、用例和输出，记录审核。再由 Owner 明确授权当前固定包。
- 导出 ZIP，解压后执行 `python governance.py verify .`；通过后，配置环境变量 `OPENAI_API_KEY`，运行 `python starter_openai.py`。第三方 API 还需要与测试时一致的 `OPENAI_BASE_URL`。

默认仅使用官方 API 地址。第三方地址仅在可信本地环境显式开启；不要在不可信托管站点输入密钥、机密需求或真实业务数据。导出包包含测试输入和输出，分享前请检查。

本项目不提供权限隔离、安全认证、密码学签名或身份认证。人工身份是声明记录，提示词不等于强制权限门禁，有限文本测试也不保证模型安全或未来输出。工程包仅供经过审查的文本对话使用。

测试和架构细节见 [开发说明](docs/governance.md)。旧版截图保留于 assets 目录，当前 V3.0 行为以实际程序为准。

---

## 日本語

自然言語から、テスト・レビュー・エクスポート可能なテキスト専用 AI エージェントパッケージを生成します。V3.0 は既存の設計図、プロンプト、対話プレビュー、A/B 比較、多言語機能を維持し、実行可能なテキスト検査、SHA-256 マニフェスト、明示的な人間のレビューと承認を追加しました。

Python 3.10 以降を用意し、Windows では `一键启动_Windows.bat`、macOS/Linux では `bash Start_Mac_Linux.command` を実行します。サンプルは API キーなしで確認できます。テストを実行する際は自身の正規 API キーを使用してください。レビュー・承認後、ZIP 内の `governance.py verify .` で検証してからテキストランナーを起動できます。

ハッシュは署名ではなく、レビュー担当者の名前は本人確認ではありません。テキスト検査は安全認証ではありません。信頼できない公開サービスには秘密情報を入力しないでください。詳細は英語の説明と [SECURITY.md](SECURITY.md) をご覧ください。

MIT License · Copyright (c) 2026 Codex Empower Zero Framework contributors
