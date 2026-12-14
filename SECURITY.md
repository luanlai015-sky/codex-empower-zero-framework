# Security and responsible use

This is a local-first, text-only agent package builder. It does not execute model-generated tools, shell commands or Python. The interactive preview is a conversation, not an isolation sandbox.

- Run only trusted code. Do not execute unknown downloaded packages; inspect them with the trusted verifier from this repository.
- The default API endpoint is fixed to the official HTTPS API. The custom-endpoint opt-in is only for a trusted single-user local instance bound to loopback. It must not be enabled for shared/public deployments.
- The application sends inputs and the user-supplied key to the selected provider. Exported test evidence includes text inputs and outputs. Do not enter or export secrets.
- The package manifest and local attestations detect inconsistency, not deliberate forgery by someone who controls the entire directory. No identity authentication or safety certification is provided.
- Review generated instructions and all test data. Model evaluation and passing assertions cannot prove safety or authorize real-world actions.

Report security concerns without publishing secrets or exploit payloads in a public issue. Use GitHub's private vulnerability reporting feature if enabled; otherwise open a minimal issue requesting a private contact channel.
