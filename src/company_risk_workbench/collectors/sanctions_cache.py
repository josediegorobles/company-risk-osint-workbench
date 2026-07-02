from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Iterable

from company_risk_workbench.collectors.sanctions import (
    SANCTIONS_SOURCE_METADATA,
    SanctionsListContent,
    SourceMetadata,
    collect_sanctions_evidence,
    extract_sanctions_names,
)
from company_risk_workbench.core import EvidenceItem, EvidenceStatus, TargetProfile
from company_risk_workbench.web.storage import runs_dir


CACHE_RELATIVE_PATH = Path("runs") / "cache" / "sanctions"
DATA_CACHE_RELATIVE_PATH = Path("cache") / "sanctions"
CONTENT_FILENAME = "content.bin"
METADATA_FILENAME = "metadata.json"


@dataclass(frozen=True)
class SanctionsCacheEntry:
    source_key: str
    label: str
    source_url: str
    retrieved_at: str
    sha256: str
    byte_length: int
    record_count: int | None
    content_type: str | None
    status: str
    content_path: Path
    metadata_path: Path


@dataclass(frozen=True)
class SanctionsSourceCacheStatus:
    source_key: str
    label: str
    source_url: str
    status: str
    retrieved_at: str | None = None
    sha256: str | None = None
    byte_length: int | None = None
    record_count: int | None = None
    content_type: str | None = None


def cache_root(root: Path | None = None) -> Path:
    if root is not None:
        return root / CACHE_RELATIVE_PATH
    return runs_dir() / DATA_CACHE_RELATIVE_PATH


