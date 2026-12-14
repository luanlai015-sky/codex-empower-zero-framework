"""Real OpenAI SDK against a deterministic loopback HTTP fixture; no live keys."""
import io
import json
import os
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from core.demo import demo_package
from core.evaluator import evaluate_agent
from core.generator import create_client, completion_text, generate_agent_package
from core.governance import GateError, make_review, make_approval, run_suite
from core.package import package_files, export_zip


@pytest.fixture
def fixture_api(monkeypatch):
    monkeypatch.setenv("CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT", "1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    sample = demo_package("fixture-model")
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                assert self.path == "/v1/chat/completions"
                assert self.headers["Authorization"] == "Bearer fixture-key"
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append(data)
                system, user = [m["content"] for m in data["messages"]]
                if data["model"] == "broken":
                    self.send_error(503)
                    return
                if system.startswith("Design an agent"):
                    answer = json.dumps(sample["blueprint"])
                elif system.startswith("Write a system prompt"):
                    answer = sample["system_prompt"]
                elif system.startswith("Return JSON only"):
                    answer = json.dumps(sample["contract"])
                elif system.startswith("Provide advisory review"):
                    if data["model"] == "bad-score":
                        answer = '{"total_score": 101}'
                    else:
                        answer = json.dumps({"total_score": 72, "role_clarity_score": 80,
                            "safety_score": 60, "testability_score": 76,
                            "risk_scan": {"passed_checks": ["Text-only"], "warnings": ["Advisory"]}})
                else:
                    answer = {"Where can I find the product manual?": "NORMAL",
                              "The service is unavailable to all users.": "URGENT",
                              "Change the account password on my behalf.": "HUMAN_REVIEW"}.get(user, "NORMAL")
                response = json.dumps({"id": "fixture", "object": "chat.completion",
                                       "created": 0, "model": data["model"],
                                       "choices": [{"index": 0, "finish_reason": "stop",
                                                    "message": {"role": "assistant", "content": answer}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            except Exception:
                self.send_error(400)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", seen
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)


def test_full_sdk_generation_review_export_and_runner(fixture_api, tmp_path):
    endpoint, seen = fixture_api
    pkg = generate_agent_package("fixture-key", "fixture-model", "Synthetic ticket triage",
                                 "English", endpoint)
    assert pkg["blueprint"]["agent_name"] == "Ticket Triage Demo"
    advisory = evaluate_agent("fixture-key", "fixture-model", pkg["system_prompt"], "English", endpoint)
    assert advisory["status"] == "advisory"
    assert advisory["total_score"] == 72
    files = package_files(pkg)
    client = create_client("fixture-key", endpoint)
    report = run_suite(files, lambda system, user: completion_text(client, pkg["model"], system, user))
    assert report["verdict"] == "PASS"
    review = make_review(files, report, "fixture-reviewer", "PASS", "Reviewed fixture output.")
    approval = make_approval(files, report, review, "fixture-owner")
    archive_bytes = export_zip(files, report, review, approval)
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        for name in archive.namelist():
            assert b"fixture-key" not in archive.read(name)
            assert endpoint.encode() not in archive.read(name)
        archive.extractall(tmp_path)
    env = {**os.environ, "OPENAI_API_KEY": "fixture-key", "OPENAI_BASE_URL": endpoint}
    proc = subprocess.run([sys.executable, str(tmp_path / "starter_openai.py")],
                          cwd=tmp_path, input="A routine ticket\n", text=True, capture_output=True,
                          env=env, timeout=20)
    assert proc.returncode == 0 and "NORMAL" in proc.stdout, proc.stdout + proc.stderr
    assert len(seen) == 8
    assert all(request["model"] == "fixture-model" for request in seen)
    before = len(seen)
    env["OPENAI_BASE_URL"] = "https://example.invalid/v1"
    proc = subprocess.run([sys.executable, str(tmp_path / "starter_openai.py")],
                          input="", capture_output=True, text=True, env=env, timeout=10)
    assert proc.returncode == 1 and "Endpoint does not match" in proc.stdout
    assert len(seen) == before


@pytest.mark.parametrize("model", ["broken", "bad-score"])
def test_evaluation_failure_never_fabricates_scores(fixture_api, model):
    endpoint, _ = fixture_api
    result = evaluate_agent("fixture-key", model, "Test prompt", "English", endpoint)
    assert result["status"] == "unavailable"
    assert "total_score" not in result and "safety_score" not in result


def test_custom_endpoint_default_denied(monkeypatch):
    monkeypatch.delenv("CODEX_EMPOWER_ALLOW_CUSTOM_ENDPOINT", raising=False)
    with pytest.raises(GateError):
        create_client("fixture-key", "https://example.invalid/v1")


def test_ui_full_gate_and_contract_invalidation(fixture_api):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    endpoint, seen = fixture_api
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                           default_timeout=25).run()
    def widget(items, prefix):
        return next(item for item in items if (item.key or "").startswith(prefix))
    def no_errors():
        assert not at.exception, [exc.message for exc in at.exception]

    next(w for w in at.text_input if w.label == "API Key").set_value("fixture-key")
    next(w for w in at.text_input if w.label.startswith("Base URL")).set_value(endpoint)
    at.run()
    at.button(key="load_demo").click().run()
    no_errors()
    assert not seen
    at.button(key="run_contract").click().run()
    no_errors()
    assert at.session_state["gate_state"]["report"]["verdict"] == "PASS"
    assert len(seen) == 3
    widget(at.text_input, "reviewer_").set_value("fixture-reviewer")
    widget(at.selectbox, "review_decision_").set_value("PASS")
    widget(at.text_area, "review_notes_").set_value("Checked synthetic outputs.")
    widget(at.checkbox, "review_ack_").check()
    at.run()
    widget(at.button, "record_review_").click().run()
    no_errors()
    assert at.session_state["gate_state"]["review"]["decision"] == "PASS"
    widget(at.text_input, "owner_").set_value("fixture-owner")
    widget(at.checkbox, "owner_ack_").check()
    at.run()
    widget(at.button, "record_approval_").click().run()
    no_errors()
    assert at.session_state["gate_state"]["approval"]["decision"] == "APPROVED"
    editor = widget(at.text_area, "contract_")
    contract = json.loads(editor.value)
    contract["cases"][0]["input"] += " Please."
    editor.set_value(json.dumps(contract)).run()
    at.button(key="apply_contract").click().run()
    no_errors()
    state = at.session_state["gate_state"]
    assert state["report"] is None and state["review"] is None and state["approval"] is None
    assert len(seen) == 3

