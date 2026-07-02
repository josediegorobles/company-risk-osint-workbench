from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from . import __version__
from .collectors.domain_security import collect_domain_security_evidence
from .collectors.sanctions_cache import (
    available_sources,
    import_cached_source,
    list_source_cache_statuses,
    match_target_against_cached_lists,
)
from .core.coverage import build_coverage_matrix
from .core.models import EvidenceItem, EvidenceStatus
from .core.reporting import STATUS_LANGUAGE, render_html, render_markdown
from .research.tasks import generate_research_tasks
from .web.storage import (
    add_evidence,
    create_report,
    list_runs,
    load_report,
    new_run_id,
    replace_evidence,
    save_report,
    update_report,
    upsert_evidence,
)

TEMPLATE_DIR = Path(__file__).parent / "templates"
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


def create_app(*, external_token: str | None = None, external_bind_warning: bool = False) -> FastAPI:
    app = FastAPI(
        title="Company Risk OSINT Workbench",
        version=__version__,
        description="Local-only company OSINT due diligence workbench.",
    )
    app.state.external_token = external_token
    app.state.external_bind_warning = external_bind_warning

    @app.middleware("http")
    async def require_external_token(request: Request, call_next):
        if request.url.path != "/healthz" and app.state.external_token:
            if request.headers.get("X-CRW-Token") != app.state.external_token:
                return PlainTextResponse("missing or invalid X-CRW-Token", status_code=401)
        return await call_next(request)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "page": "index",
                "runs": list_runs(),
                "version": __version__,
                "external_bind_warning": app.state.external_bind_warning,
            },
        )

    @app.post("/reviews")
    async def create_review(request: Request) -> RedirectResponse:
        form = await _read_form(request)
        company_name = str(form.get("company_name", "")).strip()
        if not company_name:
            raise HTTPException(status_code=400, detail="company name is required")

        identifiers = _parse_identifiers(str(form.get("identifiers", "")))
        report = create_report(
            company_name=company_name,
            jurisdiction=str(form.get("jurisdiction", "")).strip() or None,
            domain=str(form.get("domain", "")).strip() or None,
            identifiers=identifiers,
        )
        run_id = new_run_id(company_name)
        save_report(run_id, report)
        return RedirectResponse(f"/reviews/{run_id}", status_code=303)

    @app.get("/reviews/{run_id}", response_class=HTMLResponse)
    async def review_dashboard(request: Request, run_id: str) -> HTMLResponse:
        report = _load_or_404(run_id)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "coverage_matrix": build_coverage_matrix(report),
                "dashboard_counts": _dashboard_counts(report),
                "page": "dashboard",
                "report": report,
                "run_id": run_id,
                "sanctions_cache_sources": available_sources(),
                "sanctions_cache_statuses": list_source_cache_statuses(),
                "status_help": STATUS_HELP,
                "status_options": STATUS_OPTIONS,
                "version": __version__,
                "external_bind_warning": app.state.external_bind_warning,
            },
        )

    @app.post("/reviews/{run_id}/evidence")
    async def create_evidence(run_id: str, request: Request) -> RedirectResponse:
        form = await _read_form(request)
        area = str(form.get("area", "")).strip()
        value = str(form.get("value", "")).strip()
        if not area or not value:
            raise HTTPException(status_code=400, detail="area and value are required")

        evidence = EvidenceItem(
            id=f"ev-{uuid4().hex[:10]}",
            area=area,
            source_type=str(form.get("source_type", "")).strip() or "manual_note",
            value=value,
            source_url=str(form.get("source_url", "")).strip() or None,
            retrieved_at=datetime.now(timezone.utc),
            collector="manual web entry",
            status=EvidenceStatus(str(form.get("status", EvidenceStatus.CANDIDATE_MATCH.value))),
            note=str(form.get("note", "")).strip() or None,
        )
        _update_or_404(run_id, lambda current: add_evidence(current, evidence))
        return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)

    @app.post("/reviews/{run_id}/collect/domain")
    async def run_domain_collection(run_id: str) -> RedirectResponse:
        report = _load_or_404(run_id)
        if not report.target.domain:
            raise HTTPException(status_code=400, detail="domain is required before running domain checks")

        try:
            evidence_items = collect_domain_security_evidence(report.target.domain)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        _update_or_404(run_id, lambda current: _upsert_all(current, evidence_items))
        return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)

    @app.post("/reviews/{run_id}/research-tasks")
    async def add_research_tasks(run_id: str) -> RedirectResponse:
        report = _load_or_404(run_id)
        tasks = generate_research_tasks(report.target)

        def add_tasks(current):
            updated = current
            for task in tasks:
                evidence = EvidenceItem(
                    id=f"research-task-{task.id}",
                    area=task.area,
                    source_type="manual_research_task",
                    value=(
                        f"{task.title}. Search phrases: "
                        f"{'; '.join(task.search_phrases)}"
                    ),
                    source_url=None,
                    retrieved_at=None,
                    collector="research_tasks",
                    status=EvidenceStatus.NOT_VERIFIED,
                    note=(
                        f"{task.purpose} Suggested source categories: "
                        f"{'; '.join(task.source_categories)}. {task.note}"
                    ),
                )
                updated = upsert_evidence(updated, evidence)
            return updated

        _update_or_404(run_id, add_tasks)
        return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)

    @app.post("/reviews/{run_id}/sanctions-cache/import")
    async def import_sanctions_cache(run_id: str, request: Request) -> RedirectResponse:
        _load_or_404(run_id)
        form = await _read_form(request)
        content = str(form.get("content", ""))
        if not content.strip():
            raise HTTPException(status_code=400, detail="sanctions source content is required")

        try:
            import_cached_source(
                source_key=str(form.get("source_key", "")),
                content=content,
                content_type=str(form.get("content_type", "")).strip() or None,
                retrieved_at=str(form.get("retrieved_at", "")).strip() or None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return RedirectResponse(f"/reviews/{run_id}#sanctions-cache", status_code=303)

    @app.post("/reviews/{run_id}/collect/sanctions-cache")
    async def run_cached_sanctions_collection(run_id: str) -> RedirectResponse:
        report = _load_or_404(run_id)
        try:
            evidence_items = match_target_against_cached_lists(report.target)
        except (OSError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        _update_or_404(run_id, lambda current: _upsert_all(current, evidence_items))
        return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)

    @app.get("/reviews/{run_id}/evidence/{evidence_id}", response_class=HTMLResponse)
    async def evidence_detail(request: Request, run_id: str, evidence_id: str) -> HTMLResponse:
        report = _load_or_404(run_id)
        evidence = report.evidence_by_id.get(evidence_id)
        if evidence is None:
            raise HTTPException(status_code=404, detail="evidence not found")
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "evidence": evidence,
                "page": "evidence",
                "report": report,
                "run_id": run_id,
                "status_help": STATUS_HELP,
                "status_options": STATUS_OPTIONS,
                "version": __version__,
                "external_bind_warning": app.state.external_bind_warning,
            },
        )

    @app.post("/reviews/{run_id}/evidence/{evidence_id}")
    async def update_evidence(run_id: str, evidence_id: str, request: Request) -> RedirectResponse:
        report = _load_or_404(run_id)
        evidence = report.evidence_by_id.get(evidence_id)
        if evidence is None:
            raise HTTPException(status_code=404, detail="evidence not found")

        form = await _read_form(request)
        replacement = replace(
            evidence,
            status=EvidenceStatus(str(form.get("status", evidence.status.value))),
            note=str(form.get("note", "")).strip() or None,
            value=str(form.get("value", evidence.value)).strip() or evidence.value,
            source_url=str(form.get("source_url", "")).strip() or None,
        )
        _update_or_404(run_id, lambda current: replace_evidence(current, replacement))
        return RedirectResponse(f"/reviews/{run_id}#evidence", status_code=303)

    @app.get("/reviews/{run_id}/export/json")
    async def export_json(run_id: str) -> Response:
        report = _load_or_404(run_id)
        return Response(
            report.to_json(),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
        )

    @app.get("/reviews/{run_id}/export/markdown")
    async def export_markdown(run_id: str) -> PlainTextResponse:
        report = _load_or_404(run_id)
        return PlainTextResponse(
            render_markdown(report),
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.md"'},
        )

    @app.get("/reviews/{run_id}/export/html")
    async def export_html(run_id: str) -> HTMLResponse:
        report = _load_or_404(run_id)
        return HTMLResponse(
            render_html(report),
            headers={"Content-Disposition": f'attachment; filename="{run_id}.html"'},
        )

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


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


def _upsert_all(report, evidence_items):
    updated = report
    for evidence in evidence_items:
        updated = upsert_evidence(updated, evidence)
    return updated


def _parse_identifiers(raw: str) -> dict[str, str]:
    identifiers: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        if "=" in line:
            key, value = line.split("=", 1)
        elif ":" in line:
            key, value = line.split(":", 1)
        else:
            key, value = "identifier", line
        key = key.strip()
        value = value.strip()
        if key and value:
            identifiers[key] = value
    return identifiers


async def _read_form(request: Request) -> dict[str, str]:
    body = (await request.body()).decode("utf-8")
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def _dashboard_counts(report) -> dict[str, int]:
    return {
        "candidate": sum(1 for item in report.source_register if item.status == EvidenceStatus.CANDIDATE_MATCH),
        "evidence": len(report.source_register),
        "findings": len(report.findings),
    }
