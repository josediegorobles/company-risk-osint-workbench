# Fictional Examples

These examples are fully fictional demo materials for Company Risk OSINT Workbench.

They are not templates for accusing, clearing, ranking, or making claims about real companies or real people. The company name, jurisdiction, identifiers, filings, news items, screening references, and review notes are invented. Links use reserved example domains such as `example.com`, `example.org`, and `example.net`.

The sample report intentionally separates:

- confirmed fixture facts, marked as `human_confirmed` or `observed_fact`;
- unresolved candidate matches, marked as `candidate_match`;
- missing coverage, marked as `not_verified`.

Candidate matches are not confirmed facts. Missing evidence is not evidence of absence.

## Files

- `fictional_company_input.json` is the source fixture.
- `fictional_company_report.md` is the generated Markdown report.
- `fictional_company_report.html` is the generated HTML report.

## Regenerate

From the repository root:

```bash
python3 scripts/generate_examples.py
```

The generator reads `examples/fictional_company_input.json` and rewrites the Markdown and HTML reports.
