from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from io import StringIO
import json
import re
from typing import Any, Iterable, Mapping, Sequence
from xml.etree import ElementTree

from company_risk_workbench.core import EvidenceItem, EvidenceStatus, TargetProfile

try:  # pragma: no cover - exercised through behavior, availability is environment-specific.
    from rapidfuzz import fuzz
except Exception:  # pragma: no cover
    fuzz = None  # type: ignore[assignment]


AREA = "sanctions"
COLLECTOR = "sanctions"
SOURCE_TYPE = "official_sanctions_list_candidate"
DEFAULT_FUZZY_THRESHOLD = 85.0


@dataclass(frozen=True)
class SourceMetadata:
    key: str
    label: str
    url: str


EU_CONSOLIDATED_SOURCE = SourceMetadata(
    key="eu",
    label="EU Consolidated Financial Sanctions List",
    url="https://data.europa.eu/data/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions?locale=en",
)
OFAC_SDN_SOURCE = SourceMetadata(
    key="ofac",
    label="OFAC Specially Designated Nationals (SDN) List",
    url="https://sanctionslist.ofac.treas.gov/Home/SdnList",
)
UN_CONSOLIDATED_SOURCE = SourceMetadata(
    key="un",
    label="UN Security Council Consolidated List",
    url="https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list",
)
SANCTIONS_SOURCE_METADATA: Mapping[str, SourceMetadata] = {
    EU_CONSOLIDATED_SOURCE.key: EU_CONSOLIDATED_SOURCE,
    OFAC_SDN_SOURCE.key: OFAC_SDN_SOURCE,
    UN_CONSOLIDATED_SOURCE.key: UN_CONSOLIDATED_SOURCE,
}


@dataclass(frozen=True)
class SanctionsListContent:
    source_key: str
    content: str | bytes
    content_type: str | None = None
    retrieved_at: datetime | str | None = None
    source_url: str | None = None


@dataclass(frozen=True)
class _CandidateName:
    name: str
    reason: str


def collect_sanctions_evidence(
    target: TargetProfile | str,
    sources: Sequence[SanctionsListContent],
    *,
    fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
) -> list[EvidenceItem]:
    query_name = (
        target.name if isinstance(target, TargetProfile) else str(target).strip()
    )
    if not query_name:
        raise ValueError("target name is required")

    evidence: list[EvidenceItem] = []
    seen_ids: set[str] = set()
    for source in sources:
        metadata = _metadata_for(source.source_key)
        names = extract_sanctions_names(
            source.content, content_type=source.content_type
        )
        for candidate in _matching_candidates(
            query_name, names, threshold=fuzzy_threshold
        ):
            evidence_id = _evidence_id(query_name, metadata.key, candidate.name)
            if evidence_id in seen_ids:
                continue
            seen_ids.add(evidence_id)
            evidence.append(
                EvidenceItem(
                    id=evidence_id,
                    area=AREA,
                    source_type=SOURCE_TYPE,
                    value=_evidence_value(
                        matched_name=candidate.name,
                        source_list=metadata.label,
                        query_name=query_name,
                        reason=candidate.reason,
                    ),
                    source_url=source.source_url or metadata.url,
                    retrieved_at=source.retrieved_at,
                    collector=COLLECTOR,
                    status=EvidenceStatus.CANDIDATE_MATCH,
                    note="Candidate sanctions/watchlist name match only; human review is required before confirmation.",
                )
            )

    return sorted(evidence, key=lambda item: item.id)


def extract_sanctions_names(
    content: str | bytes, *, content_type: str | None = None
) -> list[str]:
    text = _decode_content(content)
    kind = _detect_content_type(text, content_type)
    if kind == "json":
        names = _extract_json_names(text)
    elif kind == "xml":
        names = _extract_xml_names(text)
    elif kind == "csv":
        names = _extract_csv_names(text)
    else:
        names = _extract_text_names(text)
    return _dedupe_preserve_order(names)


def _metadata_for(source_key: str) -> SourceMetadata:
    key = source_key.strip().lower()
    try:
        return SANCTIONS_SOURCE_METADATA[key]
    except KeyError as exc:
        supported = ", ".join(sorted(SANCTIONS_SOURCE_METADATA))
        raise ValueError(
            f"unsupported sanctions source {source_key!r}; expected one of: {supported}"
        ) from exc


def _matching_candidates(
    query_name: str,
    list_names: Sequence[str],
    *,
    threshold: float,
) -> Iterable[_CandidateName]:
    normalized_query = _normalize(query_name)
    for list_name in list_names:
        normalized_list_name = _normalize(list_name)
        if not normalized_list_name:
            continue
        if fuzz is not None:
            score = float(fuzz.token_set_ratio(normalized_query, normalized_list_name))
            if score >= threshold:
                yield _CandidateName(
                    name=list_name,
                    reason=f"RapidFuzz token_set_ratio score {score:.1f} meets threshold {threshold:.1f}",
                )
        elif (
            normalized_query in normalized_list_name
            or normalized_list_name in normalized_query
        ):
            yield _CandidateName(
                name=list_name,
                reason="case-insensitive contains match; RapidFuzz is not available",
            )


