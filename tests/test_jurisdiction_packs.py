from __future__ import annotations

import unittest

from company_risk_workbench.core import TargetProfile
from company_risk_workbench.jurisdictions import (
    GENERIC_JURISDICTION_PACK,
    SPAIN_EU_JURISDICTION_PACK,
    JurisdictionPack,
    select_jurisdiction_pack,
)


class JurisdictionPackTests(unittest.TestCase):
    def test_selects_spain_eu_pack_for_spain_or_eu_targets(self) -> None:
        targets = (
            TargetProfile(name="Ejemplo Energia SA", jurisdiction="Spain"),
            TargetProfile(name="Ejemplo Energia SA", jurisdiction="European Union"),
            TargetProfile(name="Ejemplo Energia SA", identifiers={"CIF": "A00000000"}),
            TargetProfile(name="Ejemplo Energia SA", domain="ejemplo.es"),
        )

        selected_keys = {select_jurisdiction_pack(target).key for target in targets}

        self.assertEqual(selected_keys, {"spain_eu"})

    def test_generic_pack_is_fallback_for_unmatched_target(self) -> None:
        target = TargetProfile(
            name="Fictional Acme Widgets Ltd", jurisdiction="Neverland"
        )

        pack = select_jurisdiction_pack(target)

        self.assertIs(pack, GENERIC_JURISDICTION_PACK)
        self.assertIn(
            "Official company register for the jurisdiction",
            pack.source_categories_for_area("registry"),
        )
        self.assertEqual(
            pack.evidence_paths_for_area("official notices"),
            (
                "source_register.official-notices",
                "findings.official-notices",
                "next_manual_checks.official-notices",
            ),
        )

    def test_spain_eu_pack_covers_required_areas_with_public_source_cautions(
        self,
    ) -> None:
        required_areas = {
            "registry",
            "news",
            "litigation",
            "insolvency",
            "reputation",
            "sanctions verification",
            "official notices",
        }

        self.assertEqual(
            set(SPAIN_EU_JURISDICTION_PACK.source_categories_by_area), required_areas
        )
        self.assertEqual(
            set(SPAIN_EU_JURISDICTION_PACK.search_terms_by_area), required_areas
        )
        self.assertEqual(
            set(SPAIN_EU_JURISDICTION_PACK.official_source_notes), required_areas
        )
        self.assertIn(
            "BORME",
            SPAIN_EU_JURISDICTION_PACK.source_categories_for_area("official notices")[
                1
            ],
        )
        self.assertIn(
            "sancion",
            SPAIN_EU_JURISDICTION_PACK.search_terms_for_area("litigation"),
        )
        self.assertTrue(
            any(
                "not proof of absence" in limitation
                for limitation in SPAIN_EU_JURISDICTION_PACK.limitations
            )
        )

    def test_pack_model_rejects_missing_required_fields(self) -> None:
        with self.assertRaisesRegex(ValueError, "key is required"):
            JurisdictionPack(
                key=" ",
                label="Broken",
                applies_to=lambda target: False,
                source_categories_by_area={"registry": ("Official register",)},
                search_terms_by_area={"registry": ("registry",)},
                official_source_notes={"registry": ("Use official public sources.",)},
                evidence_path_templates=("source_register.{area_slug}",),
                limitations=("Manual public-source guidance only.",),
            )


if __name__ == "__main__":
    unittest.main()
