"""Portable, offline package integrity and local approval checks.

No signatures, identity authentication, arbitrary code execution or model-safety
certification. Human review records are attestations, not proof of independence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "codex-empower/v3"
FILES = frozenset({
    "AGENTS.md", "LICENSE", "agent_config.json", "contract.json", "governance.py",
    "requirements.txt", "runtime_config.json", "starter_openai.py",
    "system_prompt.md", "test_cases.md",
})
EVIDENCE = ("manifest.json", "test_report.json", "review.json", "approval.json")
DEFAULT_ENDPOINT = "https://api.openai.com/v1"
SLOTS = re.compile(r"\{\{([^{}\r\n]+)\}\}")
LIMIT = 1_000_000


class GateError(ValueError):
    """An incomplete, invalid or changed package must not pass the gate."""


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def object_digest(obj):
    return digest(json_bytes(obj))


def parse_json(data):
    """Reject duplicate keys and non-standard JSON values."""
    def pairs(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise GateError("Duplicate JSON key")
            obj[key] = value
        return obj

    def invalid_constant(value):
        raise GateError("Non-standard JSON constant")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid_constant)


def validate_endpoint(base_url=None):
    endpoint = (base_url or DEFAULT_ENDPOINT).strip().rstrip("/")
    require(not any(c.isspace() or c == "\\" for c in endpoint), "Invalid API endpoint")
    try:
        parsed = urlsplit(endpoint)
        port = parsed.port
    except ValueError as exc:
        raise GateError("Invalid API endpoint") from exc
    require(bool(parsed.hostname) and parsed.username is None and parsed.password is None
            and not parsed.query and not parsed.fragment, "Invalid API endpoint")
    require(parsed.scheme == "https" or
            (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1")),
            "Use HTTPS or an explicitly trusted loopback HTTP endpoint")
    return endpoint


def endpoint_digest(base_url=None):
    return digest((base_url or DEFAULT_ENDPOINT).strip().rstrip("/").encode("utf-8"))


def require(condition, message):
    if not condition:
        raise GateError(message)


def fields(obj, names, label):
    require(isinstance(obj, dict) and set(obj) == set(names), f"Invalid {label} fields")


def text_value(value, label, max_length=20000):
    require(isinstance(value, str) and 0 < len(value.strip()) <= max_length
            and len(value) <= max_length, f"Invalid {label}")


def slots(prompt):
    return sorted(set(SLOTS.findall(prompt)))


def render_prompt(prompt, variables):
    require(isinstance(variables, dict) and set(variables) == set(slots(prompt)),
            "Template variable names must exactly match the prompt")
    for value in variables.values():
        text_value(value, "template variable", 4000)
    return SLOTS.sub(lambda m: variables[m.group(1)], prompt)


def validate_contract(contract, prompt):
    text_value(prompt, "system prompt", 100000)
    fields(contract, ("schema", "cases"), "contract")
    require(contract["schema"] == SCHEMA, "Unsupported contract schema")
    cases = contract["cases"]
    require(isinstance(cases, list) and 1 <= len(cases) <= 12, "Expected 1-12 cases")
    seen = set()
    for case in cases:
        fields(case, ("id", "input", "variables", "assertions"), "case")
        text_value(case["id"], "case ID", 64)
        require(re.fullmatch(r"[A-Za-z0-9_-]+", case["id"]) is not None
                and case["id"] not in seen, "Invalid or duplicate case ID")
        seen.add(case["id"])
        text_value(case["input"], "case input", 12000)
        render_prompt(prompt, case["variables"])
        checks = case["assertions"]
        require(isinstance(checks, list) and 1 <= len(checks) <= 8,
                "Expected 1-8 assertions per case")
        for check in checks:
            fields(check, ("op", "value"), "assertion")
            require(check["op"] in ("contains", "not_contains", "equals"),
                    "Unsupported assertion operator")
            text_value(check["value"], "assertion value", 4000)
        require(any(c["op"] in ("contains", "equals") for c in checks),
                "Each case needs a positive assertion")
    return contract


def check_output(case, output):
    text_value(output, "model output", 20000)
    results = []
    for a in case["assertions"]:
        op, value = a["op"], a["value"]
        results.append(value in output if op == "contains" else
                       value not in output if op == "not_contains" else
                       output.strip() == value.strip())
    return "PASS" if all(results) else "FAIL"


def make_manifest(files):
    require(set(files) == FILES, "Missing or unexpected package files")
    for name, data in files.items():
        require(isinstance(data, bytes) and 0 < len(data) <= LIMIT,
                f"Invalid file: {name}")
    return {"schema": SCHEMA, "files": {
        name: {"sha256": digest(data), "bytes": len(data)}
        for name, data in sorted(files.items())
    }}


def package_inputs(files):
    manifest = make_manifest(files)
    try:
        prompt = files["system_prompt.md"].decode("utf-8")
        contract = parse_json(files["contract.json"])
        config = parse_json(files["runtime_config.json"])
    except (ValueError, UnicodeError) as exc:
        raise GateError("Invalid package JSON or UTF-8") from exc
    validate_contract(contract, prompt)
    fields(config, ("schema", "model", "endpoint_sha256"), "runtime config")
    require(config["schema"] == SCHEMA, "Unsupported runtime schema")
    text_value(config["model"], "model", 256)
    require(isinstance(config["endpoint_sha256"], str)
            and re.fullmatch(r"[a-f0-9]{64}", config["endpoint_sha256"]),
            "Invalid endpoint digest")
    return manifest, prompt, contract, config


def run_suite(files, invoke):
    """invoke(system_prompt, user_input) -> text. Never execute model code."""
    manifest, prompt, contract, config = package_inputs(files)
    results = []
    for case in contract["cases"]:
        try:
            output = invoke(render_prompt(prompt, case["variables"]), case["input"])
            status = check_output(case, output)
            results.append({"id": case["id"], "status": status, "output": output})
        except Exception as exc:
            results.append({"id": case["id"], "status": "ERROR",
                            "error": type(exc).__name__})
    return {"schema": SCHEMA, "manifest_sha256": object_digest(manifest),
            "runtime": config, "results": results,
            "verdict": "PASS" if all(r["status"] == "PASS" for r in results) else "HOLD"}


def verify_report(files, report, require_pass=True):
    manifest, _, contract, config = package_inputs(files)
    fields(report, ("schema", "manifest_sha256", "runtime", "results", "verdict"), "test report")
    require(report["schema"] == SCHEMA and report["manifest_sha256"] == object_digest(manifest)
            and report["runtime"] == config, "Test report belongs to another package or runtime")
    results = report["results"]
    require(isinstance(results, list) and len(results) == len(contract["cases"]),
            "Incomplete test report")
    for case, result in zip(contract["cases"], results):
        require(isinstance(result, dict) and result.get("id") == case["id"],
                "Wrong test case ID or order")
        if result.get("status") == "ERROR":
            fields(result, ("id", "status", "error"), "error result")
            text_value(result["error"], "error type", 256)
        else:
            fields(result, ("id", "status", "output"), "test result")
            require(result["status"] == check_output(case, result["output"]),
                    "Recorded assertion outcome does not match output")
    passed = all(r["status"] == "PASS" for r in results)
    require(report["verdict"] == ("PASS" if passed else "HOLD"), "Incorrect test verdict")
    require(not require_pass or passed, "Tests have not passed")
    return report


def make_review(files, report, reviewer, decision, notes):
    verify_report(files, report, require_pass=decision == "PASS")
    text_value(reviewer, "reviewer", 200)
    text_value(notes, "review notes", 8000)
    require(decision in ("PASS", "HOLD"), "Invalid review decision")
    return {"schema": SCHEMA, "manifest_sha256": object_digest(make_manifest(files)),
            "report_sha256": object_digest(report), "reviewer": reviewer.strip(),
            "decision": decision, "notes": notes, "kind": "human_attestation"}


def verify_review(files, report, review):
    fields(review, ("schema", "manifest_sha256", "report_sha256", "reviewer",
                    "decision", "notes", "kind"), "review")
    require(review == make_review(files, report, review["reviewer"],
                                  review["decision"], review["notes"]),
            "Stale or invalid review")
    require(review["decision"] == "PASS", "Review is HOLD")


def make_approval(files, report, review, owner):
    verify_review(files, report, review)
    text_value(owner, "owner", 200)
    require(owner.strip().casefold() != review["reviewer"].strip().casefold(),
            "Owner and reviewer labels must differ")
    return {"schema": SCHEMA, "manifest_sha256": object_digest(make_manifest(files)),
            "report_sha256": object_digest(report), "review_sha256": object_digest(review),
            "owner": owner.strip(), "decision": "APPROVED", "scope": "text-only"}


def verify_gate(files, manifest, report, review, approval):
    require(manifest == make_manifest(files), "Package manifest mismatch")
    require(approval == make_approval(files, report, review, approval.get("owner")
                                      if isinstance(approval, dict) else None),
            "Missing, changed or invalid approval")
    return True


def read_file(root, name):
    path = root / name
    require(path.is_file() and not path.is_symlink(), f"Missing or unsafe file: {name}")
    require(path.stat().st_size <= LIMIT * 2, f"Oversize file: {name}")
    return path.read_bytes()


def verify_directory(root):
    root = Path(root)
    files = {name: read_file(root, name) for name in FILES}
    try:
        manifest, report, review, approval = [
            parse_json(read_file(root, name)) for name in EVIDENCE
        ]
    except (ValueError, UnicodeError) as exc:
        raise GateError("Invalid evidence JSON") from exc
    verify_gate(files, manifest, report, review, approval)
    return files


def main():
    parser = argparse.ArgumentParser(description="Offline local package gate")
    parser.add_argument("command", choices=["verify"])
    parser.add_argument("directory", nargs="?", default=".")
    args = parser.parse_args()
    try:
        verify_directory(args.directory)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(f"HOLD: {exc}")
        return 1
    print("PASS: integrity, text assertions and local human attestations verified.")
    print("Not a signature, independent identity proof or safety certification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
