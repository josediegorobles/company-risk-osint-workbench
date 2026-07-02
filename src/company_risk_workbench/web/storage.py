from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Callable
from uuid import uuid4

from filelock import FileLock

from company_risk_workbench.core.models import (
    EvidenceItem,
    EvidenceStatus,
    Finding,
    Report,
    TargetProfile,
)


DATA_DIR_ENV = "CRW_DATA_DIR"
DEFAULT_COVERAGE = (
    "Identity and registration",
    "Domain and web presence",
    "Public records",
    "Adverse media review",
    "Sanctions and watchlists",
)


def runs_dir() -> Path:
    if configured := os.environ.get(DATA_DIR_ENV):
        return Path(configured).expanduser()
    return Path.cwd() / "runs"


def new_run_id(company_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", company_name.lower()).strip("-") or "review"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"{stamp}-{slug[:40]}-{uuid4().hex[:8]}"


def run_path(run_id: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", run_id):
        raise ValueError("invalid run id")
    return runs_dir() / run_id / "run.json"


def save_report(run_id: str, report: Report) -> None:
    path = run_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _report_lock(path):
        _write_report_atomic(path, report)


def load_report(run_id: str) -> Report:
    path = run_path(run_id)
    with _report_lock(path):
        return _load_report_unlocked(path)


def update_report(run_id: str, update: Callable[[Report], Report]) -> Report:
    path = run_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _report_lock(path):
        updated = update(_load_report_unlocked(path))
        _write_report_atomic(path, updated)
    return updated


def list_runs() -> list[tuple[str, Report]]:
    root = runs_dir()
    if not root.exists():
        return []

    runs: list[tuple[str, Report]] = []
    for path in sorted(root.glob("*/run.json"), reverse=True):
        try:
            with _report_lock(path):
                runs.append((path.parent.name, _load_report_unlocked(path)))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return runs


def _report_lock(path: Path) -> FileLock:
    return FileLock(str(path.parent / "run.json.lock"))


def _load_report_unlocked(path: Path) -> Report:
    return report_from_dict(json.loads(path.read_text(encoding="utf-8")))


def _write_report_atomic(path: Path, report: Report) -> None:
    tmp_path = path.parent / "run.json.tmp"
    tmp_path.write_text(report.to_json(), encoding="utf-8")
    os.replace(tmp_path, path)


def report_from_dict(data: dict) -> Report:
    target = TargetProfile(**data["target"])
    evidence = [EvidenceItem(**item) for item in data.get("source_register", [])]
    findings = [Finding(**item) for item in data.get("findings", [])]
    return Report(
        target=target,
        coverage=data.get("coverage", DEFAULT_COVERAGE),
        findings=findings,
        source_register=evidence,
        limitations=data.get("limitations", ()),
        next_manual_checks=data.get("next_manual_checks", ()),
    )


def create_report(
    *,
    company_name: str,
    jurisdiction: str | None,
    domain: str | None,
    identifiers: dict[str, str],
) -> Report:
    return Report.build(
        target=TargetProfile(
            name=company_name,
            jurisdiction=jurisdiction,
            domain=domain,
            identifiers=identifiers,
        ),
        coverage=DEFAULT_COVERAGE,
        evidence=[],
        findings=[],
        limitations=(
            "This local workspace contains analyst-entered notes and recorded sources only.",
            "Candidate matches require manual review before external use.",
        ),
        next_manual_checks=(
            "Record source URLs and notes for any candidate matches.",
            "Confirm identity before treating similarly named records as relevant.",
        ),
    )


def replace_evidence(report: Report, replacement: EvidenceItem) -> Report:
    source_register = [
        replacement if item.id == replacement.id else item
        for item in report.source_register
    ]
    return Report(
        target=report.target,
        coverage=report.coverage,
        findings=report.findings,
        source_register=source_register,
        limitations=report.limitations,
        next_manual_checks=report.next_manual_checks,
    )


def add_evidence(report: Report, evidence: EvidenceItem) -> Report:
    return upsert_evidence(report, evidence)


def upsert_evidence(report: Report, evidence: EvidenceItem) -> Report:
    source_register = [
        item for item in report.source_register if item.id != evidence.id
    ]
    if evidence.status != EvidenceStatus.NOT_VERIFIED:
        source_register = [
            item
            for item in source_register
            if not (
                item.area == evidence.area
                and item.status == EvidenceStatus.NOT_VERIFIED
                and (
                    item.id.startswith("not-verified-")
                    or item.id.startswith("research-gap-")
                    or item.id.startswith("research-task-")
                )
            )
        ]
    source_register.append(evidence)

    coverage = list(report.coverage)
    if evidence.area not in coverage:
        coverage.append(evidence.area)

    return Report(
        target=report.target,
        coverage=coverage,
        findings=report.findings,
        source_register=source_register,
        limitations=report.limitations,
        next_manual_checks=report.next_manual_checks,
    )