def _evidence_value(
    *, matched_name: str, source_list: str, query_name: str, reason: str
) -> str:
    return (
        f"matched_name={matched_name}; "
        f"source_list={source_list}; "
        f"query_name={query_name}; "
        f"reason={reason}"
    )


def _evidence_id(query_name: str, source_key: str, matched_name: str) -> str:
    digest = sha256(
        "|".join((_normalize(query_name), source_key, _normalize(matched_name))).encode(
            "utf-8"
        )
    ).hexdigest()[:12]
    return f"ev-sanctions-{source_key}-{_slug(query_name)}-{digest}"


def _decode_content(content: str | bytes) -> str:
    if isinstance(content, bytes):
        return content.decode("utf-8-sig")
    return content


def _detect_content_type(text: str, content_type: str | None) -> str:
    normalized = (content_type or "").lower()
    if "json" in normalized:
        return "json"
    if "xml" in normalized:
        return "xml"
    if "csv" in normalized or "comma-separated" in normalized:
        return "csv"

    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "json"
    if stripped.startswith("<"):
        return "xml"
    first_line = stripped.splitlines()[0] if stripped.splitlines() else ""
    if "," in first_line:
        return "csv"
    return "text"


def _extract_json_names(text: str) -> list[str]:
    data = json.loads(text)
    names: list[str] = []

    def visit(value: Any, parent_key: str = "") -> None:
        if isinstance(value, Mapping):
            composite_parts: list[str] = []
            for key, nested in value.items():
                key_text = str(key)
                if _is_name_key(key_text) and isinstance(nested, str):
                    names.append(nested)
                if _is_person_name_part_key(key_text) and isinstance(nested, str):
                    composite_parts.append(nested)
                visit(nested, key_text)
            if len(composite_parts) >= 2:
                names.append(" ".join(composite_parts))
        elif isinstance(value, list):
            for item in value:
                visit(item, parent_key)
        elif isinstance(value, str) and _is_name_key(parent_key):
            names.append(value)

    visit(data)
    return names


def _extract_xml_names(text: str) -> list[str]:
    root = ElementTree.fromstring(text)
    names: list[str] = []
    for element in root.iter():
        for key, value in element.attrib.items():
            clean_value = value.strip()
            if clean_value and _is_name_key(key):
                names.append(clean_value)

        children = list(element)
        if not children:
            tag = _local_name(element.tag)
            value = (element.text or "").strip()
            if value and _is_name_key(tag):
                names.append(value)
            continue

        parts: list[str] = []
        for child in children:
            tag = _local_name(child.tag)
            value = (child.text or "").strip()
            if _is_person_name_part_key(tag) and value and value.lower() != "na":
                parts.append(value)
        if len(parts) >= 2:
            names.append(" ".join(parts))
    return names


def _extract_csv_names(text: str) -> list[str]:
    sample = text[:2048]
    try:
        has_header = csv.Sniffer().has_header(sample)
    except csv.Error:
        has_header = True

    names: list[str] = []
    stream = StringIO(text)
    if has_header:
        reader = csv.DictReader(stream)
        for row in reader:
            names.extend(_names_from_csv_row(row))
    else:
        reader = csv.reader(stream)
        for row in reader:
            if len(row) >= 2 and row[1].strip():
                names.append(row[1].strip())
    return names


def _names_from_csv_row(row: Mapping[str, str | None]) -> list[str]:
    names: list[str] = []
    parts: list[str] = []
    for key, value in row.items():
        clean = (value or "").strip()
        if not clean:
            continue
        if _is_name_key(key):
            names.append(clean)
        if _is_person_name_part_key(key):
            parts.append(clean)
    if len(parts) >= 2:
        names.append(" ".join(parts))
    return names


def _extract_text_names(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _is_name_key(key: str) -> bool:
    if _is_person_name_part_key(key):
        return False
    normalized = _normalize_key(key)
    return (
        normalized in {"name", "sdnname", "fullname", "wholename", "alias", "aka"}
        or normalized.endswith("name")
        or "alias" in normalized
    )


def _is_person_name_part_key(key: str) -> bool:
    normalized = _normalize_key(key)
    return normalized in {
        "firstname",
        "first",
        "secondname",
        "second",
        "thirdname",
        "third",
        "fourthname",
        "fourth",
        "lastname",
        "last",
    }


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _normalize(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "target"


def _dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        clean = " ".join(value.split())
        key = _normalize(clean)
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(clean)
    return result
