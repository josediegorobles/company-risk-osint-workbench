from __future__ import annotations

import unittest

from company_risk_workbench.core import (
    EvidenceItem,
    EvidenceStatus,
    Report,
    TargetProfile,
    build_coverage_matrix,
)


def _evidence(id: str, area: str, status: EvidenceStatus) -> EvidenceItem:
    return EvidenceItem(
        id=id,
        area=area,
        source_type="test_fixture",
        value=f"{area} fixture",
        source_url=None,
        retrieved_at=None,
        collector="test",
        status=status,
    )


class CoverageMatrixTests(unittest.TestCase):
    def test_area_with_only_not_verified_is_not_started(self) -> None:
        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["registry"],
            evidence=[],
            findings=[],
        )

        row = build_coverage_matrix(report)[0]

        self.assertEqual(row["area"], "registry")
        self.assertEqual(row["state"], "not_started")
        self.assertEqual(row["counts"][EvidenceStatus.NOT_VERIFIED.value], 1)
        self.assertEqual(row["counts"][EvidenceStatus.CANDIDATE_MATCH.value], 0)

    def test_candidate_evidence_needs_review(self) -> None:
        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["sanctions"],
            evidence=[
                _evidence("ev-candidate", "sanctions", EvidenceStatus.CANDIDATE_MATCH),
            ],
            findings=[],
        )

        row = build_coverage_matrix(report)[0]

        self.assertEqual(row["state"], "needs_review")
        self.assertEqual(row["counts"][EvidenceStatus.CANDIDATE_MATCH.value], 1)

    def test_confirmed_evidence_has_confirmed_evidence(self) -> None:
        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["ownership"],
            evidence=[
                _evidence("ev-confirmed", "ownership", EvidenceStatus.HUMAN_CONFIRMED),
            ],
            findings=[],
        )

        row = build_coverage_matrix(report)[0]

        self.assertEqual(row["state"], "has_confirmed_evidence")
        self.assertEqual(row["counts"][EvidenceStatus.HUMAN_CONFIRMED.value], 1)

    def test_rejected_only_evidence_is_rejected_only(self) -> None:
        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["adverse media"],
            evidence=[
                _evidence(
                    "ev-rejected",
                    "adverse media",
                    EvidenceStatus.REJECTED_FALSE_POSITIVE,
                ),
            ],
            findings=[],
        )

        row = build_coverage_matrix(report)[0]

        self.assertEqual(row["state"], "rejected_only")
        self.assertEqual(row["counts"][EvidenceStatus.REJECTED_FALSE_POSITIVE.value], 1)

    def test_mixed_evidence_counts_each_status_and_keeps_review_needed(self) -> None:
        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["litigation"],
            evidence=[
                _evidence("ev-observed", "litigation", EvidenceStatus.OBSERVED_FACT),
                _evidence("ev-candidate", "litigation", EvidenceStatus.CANDIDATE_MATCH),
                _evidence(
                    "ev-rejected",
                    "litigation",
                    EvidenceStatus.REJECTED_FALSE_POSITIVE,
                ),
            ],
            findings=[],
        )

        row = build_coverage_matrix(report)[0]

        self.assertEqual(row["state"], "needs_review")
        self.assertEqual(row["total"], 3)
        self.assertEqual(row["counts"][EvidenceStatus.NOT_VERIFIED.value], 0)
        self.assertEqual(row["counts"][EvidenceStatus.CANDIDATE_MATCH.value], 1)
        self.assertEqual(row["counts"][EvidenceStatus.OBSERVED_FACT.value], 1)
        self.assertEqual(row["counts"][EvidenceStatus.HUMAN_CONFIRMED.value], 0)
        self.assertEqual(row["counts"][EvidenceStatus.REJECTED_FALSE_POSITIVE.value], 1)


if __name__ == "__main__":
    unittest.main()
