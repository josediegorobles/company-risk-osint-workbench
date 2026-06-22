from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import ipaddress
import re
from typing import Any, Iterable, Sequence
from urllib.parse import urlparse

from company_risk_workbench.core import EvidenceItem, EvidenceStatus, TargetProfile


DEFAULT_RESEARCH_AREAS = (
    "registry",
    "news",
    "litigation",
    "insolvency",
    "reputation",
    "sanctions verification",
    "official notices",
)

_AREA_TITLES = {
    "registry": "Corporate registry and identity checks",
    "news": "News and adverse media review",
    "litigation": "Litigation and court-index review",
    "insolvency": "Insolvency, restructuring, and bankruptcy notices",
    "reputation": "Public reputation and consumer/market conduct signals",
    "sanctions verification": "Sanctions and watchlist verification",
    "official notices": "Official gazette, procurement, and regulatory notices",
}

_GENERIC_SOURCE_CATEGORIES = {
    "registry": (
        "Official company register for the jurisdiction",
        "Official beneficial ownership or filings portal where legally public",
        "Company website legal notice or imprint",
    ),
    "news": (
        "Reputable news archives",
        "Business press",
        "Local-language media relevant to the operating jurisdiction",
    ),
    "litigation": (
        "Official court search portals or court calendars",
        "Regulator enforcement pages",
        "Public legal databases that permit manual lookup",
    ),
    "insolvency": (
        "Official insolvency register",
        "Court insolvency notices",
        "Government gazette insolvency announcements",
    ),
    "reputation": (
        "Regulator warning pages",
        "Consumer authority notices",
        "Credible review or complaint platforms with source URLs",
    ),
    "sanctions verification": (
        "Official sanctions lists from relevant authorities",
        "UN Security Council sanctions list",
        "Jurisdiction-specific consolidated sanctions search portals",
    ),
    "official notices": (
        "Government gazette",
        "Public procurement portals",
        "Regulator announcements and penalty notices",
    ),
}

_SPANISH_EU_SOURCE_CATEGORIES = {
    "registry": (
        "Registro Mercantil / registradores public company data",
        "BORME company acts and filings notices",
        "Company website aviso legal, CIF/NIF, and domain ownership clues",
        "European e-Justice / EU business register access points where applicable",
    ),
    "news": (
        "Spanish national and regional news archives",
        "EU and Spanish business press",
        "Local-language adverse-media searches using Spanish risk terms",
    ),
    "litigation": (
        "CENDOJ court decision search",
        "Spanish regulator enforcement pages such as CNMV, CNMC, AEPD, and Banco de Espana",
        "EU court and regulator decision databases where relevant",
    ),
    "insolvency": (
        "Registro Publico Concursal",
        "BORME insolvency and creditor notices",
        "BOE official insolvency notices",
    ),
    "reputation": (
        "Spanish consumer authority notices",
        "CNMC/CNMV/AEPD warning or sanction pages",
        "Credible review or complaint platforms with source URLs",
    ),
    "sanctions verification": (
        "EU Sanctions Map and consolidated EU financial sanctions list",
        "UN Security Council sanctions list",
        "Spanish official sanctions-related authority notices where applicable",
    ),
    "official notices": (
        "BOE official gazette",
        "BORME commercial registry gazette",
        "Plataforma de Contratacion del Sector Publico",
        "EU TED procurement notices where applicable",
    ),
}

_RISK_TERMS = {
    "news": ("fraud", "corruption", "investigation", "scandal", "fine", "complaint"),
    "litigation": ("lawsuit", "court", "judgment", "claim", "enforcement"),
    "insolvency": ("insolvency", "bankruptcy", "administration", "creditors"),
    "reputation": ("reviews", "complaints", "warning", "consumer complaints"),
    "sanctions verification": ("sanctions", "watchlist", "asset freeze", "OFAC", "EU sanctions"),
    "official notices": ("official notice", "gazette", "public procurement", "penalty"),
}

_SPANISH_RISK_TERMS = {
    "news": ("fraude", "corrupcion", "investigacion", "multa", "denuncia"),
    "litigation": ("demanda", "sentencia", "procedimiento", "sancion"),
    "insolvency": ("concurso de acreedores", "insolvencia", "liquidacion"),
    "reputation": ("reclamaciones", "quejas", "advertencia", "consumo"),
    "sanctions verification": ("sanciones", "lista de sanciones", "congelacion de activos"),
    "official notices": ("BOE", "BORME", "contratacion publica", "licitacion"),
}


