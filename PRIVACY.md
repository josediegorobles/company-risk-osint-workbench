# Privacy

Company Risk OSINT Workbench is designed as a local-only application. The scaffold does not include telemetry, bundled real company data, external API keys, or hosted collection behavior. Generated run artifacts should remain under local operator control unless the operator deliberately exports or shares them.

This document describes the privacy posture expected for use of the project. It is not legal advice.

## Public Personal Data

Public personal data may still be personal data under GDPR and other privacy laws. Public availability does not remove duties of fairness, transparency, purpose limitation, data minimization, accuracy, retention control, security, or respect for individual rights where those laws apply.

Company risk review can involve personal data when public records mention directors, officers, owners, employees, litigants, journalists, complainants, sanctions subjects, domain contacts, or other individuals. Treat that data carefully even when the source is public.

## Data Minimization

Collect and retain only what is necessary for the stated review purpose. Prefer company-level facts and identifiers over personal details. Avoid collecting sensitive personal data unless there is a clear lawful basis, a direct relevance to the review, and appropriate human oversight.

Do not use this project for private investigation, harassment, stalking, doxxing, or profiling individuals.

## Local Storage

Operators are responsible for local files, exports, screenshots, logs, browser caches, and run artifacts created while using the workbench. Store them in access-controlled locations, encrypt devices where appropriate, and avoid committing generated reports or personal data to a public repository.

If generated data is stored under `runs/`, confirm that local backups, sync tools, and sharing settings match the sensitivity of the content.

## Accuracy And Context

Personal data and company identifiers can be stale, ambiguous, duplicated, or wrong. Reports should distinguish observed facts, candidate matches, human-confirmed findings, interpretation, missing evidence, and limitations.

Do not infer identity, ownership, affiliation, misconduct, protected characteristics, or risk from a candidate match without human confirmation and source context.

## Retention

Set a retention period that matches the purpose of the review. Delete raw notes, exports, screenshots, and personal data when they are no longer needed. Keep enough audit context to understand how a confirmed finding was reached, but avoid retaining unnecessary personal data.

## Sharing

Before sharing a report, check whether the recipient has a legitimate need, whether the content is accurate and proportionate, and whether personal data has been minimized. Do not share unverified allegations or candidate matches as fact.

## Rights, Corrections, And Removal

People and companies may dispute inaccurate, outdated, or misattributed material. Correction and removal requests should be sent to `contact@example.invalid` unless the project maintainers publish a different contact.

Requests should identify the report or file, describe the disputed material, state the requested correction or removal, and include supporting references where possible. Maintainers or report operators should review requests promptly, preserve necessary audit records, and correct or remove inaccurate material where appropriate.
