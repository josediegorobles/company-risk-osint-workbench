from __future__ import annotations

import unittest

from company_risk_workbench.core import EvidenceItem, EvidenceStatus
from company_risk_workbench.web.storage import add_evidence, create_report, upsert_evidence


class StorageWorkflowTests(unittest.TestCase):
    def test_added_evidence_removes_initial_not_verified_gap_for_same_area(self) -> None:
        report = create_report(
            company_name="Fictional Acme Widgets Ltd",
            jurisdiction="Spain",
            domain="example.com",
            identifiers={},
        )
        self.assertIn(
            "not-verified-identity-and-registration",
            {item.id for item in report.source_register},
        )

        evidence = EvidenceItem(
            id="ev-registry-observed",
            area="Identity and registration",
            source_type="manual_note",
            value="Fictional registry details were recorded from an analyst note.",
            source_url=None,
            retrieved_at="2026-06-22T12:00:00Z",
            collector="test",
            status=EvidenceStatus.OBSERVED_FACT,
        )
        updated = add_evidence(report, evidence)
        evidence_ids = {item.id for item in updated.source_register}

        self.assertIn("ev-registry-observed", evidence_ids)
        self.assertNotIn("not-verified-identity-and-registration", evidence_ids)

    def test_collector_rerun_replaces_evidence_with_same_id(self) -> None:
        report = create_report(
            company_name="Fictional Acme Widgets Ltd",
            jurisdiction="Spain",
            domain="example.com",
            identifiers={},
        )
        first = EvidenceItem(
            id="ev-domain-example-com-dns-records",
            area="domain dns",
            source_type="dns_lookup",
            value='{"has_a_or_aaaa": false}',
            source_url=None,
            retrieved_at="2026-06-22T12:00:00Z",
            collector="domain_security",
            status=EvidenceStatus.OBSERVED_FACT,
        )
        second = EvidenceItem(
            id=first.id,
            area=first.area,
            source_type=first.source_type,
            value='{"has_a_or_aaaa": true}',
            source_url=None,
            retrieved_at="2026-06-22T12:05:00Z",
            collector=first.collector,
            status=EvidenceStatus.OBSERVED_FACT,
        )

        updated = upsert_evidence(upsert_evidence(report, first), second)
        matching = [item for item in updated.source_register if item.id == first.id]

        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0].value, second.value)
        self.assertIn("domain dns", updated.coverage)


if __name__ == "__main__":
    unittest.main()