@dataclass(frozen=True)
class ResearchTask:
    id: str
    area: str
    title: str
    purpose: str
    search_phrases: Sequence[str]
    source_categories: Sequence[str]
    evidence_paths: Sequence[str]
    status: EvidenceStatus = EvidenceStatus.NOT_VERIFIED
    note: str = (
        "Manual research task only. Do not infer absence of adverse information "
        "until an analyst records completed searches and supporting evidence."
    )

    def __post_init__(self) -> None:
        for field_name in ("id", "area", "title", "purpose"):
            value = str(getattr(self, field_name)).strip()
            if not value:
                raise ValueError(f"research task {field_name} is required")
            object.__setattr__(self, field_name, value)
        object.__setattr__(self, "search_phrases", _clean_sequence(self.search_phrases))
        object.__setattr__(self, "source_categories", _clean_sequence(self.source_categories))
        object.__setattr__(self, "evidence_paths", _clean_sequence(self.evidence_paths))
        object.__setattr__(self, "status", EvidenceStatus(self.status))

    def to_dict(self) -> dict[str, Any]:
        return {
            "area": self.area,
            "evidence_paths": list(self.evidence_paths),
            "id": self.id,
            "note": self.note,
            "purpose": self.purpose,
            "search_phrases": list(self.search_phrases),
            "source_categories": list(self.source_categories),
            "status": self.status.value,
            "title": self.title,
        }


def generate_research_tasks(target: TargetProfile) -> tuple[ResearchTask, ...]:
    """Generate offline manual research tasks for a target.

    The returned tasks are prompts for analyst work. They intentionally avoid
    scraping or search-engine access and begin as not_verified.
    """

    is_spanish_or_eu = _is_spanish_or_eu(target)
    source_categories = (
        _SPANISH_EU_SOURCE_CATEGORIES if is_spanish_or_eu else _GENERIC_SOURCE_CATEGORIES
    )
    tasks = []
    for area in DEFAULT_RESEARCH_AREAS:
        phrases = _search_phrases_for_area(target, area, spanish_or_eu=is_spanish_or_eu)
        tasks.append(
            ResearchTask(
                id=f"task-{_slug(area)}",
                area=area,
                title=_AREA_TITLES[area],
                purpose=_purpose_for_area(area),
                search_phrases=phrases,
                source_categories=source_categories[area],
                evidence_paths=_evidence_paths_for_area(area),
            )
        )
    return tuple(tasks)


def not_verified_evidence_for_incomplete_tasks(
    tasks: Sequence[ResearchTask],
    *,
    completed_task_ids: Iterable[str] = (),
    completed_areas: Iterable[str] = (),
) -> tuple[EvidenceItem, ...]:
    """Represent uncompleted research tasks as not_verified evidence gaps."""

    completed_task_id_set = {task_id.strip() for task_id in completed_task_ids if task_id.strip()}
    completed_area_set = {area.strip().lower() for area in completed_areas if area.strip()}
    gaps = []
    for task in tasks:
        if task.id in completed_task_id_set or task.area.lower() in completed_area_set:
            continue
        gaps.append(
            EvidenceItem(
                id=f"research-gap-{_slug(task.area)}",
                area=task.area,
                source_type="manual_research_task",
                value=f"Manual research task pending: {task.title}.",
                source_url=None,
                retrieved_at=None,
                collector="research_tasks",
                status=EvidenceStatus.NOT_VERIFIED,
                note=(
                    "No completed search has been recorded for this area. "
                    "Do not treat this as a clean result or absence of bad news."
                ),
            )
        )
    return tuple(gaps)


