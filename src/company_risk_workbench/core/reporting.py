from __future__ import annotations

from html import escape

from .models import EvidenceItem, EvidenceStatus, Finding, Report


STATUS_LANGUAGE = {
    EvidenceStatus.OBSERVED_FACT: "Observed fact on current evidence",
    EvidenceStatus.CANDIDATE_MATCH: "Candidate match; requires review before confirmation",
    EvidenceStatus.HUMAN_CONFIRMED: "Human-confirmed on current evidence",
    EvidenceStatus.REJECTED_FALSE_POSITIVE: "Rejected false positive on current evidence",
    EvidenceStatus.NOT_VERIFIED: "Not verified; requires review",
}


def render_markdown(report: Report) -> str:
    lines = [
        f"# Company Risk Review: {report.target.name}",
        "",
        "This local report summarizes OSINT review notes on current evidence. Candidate matches require review and are not presented as confirmed findings.",
        "",
        "## Target",
        "",
        f"- **Name:** {report.target.name}",
        f"- **Jurisdiction:** {report.target.jurisdiction or 'Not specified'}",
        f"- **Domain:** {report.target.domain or 'Not specified'}",
    ]
    for key, value in report.target.identifiers.items():
        lines.append(f"- **Identifier {key}:** {value}")

    lines.extend(["", "## Coverage", ""])
    for area in report.coverage:
        area_evidence = [item for item in report.source_register if item.area == area]
        statuses = (
            ", ".join(sorted({_status(item).value for item in area_evidence}))
            or EvidenceStatus.NOT_VERIFIED.value
        )
        lines.append(f"- **{area}:** {statuses}")

    lines.extend(["", "## Findings", ""])
    if not report.findings:
        lines.append("No findings are recorded on current evidence.")
    for finding in report.findings:
        lines.extend(_markdown_finding(finding))

    lines.extend(["", "## Source Register", ""])
    for item in report.source_register:
        lines.extend(_markdown_evidence(item))

    lines.extend(["", "## Limitations", ""])
    if report.limitations:
        lines.extend(f"- {limitation}" for limitation in report.limitations)
    else:
        lines.append(
            "- This report is local analyst work product and is limited to recorded sources."
        )

    lines.extend(["", "## Next Manual Checks", ""])
    if report.next_manual_checks:
        lines.extend(f"- {check}" for check in report.next_manual_checks)
    else:
        lines.append("- Review candidate matches before relying on them.")

    return "\n".join(lines) + "\n"


def render_html(report: Report) -> str:
    html = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>Company Risk Review: {escape(report.target.name)}</title>",
        "</head>",
        "<body>",
        f"<h1>Company Risk Review: {escape(report.target.name)}</h1>",
        "<p>This local report summarizes OSINT review notes on current evidence. Candidate matches require review and are not presented as confirmed findings.</p>",
        "<h2>Target</h2>",
        "<ul>",
        f"<li><strong>Name:</strong> {escape(report.target.name)}</li>",
        f"<li><strong>Jurisdiction:</strong> {escape(report.target.jurisdiction or 'Not specified')}</li>",
        f"<li><strong>Domain:</strong> {escape(report.target.domain or 'Not specified')}</li>",
    ]
    for key, value in report.target.identifiers.items():
        html.append(
            f"<li><strong>Identifier {escape(key)}:</strong> {escape(value)}</li>"
        )
    html.extend(["</ul>", "<h2>Coverage</h2>", "<ul>"])
    for area in report.coverage:
        area_evidence = [item for item in report.source_register if item.area == area]
        statuses = (
            ", ".join(sorted({_status(item).value for item in area_evidence}))
            or EvidenceStatus.NOT_VERIFIED.value
        )
        html.append(f"<li><strong>{escape(area)}:</strong> {escape(statuses)}</li>")
    html.extend(["</ul>", "<h2>Findings</h2>"])
    if report.findings:
        for finding in report.findings:
            html.extend(_html_finding(finding))
    else:
        html.append("<p>No findings are recorded on current evidence.</p>")

    html.extend(["<h2>Source Register</h2>", "<ul>"])
    for item in report.source_register:
        html.extend(_html_evidence(item))
    html.extend(["</ul>", "<h2>Limitations</h2>", "<ul>"])
    if report.limitations:
        html.extend(
            f"<li>{escape(limitation)}</li>" for limitation in report.limitations
        )
    else:
        html.append(
            "<li>This report is local analyst work product and is limited to recorded sources.</li>"
        )
    html.extend(["</ul>", "<h2>Next Manual Checks</h2>", "<ul>"])
    if report.next_manual_checks:
        html.extend(f"<li>{escape(check)}</li>" for check in report.next_manual_checks)
    else:
        html.append("<li>Review candidate matches before relying on them.</li>")
    html.extend(["</ul>", "</body>", "</html>"])
    return "\n".join(html) + "\n"


def _markdown_finding(finding: Finding) -> list[str]:
    language = STATUS_LANGUAGE[EvidenceStatus(finding.status)]
    return [
        f"### {finding.id}: {finding.area}",
        "",
        f"- **Severity:** {finding.severity}",
        f"- **Status:** {language}",
        f"- **Assessment:** On current evidence, {finding.reason} This requires review before external use.",
        f"- **Evidence IDs:** {', '.join(finding.evidence_ids)}",
        "",
    ]


def _markdown_evidence(item: EvidenceItem) -> list[str]:
    lines = [
        f"- **{item.id}** ({item.area})",
        f"  - Status: {STATUS_LANGUAGE[_status(item)]}",
        f"  - Source type: {item.source_type}",
        f"  - Value: {item.value}",
        f"  - Collector: {item.collector}",
    ]
    if item.source_url:
        lines.append(f"  - Source URL: {item.source_url}")
    if item.retrieved_at:
        lines.append(f"  - Retrieved at: {item.retrieved_at}")
    if item.note:
        lines.append(f"  - Note: {item.note}")
    return lines


def _html_finding(finding: Finding) -> list[str]:
    language = STATUS_LANGUAGE[EvidenceStatus(finding.status)]
    return [
        "<section>",
        f"<h3>{escape(finding.id)}: {escape(finding.area)}</h3>",
        "<ul>",
        f"<li><strong>Severity:</strong> {escape(finding.severity)}</li>",
        f"<li><strong>Status:</strong> {escape(language)}</li>",
        f"<li><strong>Assessment:</strong> On current evidence, {escape(finding.reason)} This requires review before external use.</li>",
        f"<li><strong>Evidence IDs:</strong> {escape(', '.join(finding.evidence_ids))}</li>",
        "</ul>",
        "</section>",
    ]


def _html_evidence(item: EvidenceItem) -> list[str]:
    detail = [
        f"Status: {escape(STATUS_LANGUAGE[_status(item)])}",
        f"Source type: {escape(item.source_type)}",
        f"Value: {escape(item.value)}",
        f"Collector: {escape(item.collector)}",
    ]
    if item.source_url:
        detail.append(
            f'Source URL: <a href="{escape(item.source_url)}">{escape(item.source_url)}</a>'
        )
    if item.retrieved_at:
        detail.append(f"Retrieved at: {escape(str(item.retrieved_at))}")
    if item.note:
        detail.append(f"Note: {escape(item.note)}")
    return [
        f"<li><strong>{escape(item.id)}</strong> ({escape(item.area)})",
        "<ul>",
        *(f"<li>{line}</li>" for line in detail),
        "</ul>",
        "</li>",
    ]


def _status(item: EvidenceItem) -> EvidenceStatus:
    return EvidenceStatus(item.status)
