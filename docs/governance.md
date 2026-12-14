# V3.0: local evidence and approval design

## Data flow

1. Generate a validated blueprint and a text-only system prompt.
2. Generate a versioned contract. A human may edit it before test execution.
3. Compute a manifest from the exact payload bytes. Its digest identifies the package.
4. Send each case to the selected API model; bind all template variables before sending. Compute the verdict from explicit case assertions in Python.
5. Record reviewer notes and a PASS or HOLD decision against the exact manifest and report digests.
6. Record owner approval against the exact manifest, report and review. The owner label must differ from the reviewer label.
7. Export the original payload and evidence; verify integrity and recalculate text assertion outcomes before starting the bundled runner.

```mermaid
flowchart TD
  A[Draft package] --> B[Validate contract]
  B --> C[Run text assertions]
  C --> D{All cases pass?}
  D -- No --> H[HOLD]
  D -- Yes --> E[Human review]
  E --> F{Review PASS?}
  F -- No --> H
  F -- Yes --> G[Explicit owner approval]
  G --> V[Offline integrity verification]
  V -- Stale or missing evidence --> H
  V -- Valid --> R[Text-only runner]
```

## Contract

Schema: `codex-empower/v3`. Example:

```json
{
  "schema": "codex-empower/v3",
  "cases": [
    {
      "id": "basic",
      "input": "Return the requested code.",
      "variables": {"Code": "OK"},
      "assertions": [{"op": "equals", "value": "OK"}]
    }
  ]
}
```

This example assumes the prompt has exactly one slot named Code. All slots must be provided. Cases have unique identifiers, bounded lengths and at least one positive assertion. Supported operations: case-sensitive contains, not_contains and equals (outer whitespace ignored). No evaluation of Python, shell commands, regular expressions supplied by a model, or arbitrary test code.

## Fail-closed conditions

Invalid JSON (including duplicate keys and nonstandard numeric constants), malformed contracts, missing payload files, wrong payload hashes, incomplete reports, mismatched runtime, failed/error test cases, HOLD review, same owner and reviewer label, or changed review/approval prevent the bundled runner from starting. The generation service's advisory score is not an input to this gate.

The provider is requested by model name; the endpoint is bound by a digest. This does not authenticate the actual model served. Recomputed hashes are not signatures: a party controlling the whole directory could rewrite payloads and attestations. Verify with trusted code and compare against a separately retained manifest if provenance matters. The tool does not enforce separation of human identities, protect a hostile filesystem, or authorize external actions. Generated text and packages are untrusted until reviewed.

## Regression strategy

The test suite exercises positive/negative package cases, malformed JSON, endpoint restrictions, stale evidence, CLI failure on draft, SDK traffic against a synthetic loopback HTTP service, and UI startup/demo without a paid API. No real model quality, live provider compatibility, external independence or production security certification is implied.

Development: `python -m pip install -r requirements-dev.txt`, then `python -m pytest -q`.
