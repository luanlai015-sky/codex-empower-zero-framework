# Changelog

## 3.0.0

- Retain agent blueprint, idea expansion, prompt generation, multilingual UI, text preview, A/B comparison and ZIP export.
- Validate blueprint and evaluation schemas; invalid advisory reviews are marked unavailable instead of returning fallback scores.
- Generate editable machine-readable text assertion contracts; execute them and record actual outputs and deterministic verdicts.
- Bind payload, test report, reviewer attestation and explicit owner approval via SHA-256; refuse bundled runner startup on missing/stale/failed evidence.
- Export a portable text runner that loads its reviewed prompt automatically and checks the requested model/endpoint configuration.
- Add a no-key synthetic demo, automated tests, CI configuration, local-first launchers and MIT license file.
- Disable user-selected custom endpoints by default; local use requires opt-in. Document privacy, limits of self-declared review and limits of hashing.
- Clarify that previews and A/B comparisons are not safety isolation or approval; requests run sequentially.

## 2.0.0

- Initial public release of the zero-code agent builder, prompt export, interactive preview, A/B comparison and launch scripts.
