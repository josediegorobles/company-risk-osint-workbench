from __future__ import annotations

import json
import unittest

from company_risk_workbench.core import (
    EvidenceItem,
    EvidenceStatus,
    Finding,
    Report,
    TargetProfile,
    render_html,
    render_markdown,
)


class CoreReportTests(unittest.TestCase):
    def test_candidate_evidence_remains_candidate_when_deriving_finding(self) -> None:
        evidence = EvidenceItem(
            id="ev-candidate-1",
            area="litigation",
            source_type="search_result",
            value="Similar company name appears in a court index.",
            source_url="https://example.test/court-index",
            retrieved_at="2026-06-22T09:00:00Z",
            collector="fixture",
            status=EvidenceStatus.CANDIDATE_MATCH,
            note="Name similarity only; requires analyst review.",
        )

        finding = Finding.from_evidence(
            id="finding-litigation-candidate",
            area="litigation",
            severity="medium",
            reason="a similar name appears in a public index.",
            evidence_ids=[evidence.id],
            source_register=[evidence],
        )

        self.assertEqual(finding.status, EvidenceStatus.CANDIDATE_MATCH)

        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["litigation"],
            evidence=[evidence],
            findings=[finding],
        )
        markdown = render_markdown(report)

        self.assertIn("Candidate match; requires review before confirmation", markdown)
        self.assertNotIn("Human-confirmed on current evidence", markdown)

    def test_candidate_only_evidence_cannot_support_confirmed_finding(self) -> None:
        evidence = EvidenceItem(
            id="ev-candidate-2",
            area="adverse media",
            source_type="web_search",
            value="Ambiguous mention of a similarly named business.",
            source_url=None,
            retrieved_at=None,
            collector="fixture",
            status="candidate_match",
        )
        finding = Finding(
            id="finding-invalid-confirmed",
            area="adverse media",
            severity="high",
            status=EvidenceStatus.HUMAN_CONFIRMED,
            reason="an ambiguous mention exists.",
            evidence_ids=[evidence.id],
        )

        with self.assertRaisesRegex(ValueError, "cannot be human_confirmed"):
            Report.build(
                target=TargetProfile(name="Fictional Acme Widgets Ltd"),
                coverage=["adverse media"],
                evidence=[evidence],
                findings=[finding],
            )

    def test_every_finding_references_evidence_ids(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one evidence id"):
            Finding(
                id="finding-missing-evidence",
                area="ownership",
                severity="low",
                status=EvidenceStatus.NOT_VERIFIED,
                reason="nothing has been checked.",
                evidence_ids=[],
            )

        finding = Finding(
            id="finding-unknown-evidence",
            area="ownership",
            severity="low",
            status=EvidenceStatus.NOT_VERIFIED,
            reason="nothing has been checked.",
            evidence_ids=["missing-ev"],
        )
        with self.assertRaisesRegex(ValueError, "unknown evidence ids"):
            Report.build(
                target=TargetProfile(name="Fictional Acme Widgets Ltd"),
                coverage=["ownership"],
                evidence=[],
                findings=[finding],
            )

    def test_fictional_fixture_renders_json_markdown_and_html(self) -> None:
        target = TargetProfile(
            name="Fictional Acme Widgets Ltd",
            jurisdiction="Neverland",
            domain="acme-widgets.invalid",
            identifiers={"registration": "NW-12345"},
        )
        evidence = [
            EvidenceItem(
                id="ev-registry-1",
                area="corporate registry",
                source_type="registry_extract",
                value="Fictional Acme Widgets Ltd is listed as active.",
                source_url="https://registry.example.test/acme",
                retrieved_at="2026-06-22T10:00:00Z",
                collector="fixture",
                status=EvidenceStatus.OBSERVED_FACT,
            ),
            EvidenceItem(
                id="ev-media-1",
                area="adverse media",
                source_type="news_search",
                value="One article mentions a similarly named company.",
                source_url="https://news.example.test/item",
                retrieved_at="2026-06-22T10:15:00Z",
                collector="fixture",
                status=EvidenceStatus.CANDIDATE_MATCH,
                note="Entity match is not confirmed.",
            ),
        ]
        findings = [
            Finding.from_evidence(
                id="finding-media-review",
                area="adverse media",
                severity="medium",
                reason="a similarly named company appears in a news item.",
                evidence_ids=["ev-media-1"],
                source_register=evidence,
            )
        ]

        report = Report.build(
            target=target,
            coverage=["corporate registry", "adverse media", "sanctions"],
            evidence=evidence,
            findings=findings,
            limitations=[
                "Fixture data is fictional and not connected to live sources."
            ],
            next_manual_checks=[
                "Resolve whether the media mention refers to the target."
            ],
        )

        report_json = report.to_json()
        markdown = render_markdown(report)
        html = render_html(report)

        parsed = json.loads(report_json)
        self.assertEqual(parsed["target"]["name"], "Fictional Acme Widgets Ltd")
        self.assertEqual(parsed["findings"][0]["evidence_ids"], ["ev-media-1"])
        self.assertTrue(
            any(
                item["status"] == "not_verified" and item["area"] == "sanctions"
                for item in parsed["source_register"]
            )
        )
        self.assertEqual(report_json, report.to_json())
        self.assertIn("# Company Risk Review: Fictional Acme Widgets Ltd", markdown)
        self.assertIn("not_verified", markdown)
        self.assertIn("<html", html)
        self.assertIn("Candidate match; requires review before confirmation", html)


if __name__ == "__main__":
    unittest.main()
