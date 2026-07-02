from __future__ import annotations

from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from company_risk_workbench import __version__
from company_risk_workbench.collectors.sanctions_cache import (
    available_sources,
    list_source_cache_statuses,
)
from company_risk_workbench.core.coverage import build_coverage_matrix
from company_risk_workbench.core.models import EvidenceStatus, Report
from company_risk_workbench.core.reporting import STATUS_LANGUAGE


TEMPLATE_DIR = Path(__file__).parents[1] / "templates"
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

STATUS_HELP = {
    status.value: language
    for status, language in STATUS_LANGUAGE.items()
}

STATUS_OPTIONS = (
    EvidenceStatus.CANDIDATE_MATCH,
    EvidenceStatus.HUMAN_CONFIRMED,
    EvidenceStatus.REJECTED_FALSE_POSITIVE,
    EvidenceStatus.OBSERVED_FACT,
    EvidenceStatus.NOT_VERIFIED,
)


def render_index(
    request: Request,
    *,
    runs: list[tuple[str, Report]],
    external_bind_warning: bool,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "external_bind_warning": external_bind_warning,
            "page": "index",
            "runs": runs,
            "version": __version__,
        },
    )


def render_dashboard(
    request: Request,
    *,
    report: Report,
    run_id: str,
    external_bind_warning: bool,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "coverage_matrix": build_coverage_matrix(report),
            "dashboard_counts": dashboard_counts(report),
            "external_bind_warning": external_bind_warning,
            "page": "dashboard",
            "report": report,
            "run_id": run_id,
            "sanctions_cache_sources": available_sources(),
            "sanctions_cache_statuses": list_source_cache_statuses(),
            "status_help": STATUS_HELP,
            "status_options": STATUS_OPTIONS,
            "version": __version__,
        },
    )


def render_evidence_detail(
    request: Request,
    *,
    report: Report,
    run_id: str,
    evidence_id: str,
    external_bind_warning: bool,
) -> HTMLResponse:
    evidence = report.evidence_by_id.get(evidence_id)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "evidence": evidence,
            "external_bind_warning": external_bind_warning,
            "page": "evidence",
            "report": report,
            "run_id": run_id,
            "status_help": STATUS_HELP,
            "status_options": STATUS_OPTIONS,
            "version": __version__,
        },
    )


def dashboard_counts(report: Report) -> dict[str, int]:
    return {
        "candidate": sum(
            1
            for item in report.source_register
            if item.status == EvidenceStatus.CANDIDATE_MATCH
        ),
        "evidence": len(report.source_register),
        "findings": len(report.findings),
    }
