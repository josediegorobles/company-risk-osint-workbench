from __future__ import annotations

import unittest

from company_risk_workbench.core import EvidenceStatus, Report, TargetProfile
from company_risk_workbench.research import (
    DEFAULT_RESEARCH_AREAS,
    generate_research_tasks,
    manual_url_note_to_evidence,
    not_verified_evidence_for_incomplete_tasks,
)


class ResearchTaskTests(unittest.TestCase):
    def test_spanish_eu_target_gets_registry_news_and_notice_tasks(self) -> None:
        target = TargetProfile(
            name="Ejemplo Energia SA",
            jurisdiction="Spain / European Union",
            domain="ejemplo-energia.example",
            identifiers={"CIF": "A00000000"},
        )

        tasks = generate_research_tasks(target)
        tasks_by_area = {task.area: task for task in tasks}

        self.assertEqual(set(tasks_by_area), set(DEFAULT_RESEARCH_AREAS))
        self.assertEqual({task.status for task in tasks}, {EvidenceStatus.NOT_VERIFIED})
        self.assertIn(
            "Registro Mercantil", " ".join(tasks_by_area["registry"].source_categories)
        )
        self.assertIn(
            '"Ejemplo Energia SA" BORME', tasks_by_area["registry"].search_phrases
        )
        self.assertIn(
            "BOE official gazette", tasks_by_area["official notices"].source_categories
        )
        self.assertIn(
            '"Ejemplo Energia SA" sancion', tasks_by_area["litigation"].search_phrases
        )
        self.assertTrue(tasks_by_area["sanctions verification"].evidence_paths)

    def test_generic_target_uses_fallback_sources_without_spanish_specific_claims(
        self,
    ) -> None:
        target = TargetProfile(
            name="Fictional Acme Widgets Ltd", jurisdiction="Neverland"
        )

        tasks = generate_research_tasks(target)
        all_sources = " ".join(
            source for task in tasks for source in task.source_categories
        )
        all_phrases = " ".join(
            phrase for task in tasks for phrase in task.search_phrases
        )

        self.assertEqual(len(tasks), len(DEFAULT_RESEARCH_AREAS))
        self.assertIn("Official company register for the jurisdiction", all_sources)
        self.assertIn('"Fictional Acme Widgets Ltd" fraud', all_phrases)
        self.assertNotIn("Registro Mercantil", all_sources)
        self.assertNotIn("BORME", all_sources)

    def test_missing_searches_become_not_verified_evidence_not_clean_findings(
        self,
    ) -> None:
        target = TargetProfile(name="Fictional Acme Widgets Ltd")
        tasks = generate_research_tasks(target)

        gaps = not_verified_evidence_for_incomplete_tasks(
            tasks,
            completed_areas={"registry"},
        )
        report = Report.build(
            target=target,
            coverage=[task.area for task in tasks],
            evidence=gaps,
            findings=[],
            next_manual_checks=[
                task.title for task in tasks if task.area != "registry"
            ],
        )

        self.assertFalse(report.findings)
        self.assertTrue(gaps)
        self.assertTrue(
            all(item.status == EvidenceStatus.NOT_VERIFIED for item in gaps)
        )
        self.assertTrue(any(item.area == "news" for item in report.source_register))
        self.assertTrue(
            any(
                item.area == "registry" and item.status == EvidenceStatus.NOT_VERIFIED
                for item in report.source_register
            )
        )
        self.assertIn("Do not treat this as a clean result", gaps[0].note)

    def test_manual_public_url_note_becomes_candidate_traceable_evidence(self) -> None:
        target = TargetProfile(name="Fictional Acme Widgets Ltd")

        evidence = manual_url_note_to_evidence(
            target=target,
            area="news",
            url="https://news.example.test/acme-case",
            note="Article may refer to the target, but identifiers were not checked.",
            retrieved_at="2026-06-22T08:30:00Z",
        )

        self.assertEqual(evidence.status, EvidenceStatus.CANDIDATE_MATCH)
        self.assertEqual(evidence.source_type, "manual_public_url")
        self.assertEqual(evidence.source_url, "https://news.example.test/acme-case")
        self.assertIn("Fictional Acme Widgets Ltd", evidence.value)
        self.assertIn("requires review", evidence.note)

    def test_manual_public_url_rejects_local_or_overconfident_evidence(self) -> None:
        target = TargetProfile(name="Fictional Acme Widgets Ltd")

        with self.assertRaisesRegex(ValueError, "public URL"):
            manual_url_note_to_evidence(
                target=target,
                area="news",
                url="file:///tmp/source.html",
                note="Not a public URL.",
            )

        with self.assertRaisesRegex(ValueError, "candidate_match or not_verified"):
            manual_url_note_to_evidence(
                target=target,
                area="news",
                url="https://news.example.test/acme-case",
                note="Overconfident status should not be accepted by this helper.",
                status=EvidenceStatus.HUMAN_CONFIRMED,
            )


if __name__ == "__main__":
    unittest.main()
