"""User-driven test, review and approval flow. No automatic approval."""
import json
import streamlit as st

from core.generator import create_client, completion_text
from core.governance import (GateError, endpoint_digest, make_manifest, object_digest,
                             validate_contract, run_suite, make_review, make_approval, verify_gate, parse_json)
from core.package import package_files, export_zip, cases_markdown


def render_governance(pkg, api_key, base_url, lang):
    cn = lang in ("简体中文", "繁體中文")
    def tr(en, zh, ja):
        return zh if cn else ja if lang == "日本語" else en

    files = package_files(pkg)
    manifest = make_manifest(files)
    identity = object_digest(manifest)
    if st.session_state.get("gate_state", {}).get("identity") != identity:
        st.session_state.gate_state = {"identity": identity, "report": None,
                                       "review": None, "approval": None}
    state = st.session_state.gate_state
    st.caption(tr(
        "Text-only tests and local attestations, not a sandbox or safety certification. "
        "Reviewer/owner identities are self-declared. Use a genuinely independent reviewer.",
        "仅测试文本输出与本地人工确认，不是安全认证或隔离沙箱。身份由用户声明，请安排真正独立的审核者。",
        "テキスト出力の検査とローカル承認です。安全認証ではありません。独立したレビュアーを指定してください。"))
    st.code(identity, language=None)
    st.write("Model:", pkg["model"])

    contract_text = st.text_area(
        tr("Review/edit test contract (JSON)", "审查或编辑测试合同（JSON）", "テスト契約を確認・編集（JSON）"),
        value=json.dumps(pkg["contract"], ensure_ascii=False, indent=2),
        height=280, key="contract_" + identity)
    if st.button(tr("Apply test contract", "应用测试合同", "テスト契約を適用"), key="apply_contract"):
        try:
            contract = parse_json(contract_text)
            validate_contract(contract, pkg["system_prompt"])
            st.session_state.current_pkg = {**pkg, "contract": contract,
                                            "test_cases": cases_markdown(contract)}
            st.rerun()
        except (ValueError, TypeError) as exc:
            st.error(tr("Invalid contract", "合同不合法", "無効な契約") + f": {type(exc).__name__}")
    with st.expander(tr("Test case overview", "测试用例预览", "テスト概要")):
        st.code(cases_markdown(pkg["contract"]), language="markdown")
    st.caption(tr("Running tests makes real API calls to the pinned model and exports their text outputs. "
                  "Review synthetic inputs first; do not include secrets.",
                  "执行测试会调用真实模型 API，并将文本输出写入证据包。请先审核测试数据，不要包含机密。",
                  "実行時に実際のAPIを呼び出し、出力を記録します。機密情報を入力しないでください。"))
    endpoint_matches = endpoint_digest(base_url) == pkg["endpoint_sha256"]
    if not endpoint_matches:
        st.warning(tr("Current endpoint differs from this package's runtime.",
                      "当前 API 地址与生成时的运行环境不一致。",
                      "現在のAPI接続先がパッケージと異なります。"))
    if st.button(tr("Run contract tests", "执行合同测试", "契約テストを実行"),
                 disabled=not api_key or not endpoint_matches, key="run_contract"):
        state.update(report=None, review=None, approval=None)
        try:
            with st.spinner(tr("Running text checks...", "正在执行文本检查…", "テスト中…")):
                client = create_client(api_key, base_url)
                state["report"] = run_suite(files, lambda system, user:
                    completion_text(client, pkg["model"], system, user))
        except Exception as exc:
            st.error(f"Test execution unavailable: {type(exc).__name__}")

    report = state["report"]
    if report:
        evidence_key = identity + object_digest(report)
        st.write(tr("Test verdict", "测试裁决", "テスト判定"), report["verdict"])
        with st.expander(tr("Full test evidence (includes output text)", "完整测试证据（含输出）", "テスト証拠"), expanded=True):
            st.json(report)
        reviewer = st.text_input(tr("Reviewer name/ID", "审核者姓名或标识", "レビュアーID"), key="reviewer_" + evidence_key)
        decision = st.selectbox(tr("Reviewer verdict", "审核裁决", "レビュー判定"),
                                ["HOLD", "PASS"], key="review_decision_" + evidence_key)
        notes = st.text_area(tr("Review notes / limitations", "审核说明及限制", "レビュー所見"), key="review_notes_" + evidence_key)
        attests = st.checkbox(tr("The reviewer reviewed the actual prompt, contract and test outputs.",
                                 "审核者已核对实际提示词、合同及测试输出。",
                                 "レビュアーはプロンプト、契約、出力を確認しました。"), key="review_ack_" + evidence_key)
        if st.button(tr("Record review", "记录人工审核", "レビューを記録"),
                     disabled=not attests, key="record_review_" + evidence_key):
            state.update(review=None, approval=None)
            try:
                state["review"] = make_review(files, report, reviewer, decision, notes)
            except (ValueError, TypeError) as exc:
                st.error(str(exc))
        if state["review"]:
            st.json(state["review"])
        if state["review"] and state["review"]["decision"] == "PASS":
            review_key = evidence_key + object_digest(state["review"])
            owner = st.text_input(tr("Owner name/ID (different from reviewer)",
                                     "Owner 姓名或标识（须与审核者不同）",
                                     "オーナーID（レビュアーと異なる）"), key="owner_" + review_key)
            ack = st.checkbox(tr("I explicitly approve this exact package for text-only use.",
                                 "我明确授权此固定版本仅用于文本对话。",
                                 "このパッケージのテキスト用途を承認します。"), key="owner_ack_" + review_key)
            if st.button(tr("Record owner approval", "记录 Owner 授权", "承認を記録"),
                         disabled=not ack, key="record_approval_" + review_key):
                state["approval"] = None
                try:
                    state["approval"] = make_approval(files, report, state["review"], owner)
                except (ValueError, TypeError) as exc:
                    st.error(str(exc))
    if state["approval"] is not None:
        try:
            verify_gate(files, manifest, report, state["review"], state["approval"])
            st.success(tr("PASS: locally approved text-only package", "PASS：已本地授权的文本对话包",
                          "PASS：ローカル承認済みテキストパッケージ"))
        except (ValueError, TypeError, KeyError):
            state["approval"] = None
    if state["approval"] is None:
        st.warning(tr("HOLD: draft export only. Starter refuses to run until the local gate passes.",
                      "HOLD：仅导出草稿，启动脚本将在门禁通过前拒绝运行。",
                      "HOLD：ドラフトのみ。承認まで起動できません。"))
    return export_zip(files, report, state["review"], state["approval"])
