from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from company_risk_workbench.core import (  # noqa: E402
    EvidenceItem,
    Finding,
    Report,
    TargetProfile,
    render_html,
    render_markdown,
)


EXAMPLES_DIR = ROOT / "examples"
INPUT_PATH = EXAMPLES_DIR / "fictional_company_input.json"
MARKDOWN_PATH = EXAMPLES_DIR / "fictional_company_report.md"
HTML_PATH = EXAMPLES_DIR / "fictional_company_report.html"


def _load_report_fixture(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_report(data: dict[str, Any]) -> Report:
    target = TargetProfile(**data["target"])
    evidence = [EvidenceItem(**item) for item in data["evidence"]]
    findings = [
        Finding.from_evidence(source_register=evidence, **finding)
        for finding in data.get("findings", [])
    ]
    return Report.build(
        target=target,
        coverage=data["coverage"],
        evidence=evidence,
        findings=findings,
        limitations=data.get("limitations", []),
        next_manual_checks=data.get("next_manual_checks", []),
    )


def main() -> None:
    report = _build_report(_load_report_fixture(INPUT_PATH))
    MARKDOWN_PATH.write_text(render_markdown(report), encoding="utf-8")
    HTML_PATH.write_text(render_html(report), encoding="utf-8")


if __name__ == "__main__":
    main()
