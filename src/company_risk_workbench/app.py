from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from . import __version__
from .web import handlers


def create_app(
    *, external_token: str | None = None, external_bind_warning: bool = False
) -> FastAPI:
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
                return PlainTextResponse(
                    "missing or invalid X-CRW-Token", status_code=401
                )
        return await call_next(request)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        return await handlers.index(
            request,
            external_bind_warning=app.state.external_bind_warning,
        )

    @app.post("/reviews")
    async def create_review(request: Request):
        return await handlers.create_review(request)

    @app.get("/reviews/{run_id}", response_class=HTMLResponse)
    async def review_dashboard(request: Request, run_id: str):
        return await handlers.review_dashboard(
            request,
            run_id,
            external_bind_warning=app.state.external_bind_warning,
        )

    @app.post("/reviews/{run_id}/evidence")
    async def create_evidence(run_id: str, request: Request):
        return await handlers.create_evidence(run_id, request)

    @app.post("/reviews/{run_id}/collect/domain")
    async def run_domain_collection(run_id: str):
        return await handlers.run_domain_collection(run_id)

    @app.post("/reviews/{run_id}/research-tasks")
    async def add_research_tasks(run_id: str):
        return await handlers.add_research_tasks_to_review(run_id)

    @app.post("/reviews/{run_id}/sanctions-cache/import")
    async def import_sanctions_cache(run_id: str, request: Request):
        return await handlers.import_sanctions_cache(run_id, request)

    @app.post("/reviews/{run_id}/collect/sanctions-cache")
    async def run_cached_sanctions_collection(run_id: str):
        return await handlers.run_cached_sanctions_collection(run_id)

    @app.get("/reviews/{run_id}/evidence/{evidence_id}", response_class=HTMLResponse)
    async def evidence_detail(request: Request, run_id: str, evidence_id: str):
        return await handlers.evidence_detail(
            request,
            run_id,
            evidence_id,
            external_bind_warning=app.state.external_bind_warning,
        )

    @app.post("/reviews/{run_id}/evidence/{evidence_id}")
    async def update_evidence(run_id: str, evidence_id: str, request: Request):
        return await handlers.update_evidence(run_id, evidence_id, request)

    @app.get("/reviews/{run_id}/export/json")
    async def export_json(run_id: str):
        return await handlers.export_json(run_id)

    @app.get("/reviews/{run_id}/export/markdown")
    async def export_markdown(run_id: str):
        return await handlers.export_markdown(run_id)

    @app.get("/reviews/{run_id}/export/html")
    async def export_html(run_id: str):
        return await handlers.export_html(run_id)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app
