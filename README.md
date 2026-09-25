# Company Risk OSINT Workbench

Company Risk OSINT Workbench is a local-only due diligence framework for organizing company OSINT review workflows. It is intended to run on your own machine for research support, source tracking, analyst notes, and report generation.

This is not a hosted scanner, monitoring service, automated reputation system, legal opinion, credit scoring tool, investment recommendation, or certification product. It does not include telemetry, external API keys, bundled real company data, or a public web deployment path.

Automated output is evidence support, not truth. Sanctions/watchlist matches remain candidate matches until a human confirms identity. Research tasks are prompts for manual review and must not be treated as clean results.

## Quick Start

Requires Python 3.10 or newer.

```bash
python -m pip install -e .
python -m company_risk_workbench
```

The app binds to `127.0.0.1:8000` by default.

To bind outside localhost, pass an explicit flag:

```bash
python -m company_risk_workbench --allow-external --host 0.0.0.0
```

External binding is meant for deliberate local network testing only. Review your network exposure before using it.

## What v0 Does

- Creates local review workspaces under ignored `runs/`.
- Stores evidence with explicit statuses: `observed_fact`, `candidate_match`, `human_confirmed`, `rejected_false_positive`, and `not_verified`.
- Exports reports as JSON, Markdown, and HTML.
- Runs local domain checks for DNS, MX, SPF, DMARC, HTTPS reachability, TLS validation, and basic HTTP security headers.
- Generates manual research tasks for registry, news, litigation, insolvency, reputation, sanctions verification, and official notices.
- Provides sanctions/watchlist candidate matching using user-supplied official list content cached locally under ignored `runs/cache/sanctions/`.
- Includes fictional examples only.

## Routes And Local Actions

- `/` renders the local workbench landing page.
- `/reviews` creates a local review.
- `/reviews/{run_id}` shows the dashboard.
- `/reviews/{run_id}/collect/domain` runs domain security checks for the recorded domain.
- `/reviews/{run_id}/sanctions-cache/import` imports pasted EU, OFAC, or UN official list content into the local cache.
- `/reviews/{run_id}/collect/sanctions-cache` adds candidate-only sanctions matches from cached lists.
- `/reviews/{run_id}/research-tasks` adds manual OSINT research prompts as not-verified evidence.
- `/reviews/{run_id}/export/json`, `/markdown`, and `/html` export the report.
- `/healthz` returns a simple health check.

## Runtime Data

Generated run artifacts go under `${CRW_DATA_DIR:-<cwd>/runs}`. Set `CRW_DATA_DIR` to move local review data and pasted sanctions cache files outside the repository; the default `runs/` path is intentionally ignored by git.

## Development

The test and lint targets use the Python standard library so the project can be checked without `pytest`:

```bash
make test
make lint
```

Regenerate the fictional example report:

```bash
python scripts/generate_examples.py
```

## Public-Repo Safety

Before publishing, review:

- `DISCLAIMER.md`
- `ACCEPTABLE_USE.md`
- `PRIVACY.md`
- `SECURITY.md`
- `METHODOLOGY.md`
- `RELEASE_CHECKLIST.md`

Code is licensed under Apache-2.0. Documentation and templates are licensed under CC BY 4.0.

---

Part of: 3-Day Technical Risk Review — decide what to stabilise, rewrite or stop before spending another month of runway — https://josedrobles.com/due-diligence/