def manual_url_note_to_evidence(
    *,
    target: TargetProfile,
    area: str,
    url: str,
    note: str,
    status: EvidenceStatus | str = EvidenceStatus.CANDIDATE_MATCH,
    retrieved_at: datetime | str | None = None,
    source_type: str = "manual_public_url",
    collector: str = "manual_research",
    evidence_id: str | None = None,
) -> EvidenceItem:
    """Turn an analyst-provided public URL and note into traceable evidence."""

    normalized_url = _public_http_url(url)
    normalized_area = area.strip()
    normalized_note = note.strip()
    if not normalized_area:
        raise ValueError("area is required")
    if not normalized_note:
        raise ValueError("note is required")

    normalized_status = EvidenceStatus(status)
    if normalized_status in {
        EvidenceStatus.OBSERVED_FACT,
        EvidenceStatus.HUMAN_CONFIRMED,
        EvidenceStatus.REJECTED_FALSE_POSITIVE,
    }:
        raise ValueError("manual URL evidence should use candidate_match or not_verified status")

    return EvidenceItem(
        id=evidence_id or f"manual-{_slug(normalized_area)}-{_slug(normalized_url)[:40]}",
        area=normalized_area,
        source_type=source_type,
        value=f"{target.name}: {normalized_note}",
        source_url=normalized_url,
        retrieved_at=retrieved_at,
        collector=collector,
        status=normalized_status,
        note=(
            "Analyst-provided public URL requires review; entity match and "
            "interpretation are not verified by this helper."
        ),
    )


def _search_phrases_for_area(
    target: TargetProfile,
    area: str,
    *,
    spanish_or_eu: bool,
) -> tuple[str, ...]:
    names = [target.name, *target.identifiers.values()]
    if target.domain:
        names.append(target.domain)

    phrases = [f'"{name}"' for name in names]
    if area == "registry":
        phrases.extend(f'"{target.name}" {term}' for term in ("registry", "company register"))
        if spanish_or_eu:
            phrases.extend(
                f'"{target.name}" {term}'
                for term in ("Registro Mercantil", "BORME", "CIF", "NIF")
            )
        return _dedupe(phrases)

    risk_terms = list(_RISK_TERMS[area])
    if spanish_or_eu:
        risk_terms.extend(_SPANISH_RISK_TERMS[area])
    phrases.extend(f'"{target.name}" {term}' for term in risk_terms)

    if target.jurisdiction:
        phrases.append(f'"{target.name}" "{target.jurisdiction}"')
    return _dedupe(phrases)


def _purpose_for_area(area: str) -> str:
    purposes = {
        "registry": (
            "Confirm legal identity, registration identifiers, status, address, directors, "
            "and filings only from official or clearly attributable public sources."
        ),
        "news": (
            "Identify candidate adverse-media items and separate target matches from "
            "same-name or affiliate mentions."
        ),
        "litigation": (
            "Identify candidate civil, court-index, administrative, or regulatory proceedings "
            "that may relate to the target."
        ),
        "insolvency": (
            "Check whether official public insolvency, restructuring, liquidation, or "
            "creditor notices exist for the target."
        ),
        "reputation": (
            "Capture public reputation signals that are material, attributable, and sourced, "
            "without treating unverified complaints as facts."
        ),
        "sanctions verification": (
            "Verify candidate sanctions or watchlist matches against official sources and "
            "record false-positive resolution separately."
        ),
        "official notices": (
            "Review government gazettes, procurement records, and regulator notices for "
            "public actions involving the target."
        ),
    }
    return purposes[area]


def _evidence_paths_for_area(area: str) -> tuple[str, ...]:
    return (
        f"source_register.{_slug(area)}",
        f"findings.{_slug(area)}",
        f"next_manual_checks.{_slug(area)}",
    )


def _is_spanish_or_eu(target: TargetProfile) -> bool:
    jurisdiction = (target.jurisdiction or "").casefold()
    identifiers = " ".join(f"{key} {value}" for key, value in target.identifiers.items()).casefold()
    return bool(
        re.search(
            r"\b(spain|spanish|espana|european union|eu|union europea)\b",
            f"{jurisdiction} {identifiers}",
        )
    )


def _public_http_url(url: str) -> str:
    normalized = url.strip()
    parsed = urlparse(normalized)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("url must be an absolute http(s) public URL")
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValueError("url must not point to localhost or private local hosts")
    try:
        host_ip = ipaddress.ip_address(host)
    except ValueError:
        host_ip = None
    if host_ip and not host_ip.is_global:
        raise ValueError("url must not point to localhost or private local hosts")
    return normalized


def _clean_sequence(values: Sequence[str]) -> tuple[str, ...]:
    cleaned = tuple(value.strip() for value in values if value.strip())
    if not cleaned:
        raise ValueError("research task sequences must not be empty")
    return cleaned


def _dedupe(values: Iterable[str]) -> tuple[str, ...]:
    seen = set()
    result = []
    for value in values:
        normalized = value.strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return tuple(result)


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "item"
