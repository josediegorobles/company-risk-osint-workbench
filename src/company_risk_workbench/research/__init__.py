"""Manual OSINT research task generation."""

from .tasks import (
    DEFAULT_RESEARCH_AREAS,
    ResearchTask,
    generate_research_tasks,
    manual_url_note_to_evidence,
    not_verified_evidence_for_incomplete_tasks,
)

__all__ = [
    "DEFAULT_RESEARCH_AREAS",
    "ResearchTask",
    "generate_research_tasks",
    "manual_url_note_to_evidence",
    "not_verified_evidence_for_incomplete_tasks",
]
