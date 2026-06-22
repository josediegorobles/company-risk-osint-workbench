# Release Checklist

Complete this checklist before publishing a repository snapshot or release artifact.

## Test And Build

- [ ] Run `make lint` from a clean checkout with Python 3.10 or newer.
- [ ] Run `make test` from a clean checkout with Python 3.10 or newer.
- [ ] Confirm no test requires `pytest`, external services, API credentials, or telemetry endpoints.

## Data Hygiene

- [ ] Confirm examples, tests, screenshots, and docs use fictional entities or reserved domains only.
- [ ] Confirm no real company due diligence data, analyst notes, exports, screenshots, or source excerpts are committed.
- [ ] Confirm `runs/` is ignored by git and no generated run output is staged or committed.
- [ ] Confirm no local secrets, API keys, cookies, credentials, tokens, `.env` files, or private records are staged or committed.

## Local-Only Safety

- [ ] Confirm the default CLI bind remains `127.0.0.1`.
- [ ] Confirm binding outside localhost still requires an explicit operator opt-in.
- [ ] Confirm docs describe the workbench as local-only and not a hosted scanner, monitoring service, or automated reputation system.
- [ ] Confirm docs and config do not assume telemetry, hosted collection, or API keys.

## Evidence Semantics

- [ ] Confirm candidate matches remain distinct from human-confirmed findings in models, reports, exports, and UI labels.
- [ ] Confirm candidate, fuzzy, generated, or search-result evidence is not promoted to a confirmed finding without human-confirmed evidence.
- [ ] Confirm reports preserve limitations, missing evidence, next manual checks, and source references.

## Legal, Privacy, And Licensing

- [ ] Confirm `ACCEPTABLE_USE.md`, `DISCLAIMER.md`, `PRIVACY.md`, and `SECURITY.md` are present and current.
- [ ] Confirm `LICENSE` and `LICENSE-DOCS.md` are present.
- [ ] Confirm `LICENSE` is the intended Apache-2.0 code license for this public repository.
- [ ] Confirm any third-party data, source excerpts, dependencies, and trademarks have compatible rights and attribution.