def import_cached_source(
    *,
    source_key: str,
    content: str | bytes,
    content_type: str | None = None,
    retrieved_at: datetime | str | None = None,
    root: Path | None = None,
) -> SanctionsCacheEntry:
    metadata = _metadata_for(source_key)
    raw_content = content.encode("utf-8") if isinstance(content, str) else content
    if not raw_content:
        raise ValueError("sanctions source content is required")

    retrieved = _serialize_retrieved_at(retrieved_at)
    digest = sha256(raw_content).hexdigest()
    record_count = _derive_record_count(raw_content, content_type=content_type)
    source_dir = _source_cache_dir(metadata.key, root=root)
    source_dir.mkdir(parents=True, exist_ok=True)

    content_path = source_dir / CONTENT_FILENAME
    metadata_path = source_dir / METADATA_FILENAME
    content_path.write_bytes(raw_content)
    metadata_path.write_text(
        json.dumps(
            {
                "byte_length": len(raw_content),
                "content_filename": CONTENT_FILENAME,
                "content_type": _clean_optional(content_type),
                "label": metadata.label,
                "record_count": record_count,
                "retrieved_at": retrieved,
                "sha256": digest,
                "source_key": metadata.key,
                "source_url": metadata.url,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return _entry_from_paths(metadata_path, content_path)


def list_cache_entries(*, root: Path | None = None) -> list[SanctionsCacheEntry]:
    entries: list[SanctionsCacheEntry] = []
    for source in sorted(SANCTIONS_SOURCE_METADATA.values(), key=lambda item: item.key):
        metadata_path = _source_cache_dir(source.key, root=root) / METADATA_FILENAME
        content_path = _source_cache_dir(source.key, root=root) / CONTENT_FILENAME
        if not metadata_path.exists() or not content_path.exists():
            continue
        try:
            entries.append(_entry_from_paths(metadata_path, content_path))
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
    return entries


def list_source_cache_statuses(
    *, root: Path | None = None
) -> list[SanctionsSourceCacheStatus]:
    entries_by_key = {
        entry.source_key: entry for entry in list_cache_entries(root=root)
    }
    statuses: list[SanctionsSourceCacheStatus] = []
    for source in sorted(SANCTIONS_SOURCE_METADATA.values(), key=lambda item: item.key):
        entry = entries_by_key.get(source.key)
        if entry is None:
            statuses.append(
                SanctionsSourceCacheStatus(
                    source_key=source.key,
                    label=source.label,
                    source_url=source.url,
                    status="not_cached",
                )
            )
            continue
        statuses.append(
            SanctionsSourceCacheStatus(
                source_key=entry.source_key,
                label=entry.label,
                source_url=entry.source_url,
                status=entry.status,
                retrieved_at=entry.retrieved_at,
                sha256=entry.sha256,
                byte_length=entry.byte_length,
                record_count=entry.record_count,
                content_type=entry.content_type,
            )
        )
    return statuses


def read_cached_source(
    source_key: str, *, root: Path | None = None
) -> SanctionsListContent:
    metadata = _metadata_for(source_key)
    source_dir = _source_cache_dir(metadata.key, root=root)
    metadata_path = source_dir / METADATA_FILENAME
    content_path = source_dir / CONTENT_FILENAME
    if not metadata_path.exists() or not content_path.exists():
        raise FileNotFoundError(f"sanctions source {metadata.key!r} is not cached")

    entry = _entry_from_paths(metadata_path, content_path)
    content = content_path.read_bytes()
    if sha256(content).hexdigest() != entry.sha256:
        raise ValueError(
            f"cached sanctions source {metadata.key!r} failed sha256 verification"
        )
    return SanctionsListContent(
        source_key=entry.source_key,
        content=content,
        content_type=entry.content_type,
        retrieved_at=entry.retrieved_at,
        source_url=entry.source_url,
    )


def read_all_cached_sources(*, root: Path | None = None) -> list[SanctionsListContent]:
    return [
        read_cached_source(entry.source_key, root=root)
        for entry in list_cache_entries(root=root)
    ]


def match_target_against_cached_lists(
    target: TargetProfile | str,
    *,
    fuzzy_threshold: float | None = None,
    root: Path | None = None,
) -> list[EvidenceItem]:
    sources = read_all_cached_sources(root=root)
    kwargs = {}
    if fuzzy_threshold is not None:
        kwargs["fuzzy_threshold"] = fuzzy_threshold
    evidence_items = collect_sanctions_evidence(target, sources, **kwargs)
    return [_force_candidate_match(item) for item in evidence_items]


def available_sources() -> Iterable[SourceMetadata]:
    return tuple(sorted(SANCTIONS_SOURCE_METADATA.values(), key=lambda item: item.key))


def _force_candidate_match(item: EvidenceItem) -> EvidenceItem:
    if item.status == EvidenceStatus.CANDIDATE_MATCH:
        return item
    return EvidenceItem(
        id=item.id,
        area=item.area,
        source_type=item.source_type,
        value=item.value,
        source_url=item.source_url,
        retrieved_at=item.retrieved_at,
        collector=item.collector,
        status=EvidenceStatus.CANDIDATE_MATCH,
        note=item.note,
    )


def _entry_from_paths(metadata_path: Path, content_path: Path) -> SanctionsCacheEntry:
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    source_key = str(data["source_key"])
    metadata = _metadata_for(source_key)
    if content_path.name != str(data.get("content_filename", CONTENT_FILENAME)):
        raise ValueError(f"unexpected cache content path for {source_key!r}")
    return SanctionsCacheEntry(
        source_key=metadata.key,
        label=str(data.get("label") or metadata.label),
        source_url=str(data.get("source_url") or metadata.url),
        retrieved_at=str(data["retrieved_at"]),
        sha256=str(data["sha256"]),
        byte_length=int(data["byte_length"]),
        record_count=data.get("record_count"),
        content_type=data.get("content_type"),
        status="cached",
        content_path=content_path,
        metadata_path=metadata_path,
    )


def _derive_record_count(content: bytes, *, content_type: str | None) -> int | None:
    try:
        return len(extract_sanctions_names(content, content_type=content_type))
    except Exception:
        return None


def _metadata_for(source_key: str) -> SourceMetadata:
    key = source_key.strip().lower()
    try:
        return SANCTIONS_SOURCE_METADATA[key]
    except KeyError as exc:
        supported = ", ".join(sorted(SANCTIONS_SOURCE_METADATA))
        raise ValueError(
            f"unsupported sanctions source {source_key!r}; expected one of: {supported}"
        ) from exc


def _serialize_retrieved_at(value: datetime | str | None) -> str:
    if value is None:
        value = datetime.now(timezone.utc)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    clean = value.strip()
    if not clean:
        raise ValueError("retrieved_at cannot be blank")
    return clean


def _source_cache_dir(source_key: str, *, root: Path | None) -> Path:
    metadata = _metadata_for(source_key)
    return cache_root(root=root) / metadata.key


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None
