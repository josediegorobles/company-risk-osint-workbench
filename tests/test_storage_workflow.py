from __future__ import annotations

import concurrent.futures
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from company_risk_workbench.core import EvidenceItem, EvidenceStatus
from company_risk_workbench.web.storage import (
    add_evidence,
    create_report,
    list_runs,
    load_report,
    save_report,
    runs_dir,
    update_report,
    upsert_evidence,
)


class StorageWorkflowTests(unittest.TestCase):
    def test_added_evidence_removes_initial_not_verified_gap_for_same_area(
        self,
    ) -> None:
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

    def test_crw_data_dir_overrides_default_runs_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"CRW_DATA_DIR": tmp}):
                self.assertEqual(runs_dir(), Path(tmp))

    def test_concurrent_report_updates_do_not_corrupt_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"CRW_DATA_DIR": tmp}):
                report = create_report(
                    company_name="Fictional Acme Widgets Ltd",
                    jurisdiction="Spain",
                    domain="example.com",
                    identifiers={},
                )
                save_report("concurrent-run", report)

                def update_note(note: str) -> None:
                    def apply_note(current):
                        return replace(
                            current,
                            limitations=tuple(current.limitations) + (note,),
                        )

                    update_report("concurrent-run", apply_note)

                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                    futures = [
                        executor.submit(update_note, "thread one completed"),
                        executor.submit(update_note, "thread two completed"),
                    ]
                    for future in futures:
                        future.result()

                raw = Path(tmp, "concurrent-run", "run.json").read_text(
                    encoding="utf-8"
                )
                json.loads(raw)
                loaded = load_report("concurrent-run")
                self.assertIn("thread one completed", loaded.limitations)
                self.assertIn("thread two completed", loaded.limitations)

    def test_orphaned_tmp_file_does_not_break_loading_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"CRW_DATA_DIR": tmp}):
                report = create_report(
                    company_name="Fictional Acme Widgets Ltd",
                    jurisdiction="Spain",
                    domain="example.com",
                    identifiers={},
                )
                save_report("survives-crash", report)
                Path(tmp, "survives-crash", "run.json.tmp").write_text(
                    "{not json", encoding="utf-8"
                )

                self.assertEqual(
                    load_report("survives-crash").target.name, report.target.name
                )
                self.assertEqual(list_runs()[0][0], "survives-crash")


if __name__ == "__main__":
    unittest.main()
