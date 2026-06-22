# Methodology

Company Risk OSINT Workbench supports a human-led company risk review workflow using lawful public sources. The methodology is designed to make evidence, uncertainty, and analyst judgment explicit.

## Scope

Define the review before collecting information:

- Reviewed company name and known aliases.
- Jurisdiction, registration number, domain, address, or other identifying information.
- Review purpose and decision context.
- Time period covered.
- Sources to be checked.
- Exclusions, constraints, and known limitations.

Do not use the workbench for private investigation, harassment, credit scoring, investment advice, legal advice, compliance certification, or automated adverse decisions.

## Source Principles

Use lawful public sources only. Examples may include company registries, official filings, court or regulator publications, sanctions lists, public websites, public DNS records, public press, and other sources available without bypassing access controls.

For each source, record:

- Source title or publisher.
- URL or stable reference.
- Access date and time where relevant.
- Relevant excerpt or observation.
- Whether the source is official, primary, secondary, user-generated, or otherwise limited.

Public sources can be incomplete, stale, duplicated, mistranslated, or wrong. Treat source quality as part of the finding.

## Evidence Classification

Reports should use distinct evidence categories:

- Observed fact: A directly observed statement or record from a cited public source.
- Candidate match: A possible entity, person, domain, address, or record match that needs human review.
- Human-confirmed finding: A finding that a reviewer has checked against source evidence and identity context.
- Interpretation: Analyst judgment about what confirmed facts may mean.
- Missing evidence: A source, field, date range, or corroboration point that could not be found or was not checked.
- Limitation: A known constraint, uncertainty, source quality issue, jurisdiction issue, language issue, or tooling issue.

Do not collapse these categories into a single risk score or present unconfirmed matches as facts.

## Identity And Entity Matching

Entity matching should be conservative. Names, domains, addresses, officers, brands, and registration numbers can overlap across unrelated companies. Fuzzy matching, transliteration, historical names, and generated summaries are aids for review, not proof.

Confirm matches using multiple identifiers where possible, such as registration number, jurisdiction, official registry link, domain control evidence, address history, officer records, filing references, or source context.

If identity is uncertain, label the item as a candidate match and explain what evidence is missing.

## Review Workflow

1. Define the entity and review scope.
2. Gather public source references without bypassing controls or collecting unnecessary personal data.
3. Extract observed facts with citations.
4. Mark automated or fuzzy outputs as candidate matches.
5. Human-review candidate matches against source context.
6. Promote only verified items to human-confirmed findings.
7. Add interpretation separately from the underlying facts.
8. Record missing evidence and limitations.
9. Apply privacy, proportionality, and correction review before sharing.

## Report Requirements

A report should include:

- Entity identification and review scope.
- Source list with access dates.
- Observed facts.
- Candidate matches and review status.
- Human-confirmed findings.
- Interpretation and rationale.
- Missing evidence.
- Limitations.
- Privacy minimization notes where personal data appears.
- Correction or removal contact, such as `contact@example.invalid`.

Reports should avoid unnecessary personal data and should not use automated outputs to make adverse decisions.

## Review Outcomes

The workbench may help organize review status, but it should not certify a company, clear a company, condemn a company, assign a credit score, recommend an investment, or decide whether to transact. Any downstream decision must be made by accountable humans using appropriate legal, compliance, commercial, and professional review.
