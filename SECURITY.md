# Security

Company Risk OSINT Workbench is intended to run locally for analyst-controlled research workflows. It is not intended to be exposed as a public internet service.

## Supported Security Posture

- Bind the application to `127.0.0.1` for normal use.
- Use external binding only for deliberate local network testing in an environment you control.
- Do not run the workbench with unnecessary privileges.
- Keep generated reports, logs, exports, and run artifacts out of public repositories.
- Review any added collectors, integrations, or dependencies before use.

## Out Of Scope Behavior

This project must not be used to hack, exploit, bypass access controls, evade rate limits, defeat CAPTCHAs, or access systems without authorization. It must not include offensive tooling, credential attacks, vulnerability exploitation, stealth collection, or collection from non-public sources.

If future changes add network collection features, they should be limited to lawful public sources, should identify their behavior clearly, should support conservative rate limits, and should require human review of outputs.

## Sensitive Data

Security reports, generated due diligence outputs, and analyst notes may contain sensitive company information or personal data. Protect local workspaces, backups, and exports accordingly. Avoid pasting secrets, credentials, API keys, non-public records, or unnecessary personal data into the workbench.

If sensitive data is accidentally committed or published, rotate affected secrets where applicable, remove the material from active branches, and consider whether additional repository history remediation or notification is required.

## Reporting Vulnerabilities

Report suspected security vulnerabilities to `security@example.invalid` unless the project maintainers publish a different security contact. Include:

- Affected version, commit, or file path.
- Steps to reproduce.
- Expected and actual behavior.
- Impact and any suggested mitigation.

Do not include live secrets, personal data, or exploit payloads beyond what is necessary to demonstrate the issue safely.

## Disclosure Process

Maintainers should acknowledge vulnerability reports when received, investigate promptly, and coordinate fixes before public disclosure where appropriate. This file does not create a bounty program, service-level agreement, or permission to test systems you do not own or have authorization to test.
