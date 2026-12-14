"""Build portable V3 packages without embedding API keys or endpoints."""
import io
import zipfile
from pathlib import Path
from core.governance import (SCHEMA, json_bytes, make_manifest, package_inputs,
                             verify_report, verify_gate, make_review)

STARTER_CODE = '''"""Text-only runner. The exported local gate must pass before any request."""
import json
import os
from pathlib import Path

from governance import (DEFAULT_ENDPOINT, endpoint_digest, render_prompt, slots,
                        verify_directory, GateError, validate_endpoint)


def main():
    try:
        root = Path(__file__).resolve().parent
        files = verify_directory(root)
        config = json.loads(files["runtime_config.json"])
        endpoint = validate_endpoint(os.environ.get("OPENAI_BASE_URL") or DEFAULT_ENDPOINT)
        if endpoint_digest(endpoint) != config["endpoint_sha256"]:
            raise GateError("Endpoint does not match the tested runtime")
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise GateError("Set OPENAI_API_KEY in the environment")
        from openai import OpenAI
        prompt = files["system_prompt.md"].decode("utf-8")
        variables = {name: input(f"{name}: ") for name in slots(prompt)}
        prompt = render_prompt(prompt, variables)
        user_input = input("Enter prompt: ")
        client = OpenAI(api_key=key, base_url=endpoint, timeout=60, max_retries=0)
        result = client.chat.completions.create(
            model=config["model"],
            messages=[{"role": "system", "content": prompt},
                      {"role": "user", "content": user_input}],
        )
        output = result.choices[0].message.content
        if not isinstance(output, str) or not output.strip():
            raise GateError("No text response")
        print(output)
        return 0
    except GateError as exc:
        print(f"HOLD: {exc}")
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
'''


def cases_markdown(contract):
    lines = ["# Text assertion tests (review before running)", "",
             "These checks test selected outputs; they do not prove model safety.", ""]
    for case in contract["cases"]:
        lines.extend([f"## {case['id']}", "", "Input:", case["input"], "",
                      "Variables:", str(case["variables"]), "", "Assertions:"])
        lines.extend(f"- {a['op']}: {a['value']}" for a in case["assertions"])
        lines.append("")
    return "\n".join(lines)


def package_files(pkg):
    files = {
        "system_prompt.md": pkg["system_prompt"].encode("utf-8"),
        "test_cases.md": cases_markdown(pkg["contract"]).encode("utf-8"),
        "AGENTS.md": pkg["agents_md"].encode("utf-8"),
        "starter_openai.py": STARTER_CODE.encode("utf-8"),
        "agent_config.json": json_bytes(pkg["blueprint"]),
        "contract.json": json_bytes(pkg["contract"]),
        "runtime_config.json": json_bytes({"schema": SCHEMA, "model": pkg["model"],
                                           "endpoint_sha256": pkg["endpoint_sha256"]}),
        "governance.py": Path(__file__).with_name("governance.py").read_bytes(),
        "LICENSE": Path(__file__).resolve().parents[1].joinpath("LICENSE").read_bytes(),
        "requirements.txt": b"openai>=1.40,<3\n",
    }
    package_inputs(files)
    return files


def export_zip(files, report=None, review=None, approval=None):
    manifest = make_manifest(files)
    payload = dict(files, **{"manifest.json": json_bytes(manifest)})
    if report is not None:
        verify_report(files, report, require_pass=False)
        payload["test_report.json"] = json_bytes(report)
    if review is not None:
        if review != make_review(files, report, review["reviewer"],
                                 review["decision"], review["notes"]):
            raise ValueError("Stale review")
        payload["review.json"] = json_bytes(review)
    if approval is not None:
        verify_gate(files, manifest, report, review, approval)
        payload["approval.json"] = json_bytes(approval)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    return buf.getvalue()
