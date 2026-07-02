from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
import re
from typing import Any, Mapping, Sequence


class EvidenceStatus(str, Enum):
    OBSERVED_FACT = "observed_fact"
    CANDIDATE_MATCH = "candidate_match"
    HUMAN_CONFIRMED = "human_confirmed"
    REJECTED_FALSE_POSITIVE = "rejected_false_positive"
    NOT_VERIFIED = "not_verified"


def _coerce_status(status: EvidenceStatus | str) -> EvidenceStatus:
    if isinstance(status, EvidenceStatus):
        return status
    return EvidenceStatus(status)


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _serialize_time(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return value


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "area"


@dataclass(frozen=True)
class TargetProfile:
    name: str
    jurisdiction: str | None = None
    domain: str | None = None
    identifiers: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("target name is required")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "jurisdiction", _clean_optional(self.jurisdiction))
        object.__setattr__(self, "domain", _clean_optional(self.domain))
        object.__setattr__(
            self,
            "identifiers",
            {str(key): str(value) for key, value in sorted(self.identifiers.items())},
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "domain": self.domain,
            "identifiers": dict(self.identifiers),
            "jurisdiction": self.jurisdiction,
            "name": self.name,
        }


@dataclass(frozen=True)
class EvidenceItem:
    id: str
    area: str
    source_type: str
    value: str
    source_url: str | None
    retrieved_at: datetime | str | None
    collector: str
    status: EvidenceStatus | str
    note: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("id", "area", "source_type", "value", "collector"):
            if not str(getattr(self, field_name)).strip():
                raise ValueError(f"evidence {field_name} is required")
            object.__setattr__(self, field_name, str(getattr(self, field_name)).strip())
        object.__setattr__(self, "source_url", _clean_optional(self.source_url))
        object.__setattr__(self, "retrieved_at", _serialize_time(self.retrieved_at))
        object.__setattr__(self, "status", _coerce_status(self.status))
        object.__setattr__(self, "note", _clean_optional(self.note))

    @classmethod
    def not_verified(cls, area: str, *, note: str | None = None) -> EvidenceItem:
        normalized_area = area.strip()
        return cls(
            id=f"not-verified-{_slug(normalized_area)}",
            area=normalized_area,
            source_type="manual_review_gap",
            value="No evidence recorded for this area.",
            source_url=None,
            retrieved_at=None,
            collector="workbench",
            status=EvidenceStatus.NOT_VERIFIED,
            note=note or "No source has been verified for this coverage area.",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "area": self.area,
            "collector": self.collector,
            "id": self.id,
            "note": self.note,
            "retrieved_at": self.retrieved_at,
            "source_type": self.source_type,
            "source_url": self.source_url,
            "status": _coerce_status(self.status).value,
            "value": self.value,
        }


@dataclass(frozen=True)
class Finding:
    id: str
    area: str
    severity: str
    status: EvidenceStatus | str
    reason: str
    evidence_ids: Sequence[str]

    def __post_init__(self) -> None:
        for field_name in ("id", "area", "severity", "reason"):
            if not str(getattr(self, field_name)).strip():
                raise ValueError(f"finding {field_name} is required")
            object.__setattr__(self, field_name, str(getattr(self, field_name)).strip())
        evidence_ids = tuple(
            str(evidence_id).strip() for evidence_id in self.evidence_ids
        )
        evidence_ids = tuple(evidence_id for evidence_id in evidence_ids if evidence_id)
        if not evidence_ids:
            raise ValueError("every finding must reference at least one evidence id")
        object.__setattr__(self, "evidence_ids", evidence_ids)
        object.__setattr__(self, "status", _coerce_status(self.status))

    @classmethod
    def from_evidence(
        cls,
        *,
        id: str,
        area: str,
        severity: str,
        reason: str,
        evidence_ids: Sequence[str],
        source_register: Sequence[EvidenceItem],
    ) -> Finding:
        evidence_by_id = {item.id: item for item in source_register}
        missing = [
            evidence_id
            for evidence_id in evidence_ids
            if evidence_id not in evidence_by_id
        ]
        if missing:
            raise ValueError(
                f"finding {id} references unknown evidence ids: {', '.join(missing)}"
            )
        linked_evidence = [evidence_by_id[evidence_id] for evidence_id in evidence_ids]
        return cls(
            id=id,
            area=area,
            severity=severity,
            status=derive_finding_status(linked_evidence),
            reason=reason,
            evidence_ids=evidence_ids,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "area": self.area,
            "evidence_ids": list(self.evidence_ids),
            "id": self.id,
            "reason": self.reason,
            "severity": self.severity,
            "status": _coerce_status(self.status).value,
        }


