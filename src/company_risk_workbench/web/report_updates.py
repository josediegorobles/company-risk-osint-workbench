from __future__ import annotations

from company_risk_workbench.core.models import EvidenceItem, EvidenceStatus, Report
from company_risk_workbench.research.tasks import ResearchTask, generate_research_tasks
from company_risk_workbench.web.storage import upsert_evidence


def upsert_all(report: Report, evidence_items: list[EvidenceItem]) -> Report:
    updated = report
    for evidence in evidence_items:
        updated = upsert_evidence(updated, evidence)
    return updated


def add_research_tasks(report: Report) -> Report:
    updated = report
    for task in generate_research_tasks(report.target):
        updated = upsert_evidence(updated, evidence_from_research_task(task))
    return updated


def evidence_from_research_task(task: ResearchTask) -> EvidenceItem:
    return EvidenceItem(
        id=f"research-task-{task.id}",
        area=task.area,
        source_type="manual_research_task",
        value=f"{task.title}. Search phrases: {'; '.join(task.search_phrases)}",
        source_url=None,
        retrieved_at=None,
        collector="research_tasks",
        status=EvidenceStatus.NOT_VERIFIED,
        note=(
            f"{task.purpose} Suggested source categories: "
            f"{'; '.join(task.source_categories)}. {task.note}"
        ),
    )
