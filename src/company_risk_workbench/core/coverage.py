from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from .models import EvidenceItem, EvidenceStatus, Report


COVERAGE_STATUS_ORDER = (
    EvidenceStatus.NOT_VERIFIED,
    EvidenceStatus.CANDIDATE_MATCH,
    EvidenceStatus.OBSERVED_FACT,
    EvidenceStatus.HUMAN_CONFIRMED,
    EvidenceStatus.REJECTED_FALSE_POSITIVE,
)

COVERAGE_STATE_LABELS = {
    "not_started": "Not started",
    "needs_review": "Needs review",
    "has_observed_evidence": "Has observed evidence",
    "has_confirmed_evidence": "Has confirmed evidence",
    "rejected_only": "Rejected only",
}


def build_coverage_matrix(report: Report) -> list[dict[str, Any]]:
    evidence_by_area: dict[str, list[EvidenceItem]] = defaultdict(list)
    for item in report.source_register:
        evidence_by_area[item.area].append(item)

    areas = list(report.coverage)
    covered = set(areas)
    areas.extend(sorted(area for area in evidence_by_area if area not in covered))

    rows: list[dict[str, Any]] = []
    for area in areas:
        counts = Counter(item.status for item in evidence_by_area.get(area, ()))
        status_counts = {
            status.value: counts.get(status, 0) for status in COVERAGE_STATUS_ORDER
        }
        state = _coverage_state(status_counts)
        rows.append(
            {
                "area": area,
                "counts": status_counts,
                "state": state,
                "state_label": COVERAGE_STATE_LABELS[state],
                "total": sum(status_counts.values()),
            }
        )
    return rows


def _coverage_state(counts: dict[str, int]) -> str:
    if counts[EvidenceStatus.HUMAN_CONFIRMED.value] > 0:
        return "has_confirmed_evidence"
    if counts[EvidenceStatus.CANDIDATE_MATCH.value] > 0:
        return "needs_review"
    if counts[EvidenceStatus.OBSERVED_FACT.value] > 0:
        return "has_observed_evidence"
    if counts[EvidenceStatus.REJECTED_FALSE_POSITIVE.value] > 0:
        return "rejected_only"
    return "not_started"