def derive_finding_status(evidence_items: Sequence[EvidenceItem]) -> EvidenceStatus:
    if not evidence_items:
        return EvidenceStatus.NOT_VERIFIED
    statuses = {item.status for item in evidence_items}
    if statuses == {EvidenceStatus.REJECTED_FALSE_POSITIVE}:
        return EvidenceStatus.REJECTED_FALSE_POSITIVE
    if EvidenceStatus.HUMAN_CONFIRMED in statuses:
        return EvidenceStatus.HUMAN_CONFIRMED
    if EvidenceStatus.CANDIDATE_MATCH in statuses:
        return EvidenceStatus.CANDIDATE_MATCH
    if EvidenceStatus.OBSERVED_FACT in statuses:
        return EvidenceStatus.OBSERVED_FACT
    return EvidenceStatus.NOT_VERIFIED


@dataclass(frozen=True)
class Report:
    target: TargetProfile
    coverage: Sequence[str]
    findings: Sequence[Finding]
    source_register: Sequence[EvidenceItem]
    limitations: Sequence[str] = field(default_factory=tuple)
    next_manual_checks: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        coverage = tuple(area.strip() for area in self.coverage if area.strip())
        source_register = tuple(
            sorted(self.source_register, key=lambda item: (item.area, item.id))
        )
        findings = tuple(sorted(self.findings, key=lambda finding: finding.id))
        object.__setattr__(self, "coverage", coverage)
        object.__setattr__(self, "source_register", source_register)
        object.__setattr__(self, "findings", findings)
        object.__setattr__(self, "limitations", tuple(self.limitations))
        object.__setattr__(self, "next_manual_checks", tuple(self.next_manual_checks))
        self._validate()

    @classmethod
    def build(
        cls,
        *,
        target: TargetProfile,
        coverage: Sequence[str],
        evidence: Sequence[EvidenceItem],
        findings: Sequence[Finding],
        limitations: Sequence[str] | None = None,
        next_manual_checks: Sequence[str] | None = None,
    ) -> Report:
        source_register = list(evidence)
        evidence_areas = {item.area for item in source_register}
        for area in coverage:
            if area not in evidence_areas:
                source_register.append(EvidenceItem.not_verified(area))
        return cls(
            target=target,
            coverage=coverage,
            findings=findings,
            source_register=source_register,
            limitations=limitations or (),
            next_manual_checks=next_manual_checks or (),
        )

    @property
    def evidence_by_id(self) -> dict[str, EvidenceItem]:
        return {item.id: item for item in self.source_register}

    def _validate(self) -> None:
        evidence_by_id = self.evidence_by_id
        if len(evidence_by_id) != len(self.source_register):
            raise ValueError("source register contains duplicate evidence ids")

        for finding in self.findings:
            missing = [
                evidence_id
                for evidence_id in finding.evidence_ids
                if evidence_id not in evidence_by_id
            ]
            if missing:
                raise ValueError(
                    f"finding {finding.id} references unknown evidence ids: {', '.join(missing)}"
                )
            linked_evidence = [
                evidence_by_id[evidence_id] for evidence_id in finding.evidence_ids
            ]
            if finding.status == EvidenceStatus.HUMAN_CONFIRMED and not any(
                item.status == EvidenceStatus.HUMAN_CONFIRMED
                for item in linked_evidence
            ):
                raise ValueError(
                    f"finding {finding.id} cannot be human_confirmed without human_confirmed evidence"
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "coverage": list(self.coverage),
            "findings": [finding.to_dict() for finding in self.findings],
            "limitations": list(self.limitations),
            "next_manual_checks": list(self.next_manual_checks),
            "source_register": [item.to_dict() for item in self.source_register],
            "target": self.target.to_dict(),
        }

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def report_to_json(report: Report, *, indent: int = 2) -> str:
    return report.to_json(indent=indent)
