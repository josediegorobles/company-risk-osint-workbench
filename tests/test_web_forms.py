from __future__ import annotations

from datetime import datetime, timezone
import unittest

from company_risk_workbench.core import EvidenceItem, EvidenceStatus
from company_risk_workbench.web.forms import (
    evidence_from_form,
    evidence_replacement_from_form,
    parse_form_body,
    parse_identifiers,
    parse_review_form,
    parse_sanctions_cache_import_form,
)


class WebFormTests(unittest.TestCase):
    def test_parse_form_body_keeps_last_value_and_blank_fields(self) -> None:
        parsed = parse_form_body(b"company_name=Acme&empty=&company_name=Final+Name")

        self.assertEqual(parsed, {"company_name": "Final Name", "empty": ""})

    def test_parse_review_form_strips_fields_and_identifiers(self) -> None:
        parsed = parse_review_form(
            {
                "company_name": " Fictional Acme Widgets Ltd ",
                "jurisdiction": " Spain ",
                "domain": " example.com ",
                "identifiers": "registration=123\nvat: ES123\nfree text id",
            }
        )

        self.assertEqual(parsed.company_name, "Fictional Acme Widgets Ltd")
        self.assertEqual(parsed.jurisdiction, "Spain")
        self.assertEqual(parsed.domain, "example.com")
        self.assertEqual(
            parsed.identifiers,
            {"registration": "123", "vat": "ES123", "identifier": "free text id"},
        )

    def test_parse_identifiers_skips_blank_or_incomplete_lines(self) -> None:
        parsed = parse_identifiers("\nkey=value\nblank=\n:missing-key\nplain\n")

        self.assertEqual(parsed, {"key": "value", "identifier": "plain"})

    def test_evidence_from_form_requires_area_and_value(self) -> None:
        with self.assertRaisesRegex(ValueError, "area and value are required"):
            evidence_from_form(
                {"area": "Identity", "value": "  "},
                evidence_id="ev-test",
                retrieved_at=datetime(2026, 7, 2, tzinfo=timezone.utc),
            )

    def test_evidence_from_form_builds_manual_evidence(self) -> None:
        retrieved_at = datetime(2026, 7, 2, tzinfo=timezone.utc)
        evidence = evidence_from_form(
            {
                "area": " Identity ",
                "value": " Registry note ",
                "status": "observed_fact",
                "source_url": " https://example.test ",
            },
            evidence_id="ev-test",
            retrieved_at=retrieved_at,
        )

        self.assertEqual(evidence.id, "ev-test")
        self.assertEqual(evidence.area, "Identity")
        self.assertEqual(evidence.value, "Registry note")
        self.assertEqual(evidence.status, EvidenceStatus.OBSERVED_FACT)
        self.assertEqual(evidence.source_url, "https://example.test")

    def test_evidence_replacement_from_form_preserves_value_when_blank(self) -> None:
        evidence = EvidenceItem(
            id="ev-test",
            area="Identity",
            source_type="manual_note",
            value="Original",
            source_url=None,
            retrieved_at=None,
            collector="test",
            status=EvidenceStatus.CANDIDATE_MATCH,
        )

        updated = evidence_replacement_from_form(
            evidence,
            {"value": "", "status": "rejected_false_positive", "note": " rejected "},
        )

        self.assertEqual(updated.value, "Original")
        self.assertEqual(updated.status, EvidenceStatus.REJECTED_FALSE_POSITIVE)
        self.assertEqual(updated.note, "rejected")

    def test_parse_sanctions_cache_import_form_requires_content(self) -> None:
        with self.assertRaisesRegex(ValueError, "sanctions source content is required"):
            parse_sanctions_cache_import_form({"content": " "})


if __name__ == "__main__":
    unittest.main()
