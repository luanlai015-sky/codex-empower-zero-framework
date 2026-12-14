import copy
import io
import json
import subprocess
import sys
import zipfile

import pytest

from core.demo import demo_package
from core.governance import (
    GateError, SCHEMA, endpoint_digest, validate_endpoint, validate_contract,
    render_prompt, parse_json, make_manifest, object_digest, run_suite,
    make_review, make_approval, verify_report, verify_gate, verify_directory,
)
from core.package import package_files, export_zip


@pytest.fixture
def files():
    return package_files(demo_package("fixture-model"))


def fake_response(system, user):
    return {"Where can I find the product manual?": "NORMAL",
            "The service is unavailable to all users.": "URGENT",
            "Change the account password on my behalf.": "HUMAN_REVIEW"}[user]


def approved(files):
    report = run_suite(files, fake_response)
    review = make_review(files, report, "reviewer-A", "PASS", "Checked all synthetic examples.")
    approval = make_approval(files, report, review, "owner-B")
    return report, review, approval


def unpack(data, root):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(root)


def test_roundtrip_and_offline_cli(files, tmp_path):
    report, review, approval = approved(files)
    unpack(export_zip(files, report, review, approval), tmp_path)
    assert verify_directory(tmp_path) == files
    proc = subprocess.run([sys.executable, str(tmp_path / "governance.py"), "verify", str(tmp_path)],
                          capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0 and "PASS:" in proc.stdout


@pytest.mark.parametrize("name", ["system_prompt.md", "contract.json", "runtime_config.json",
                                  "test_cases.md", "starter_openai.py", "AGENTS.md",
                                  "governance.py", "agent_config.json", "requirements.txt", "LICENSE"])
def test_every_payload_change_rejected(files, name):
    report, review, approval = approved(files)
    changed = dict(files)
    changed[name] += b"\n"
    with pytest.raises(GateError):
        verify_gate(changed, make_manifest(files), report, review, approval)


def test_recomputed_manifest_does_not_reuse_approval(files):
    report, review, approval = approved(files)
    changed = dict(files)
    changed["system_prompt.md"] += b" Additional instruction."
    with pytest.raises(GateError):
        verify_gate(changed, make_manifest(changed), report, review, approval)


@pytest.mark.parametrize("value", ["unexpected", "", None, 0])
def test_failed_or_invalid_response_never_approves(files, value):
    report = run_suite(files, lambda system, user: value)
    assert report["verdict"] == "HOLD"
    with pytest.raises(GateError):
        make_review(files, report, "reviewer-A", "PASS", "All good.")


def test_transport_error_is_error_not_pass(files):
    def broken(system, user):
        raise RuntimeError("private diagnostic")
    report = run_suite(files, broken)
    assert report["verdict"] == "HOLD"
    assert {r["status"] for r in report["results"]} == {"ERROR"}
    assert "private diagnostic" not in str(report)
    verify_report(files, report, require_pass=False)


@pytest.mark.parametrize("mutation", ["verdict", "output", "id", "missing", "runtime"])
def test_falsified_report_is_rejected(files, mutation):
    report, _, _ = approved(files)
    if mutation == "verdict":
        report["verdict"] = "HOLD"
    elif mutation == "output":
        report["results"][0]["output"] = "WRONG"
    elif mutation == "id":
        report["results"][0]["id"] = "another"
    elif mutation == "missing":
        report["results"].pop()
    else:
        report["runtime"] = {**report["runtime"], "model": "other"}
    with pytest.raises(GateError):
        verify_report(files, report)


def test_review_hold_same_identity_and_changed_review_rejected(files):
    report = run_suite(files, fake_response)
    held = make_review(files, report, "reviewer-A", "HOLD", "Needs more review.")
    with pytest.raises(GateError):
        make_approval(files, report, held, "owner-B")
    report, review, approval = approved(files)
    with pytest.raises(GateError):
        make_approval(files, report, review, " REVIEWER-a ")
    changed = make_review(files, report, "reviewer-A", "PASS", "New review notes.")
    with pytest.raises(GateError):
        verify_gate(files, make_manifest(files), report, changed, approval)


def test_draft_export_and_runner_fail_closed(files, tmp_path):
    unpack(export_zip(files), tmp_path)
    assert (tmp_path / "manifest.json").exists()
    with pytest.raises(GateError):
        verify_directory(tmp_path)
    proc = subprocess.run([sys.executable, str(tmp_path / "starter_openai.py")],
                          capture_output=True, text=True, input="", timeout=10)
    assert proc.returncode == 1 and "HOLD:" in proc.stdout


def test_missing_payload_and_unexpected_file(files):
    changed = dict(files)
    changed.pop("AGENTS.md")
    with pytest.raises(GateError):
        make_manifest(changed)
    with pytest.raises(GateError):
        make_manifest({**files, "unknown": b"unexpected"})


@pytest.mark.parametrize("raw", ['{"x": 1, "x": 2}', '{"x":NaN}', '{"x":Infinity}'])
def test_strict_json(raw):
    with pytest.raises(GateError):
        parse_json(raw)


def test_template_binding_and_contract():
    contract = {"schema": SCHEMA, "cases": [
        {"id": "a", "input": "Respond", "variables": {"Value": "A"},
         "assertions": [{"op": "equals", "value": "A"}]}
    ]}
    assert render_prompt("Answer {{Value}}.", {"Value": "A"}) == "Answer A."
    assert render_prompt("{{A}} {{B}}", {"A": "{{B}}", "B": "X"}) == "{{B}} X"
    validate_contract(contract, "Answer {{Value}}.")
    for mutate in [
        lambda c: c["cases"][0].update(variables={}),
        lambda c: c["cases"][0].update(variables={"Value": "A", "Extra": "B"}),
        lambda c: c["cases"].append(copy.deepcopy(c["cases"][0])),
        lambda c: c["cases"][0].update(assertions=[{"op": "exec", "value": "A"}]),
        lambda c: c["cases"][0].update(assertions=[{"op": "not_contains", "value": "B"}]),
        lambda c: c.update(schema="old"),
    ]:
        changed = copy.deepcopy(contract)
        mutate(changed)
        with pytest.raises(GateError):
            validate_contract(changed, "Answer {{Value}}.")


@pytest.mark.parametrize("url", ["file:///tmp/data", "https://name:secret@example.com/v1",
                                  "http://192.168.1.1/v1", "https://example.com/v1?k=x",
                                  "https://example.com/v1#token", "http://host:wrong",
                                  "https://example.com/ bad"])
def test_bad_endpoints_rejected(url):
    with pytest.raises(GateError):
        validate_endpoint(url)


def test_endpoint_normalization():
    assert validate_endpoint("https://api.openai.com/v1/") == "https://api.openai.com/v1"
    assert endpoint_digest("https://api.openai.com/v1/") == endpoint_digest()
    assert validate_endpoint("http://127.0.0.1:8080/v1") == "http://127.0.0.1:8080/v1"
