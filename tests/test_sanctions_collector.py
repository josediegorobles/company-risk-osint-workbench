from __future__ import annotations

import unittest

from company_risk_workbench.collectors import sanctions
from company_risk_workbench.collectors.sanctions import (
    EU_CONSOLIDATED_SOURCE,
    OFAC_SDN_SOURCE,
    UN_CONSOLIDATED_SOURCE,
    SanctionsListContent,
    collect_sanctions_evidence,
    extract_sanctions_names,
)
from company_risk_workbench.core import (
    EvidenceItem,
    EvidenceStatus,
    Finding,
    Report,
    TargetProfile,
)


class _FakeFuzz:
    @staticmethod
    def token_set_ratio(query: str, candidate: str) -> float:
        if "acme widgets" in query and "acme widgets" in candidate:
            return 91.0
        return 0.0


class SanctionsCollectorTests(unittest.TestCase):
    def test_fuzzy_matches_are_candidate_evidence_only(self) -> None:
        target = TargetProfile(name="Fictional Acme Widgets Ltd")
        previous_fuzz = sanctions.fuzz
        try:
            sanctions.fuzz = _FakeFuzz()
            evidence = collect_sanctions_evidence(
                target,
                [
                    SanctionsListContent(
                        source_key="eu",
                        content="<root><entity><NAME>Acme Widgets Limited</NAME></entity></root>",
                        content_type="xml",
                        retrieved_at="2026-06-22T10:00:00Z",
                    )
                ],
                fuzzy_threshold=80,
            )
        finally:
            sanctions.fuzz = previous_fuzz

        self.assertEqual(len(evidence), 1)
        item = evidence[0]
        self.assertEqual(item.status, EvidenceStatus.CANDIDATE_MATCH)
        self.assertEqual(item.collector, "sanctions")
        self.assertIn("matched_name=Acme Widgets Limited", item.value)
        self.assertIn(f"source_list={EU_CONSOLIDATED_SOURCE.label}", item.value)
        self.assertIn("query_name=Fictional Acme Widgets Ltd", item.value)
        self.assertIn("score", item.value)
        self.assertNotEqual(item.status, EvidenceStatus.HUMAN_CONFIRMED)

    def test_collector_does_not_create_confirmed_finding(self) -> None:
        target = TargetProfile(name="Fictional Northwind Traders")
        evidence = collect_sanctions_evidence(
            target,
            [
                SanctionsListContent(
                    source_key="ofac",
                    content="uid,sdn_name,sdn_type\n1,Northwind Traders,Entity\n",
                    content_type="csv",
                )
            ],
            fuzzy_threshold=75,
        )

        finding = Finding.from_evidence(
            id="finding-sanctions-review",
            area="sanctions",
            severity="high",
            reason="a similar name appears on an official sanctions list.",
            evidence_ids=[evidence[0].id],
            source_register=evidence,
        )
        report = Report.build(
            target=target,
            coverage=["sanctions"],
            evidence=evidence,
            findings=[finding],
        )

        self.assertEqual(finding.status, EvidenceStatus.CANDIDATE_MATCH)
        self.assertEqual(report.findings[0].status, EvidenceStatus.CANDIDATE_MATCH)
        self.assertTrue(
            all(item.status != EvidenceStatus.HUMAN_CONFIRMED for item in evidence)
        )

    def test_candidate_false_positive_can_be_rejected_by_core_status_model(
        self,
    ) -> None:
        rejected = collect_sanctions_evidence(
            "Fictional Globex LLC",
            [
                SanctionsListContent(
                    source_key="un",
                    content='{"entries": [{"name": "Fictional Globex LLC"}]}',
                    content_type="json",
                )
            ],
            fuzzy_threshold=70,
        )[0]
        rejected = EvidenceItem(
            id=rejected.id,
            area=rejected.area,
            source_type=rejected.source_type,
            value=rejected.value,
            source_url=rejected.source_url,
            retrieved_at=rejected.retrieved_at,
            collector=rejected.collector,
            status=EvidenceStatus.REJECTED_FALSE_POSITIVE,
            note="Analyst rejected after comparing identifiers.",
        )

        finding = Finding.from_evidence(
            id="finding-sanctions-rejected",
            area="sanctions",
            severity="high",
            reason="the candidate was rejected after review.",
            evidence_ids=[rejected.id],
            source_register=[rejected],
        )

        self.assertEqual(finding.status, EvidenceStatus.REJECTED_FALSE_POSITIVE)

    def test_evidence_ids_are_stable_and_deterministic_for_target_and_source(
        self,
    ) -> None:
        source = SanctionsListContent(
            source_key="un",
            content='{"entries": [{"name": "Example Shipping Company"}]}',
            content_type="json",
        )

        first = collect_sanctions_evidence(
            "Example Shipping Co", [source], fuzzy_threshold=70
        )
        second = collect_sanctions_evidence(
            "Example Shipping Co", [source], fuzzy_threshold=70
        )

        self.assertEqual([item.id for item in first], [item.id for item in second])
        self.assertTrue(first[0].id.startswith("ev-sanctions-un-example-shipping-co-"))
        self.assertEqual(first[0].source_url, UN_CONSOLIDATED_SOURCE.url)

    def test_extracts_names_from_supported_injected_formats(self) -> None:
        self.assertIn(
            "OFAC Test Entity",
            extract_sanctions_names(
                "uid,sdn_name,sdn_type\n1,OFAC Test Entity,Entity\n",
                content_type="csv",
            ),
        )
        self.assertIn(
            "UN Test Person",
            extract_sanctions_names(
                '{"entries": [{"name": "UN Test Person"}]}',
                content_type="json",
            ),
        )
        self.assertIn(
            "EU Test Entity",
            extract_sanctions_names(
                '<root><entity><nameAlias wholeName="EU Test Entity" /></entity></root>',
                content_type="xml",
            ),
        )
        self.assertIn(
            "Plain Text Watchlist Name",
            extract_sanctions_names("Plain Text Watchlist Name\n", content_type="text"),
        )
        self.assertEqual(OFAC_SDN_SOURCE.key, "ofac")

    def test_fallback_matching_uses_case_insensitive_contains_without_rapidfuzz(
        self,
    ) -> None:
        previous_fuzz = sanctions.fuzz
        try:
            sanctions.fuzz = None
            evidence = collect_sanctions_evidence(
                "Acme Widgets",
                [
                    SanctionsListContent(
                        source_key="eu",
                        content="ACME WIDGETS INTERNATIONAL HOLDINGS\n",
                        content_type="text",
                    )
                ],
            )
        finally:
            sanctions.fuzz = previous_fuzz

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].status, EvidenceStatus.CANDIDATE_MATCH)
        self.assertIn("case-insensitive contains match", evidence[0].value)


if __name__ == "__main__":
    unittest.main()
