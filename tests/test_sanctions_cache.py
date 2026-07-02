from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from company_risk_workbench.collectors.sanctions_cache import (
    cache_root,
    import_cached_source,
    list_cache_entries,
    list_source_cache_statuses,
    match_target_against_cached_lists,
    read_cached_source,
)
from company_risk_workbench.core import EvidenceStatus, TargetProfile


class SanctionsCacheTests(unittest.TestCase):
    def test_import_stores_metadata_hash_and_count_under_runs_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            content = "name\nFictional Acme Widgets Ltd\n"
            entry = import_cached_source(
                source_key="ofac",
                content=content,
                content_type="text/csv",
                retrieved_at=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
                root=root,
            )

            self.assertEqual(entry.source_key, "ofac")
            self.assertEqual(entry.status, "cached")
            self.assertEqual(entry.sha256, sha256(content.encode("utf-8")).hexdigest())
            self.assertEqual(entry.byte_length, len(content.encode("utf-8")))
            self.assertEqual(entry.record_count, 1)
            self.assertEqual(entry.retrieved_at, "2026-06-24T10:00:00Z")
            self.assertTrue(entry.content_path.is_file())
            self.assertTrue(entry.metadata_path.is_file())
            self.assertTrue(entry.content_path.is_relative_to(cache_root(root)))

    def test_lists_cached_and_not_cached_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            import_cached_source(
                source_key="eu",
                content="<root><entity><name>Example Target Ltd</name></entity></root>",
                content_type="application/xml",
                retrieved_at="2026-06-24T11:00:00Z",
                root=root,
            )

            entries = list_cache_entries(root=root)
            statuses = {
                item.source_key: item for item in list_source_cache_statuses(root=root)
            }

            self.assertEqual([entry.source_key for entry in entries], ["eu"])
            self.assertEqual(statuses["eu"].status, "cached")
            self.assertEqual(statuses["ofac"].status, "not_cached")
            self.assertEqual(statuses["un"].status, "not_cached")

    def test_reads_cached_source_into_sanctions_list_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            import_cached_source(
                source_key="un",
                content='{"entries": [{"name": "Example Target Ltd"}]}',
                content_type="application/json",
                retrieved_at="2026-06-24T12:00:00Z",
                root=root,
            )

            cached = read_cached_source("un", root=root)

            self.assertEqual(cached.source_key, "un")
            self.assertEqual(cached.content_type, "application/json")
            self.assertEqual(cached.retrieved_at, "2026-06-24T12:00:00Z")
            self.assertEqual(
                cached.content, b'{"entries": [{"name": "Example Target Ltd"}]}'
            )

    def test_matches_cached_lists_as_candidate_only_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            import_cached_source(
                source_key="eu",
                content="Example Target Ltd\nUnrelated Entity\n",
                content_type="text/plain",
                retrieved_at="2026-06-24T13:00:00Z",
                root=root,
            )

            evidence = match_target_against_cached_lists(
                TargetProfile(name="Example Target Ltd"),
                root=root,
                fuzzy_threshold=90,
            )

            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].status, EvidenceStatus.CANDIDATE_MATCH)
            self.assertNotEqual(evidence[0].status, EvidenceStatus.HUMAN_CONFIRMED)
            self.assertEqual(evidence[0].collector, "sanctions")
            self.assertIn("matched_name=Example Target Ltd", evidence[0].value)


if __name__ == "__main__":
    unittest.main()
