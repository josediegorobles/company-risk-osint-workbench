from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response

from company_risk_workbench.collectors.domain_security import (
    collect_domain_security_evidence,
)
from company_risk_workbench.collectors.sanctions_cache import (
    import_cached_source,
    match_target_against_cached_lists,
)
from company_risk_workbench.core.reporting import render_html, render_markdown
from company_risk_workbench.web.forms import (
    evidence_from_form,
    evidence_replacement_from_form,
    parse_form_body,
    parse_review_form,
    parse_sanctions_cache_import_form,
)
from company_risk_workbench.web.report_updates import (
    add_research_tasks,
    upsert_all,
)
from company_risk_workbench.web.storage import (
    add_evidence,
    create_report,
    list_runs,
    load_report,
    new_run_id,
    replace_evidence,
    save_report,
    update_report,
)
from company_risk_workbench.web.views import (
    render_dashboard,
    render_evidence_detail,
    render_index,
)


async def index(request: Request, *, external_bind_warning: bool):
    return render_index(
        request,
        runs=list_runs(),
        external_bind_warning=external_bind_warning,
    )


async def create_review(request: Request) -> RedirectResponse:
    form = await _read_form(request)
    try:
        review_form = parse_review_form(form)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report = create_report(
        company_name=review_form.company_name,
        jurisdiction=review_form.jurisdiction,
        domain=review_form.domain,
        identifiers=review_form.identifiers,
    )
    run_id = new_run_id(review_form.company_name)
    save_report(run_id, report)
    return RedirectResponse(f"/reviews/{run_id}", status_code=303)


async def review_dashboard(
    request: Request, run_id: str, *, external_bind_warning: bool
):
    return render_dashboard(
        request,
        report=_load_or_404(run_id),
        run_id=run_id,
        external_bind_warning=external_bind_warning,
    )


async def create_evidence(run_id: str, request: Request) -> RedirectResponse:
    form = await _read_form(request)
    try:
        evidence = evidence_from_form(
            form,
            evidence_id=f"ev-{uuid4().hex[:10]}",
            retrieved_at=datetime.now(timezone.utc),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _update_or_404(run_id, lambda current: add_evidence(current, evidence))
    return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)


async def run_domain_collection(run_id: str) -> RedirectResponse:
    report = _load_or_404(run_id)
    if not report.target.domain:
        raise HTTPException(
            status_code=400, detail="domain is required before running domain checks"
        )

    try:
        evidence_items = collect_domain_security_evidence(report.target.domain)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _update_or_404(run_id, lambda current: upsert_all(current, evidence_items))
    return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)


async def add_research_tasks_to_review(run_id: str) -> RedirectResponse:
    _load_or_404(run_id)
    _update_or_404(run_id, add_research_tasks)
    return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)


async def import_sanctions_cache(run_id: str, request: Request) -> RedirectResponse:
    _load_or_404(run_id)
    form = await _read_form(request)
    try:
        import_form = parse_sanctions_cache_import_form(form)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        import_cached_source(
            source_key=import_form.source_key,
            content=import_form.content,
            content_type=import_form.content_type,
            retrieved_at=import_form.retrieved_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RedirectResponse(f"/reviews/{run_id}#sanctions-cache", status_code=303)


async def run_cached_sanctions_collection(run_id: str) -> RedirectResponse:
    report = _load_or_404(run_id)
    try:
        evidence_items = match_target_against_cached_lists(report.target)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _update_or_404(run_id, lambda current: upsert_all(current, evidence_items))
    return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)


async def evidence_detail(
    request: Request, run_id: str, evidence_id: str, *, external_bind_warning: bool
):
    report = _load_or_404(run_id)
    if evidence_id not in report.evidence_by_id:
        raise HTTPException(status_code=404, detail="evidence not found")
    return render_evidence_detail(
        request,
        report=report,
        run_id=run_id,
        evidence_id=evidence_id,
        external_bind_warning=external_bind_warning,
    )


async def update_evidence(
    run_id: str, evidence_id: str, request: Request
) -> RedirectResponse:
    report = _load_or_404(run_id)
    evidence = report.evidence_by_id.get(evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="evidence not found")

    form = await _read_form(request)
    try:
        replacement = evidence_replacement_from_form(evidence, form)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _update_or_404(run_id, lambda current: replace_evidence(current, replacement))
    return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)


async def export_json(run_id: str) -> Response:
    report = _load_or_404(run_id)
    return Response(
        report.to_json(),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
    )


async def export_markdown(run_id: str) -> PlainTextResponse:
    report = _load_or_404(run_id)
    return PlainTextResponse(
        render_markdown(report),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.md"'},
    )


async def export_html(run_id: str):
    report = _load_or_404(run_id)
    return Response(
        render_html(report),
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.html"'},
    )


def _load_or_404(run_id: str):
    try:
        return load_report(run_id)
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail="review not found") from None


def _update_or_404(run_id: str, update):
    try:
        return update_report(run_id, update)
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail="review not found") from None


async def _read_form(request: Request) -> dict[str, str]:
    return parse_form_body(await request.body())
