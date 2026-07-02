from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Mapping
from urllib.parse import parse_qs

from company_risk_workbench.core.models import EvidenceItem, EvidenceStatus


FormData = Mapping[str, str]


@dataclass(frozen=True)
class ReviewForm:
    company_name: str
    jurisdiction: str | None
    domain: str | None
    identifiers: dict[str, str]


@dataclass(frozen=True)
class SanctionsCacheImportForm:
    source_key: str
    content: str
    content_type: str | None
    retrieved_at: str | None


def parse_form_body(body: bytes) -> dict[str, str]:
    parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def parse_review_form(form: FormData) -> ReviewForm:
    company_name = _clean_required(form, "company_name", "company name is required")
    return ReviewForm(
        company_name=company_name,
        jurisdiction=_clean_optional(form.get("jurisdiction", "")),
        domain=_clean_optional(form.get("domain", "")),
        identifiers=parse_identifiers(form.get("identifiers", "")),
    )


def parse_identifiers(raw: str) -> dict[str, str]:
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


def evidence_from_form(
    form: FormData,
    *,
    evidence_id: str,
    retrieved_at: datetime,
) -> EvidenceItem:
    area = _clean_required(form, "area", "area and value are required")
    value = _clean_required(form, "value", "area and value are required")
    return EvidenceItem(
        id=evidence_id,
        area=area,
        source_type=_clean_optional(form.get("source_type", "")) or "manual_note",
        value=value,
        source_url=_clean_optional(form.get("source_url", "")),
        retrieved_at=retrieved_at,
        collector="manual web entry",
        status=EvidenceStatus(form.get("status", EvidenceStatus.CANDIDATE_MATCH.value)),
        note=_clean_optional(form.get("note", "")),
    )


def evidence_replacement_from_form(
    evidence: EvidenceItem, form: FormData
) -> EvidenceItem:
    return replace(
        evidence,
        status=EvidenceStatus(
            form.get("status", EvidenceStatus(evidence.status).value)
        ),
        note=_clean_optional(form.get("note", "")),
        value=_clean_optional(form.get("value", evidence.value)) or evidence.value,
        source_url=_clean_optional(form.get("source_url", "")),
    )


def parse_sanctions_cache_import_form(form: FormData) -> SanctionsCacheImportForm:
    content = _clean_required(
        form,
        "content",
        "sanctions source content is required",
    )
    return SanctionsCacheImportForm(
        source_key=form.get("source_key", ""),
        content=content,
        content_type=_clean_optional(form.get("content_type", "")),
        retrieved_at=_clean_optional(form.get("retrieved_at", "")),
    )


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def _clean_required(form: FormData, key: str, message: str) -> str:
    clean = _clean_optional(form.get(key, ""))
    if clean is None:
        raise ValueError(message)
    return clean
