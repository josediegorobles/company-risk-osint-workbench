from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable, Mapping, Sequence

from company_risk_workbench.core import TargetProfile


TargetMatcher = Callable[[TargetProfile], bool]


@dataclass(frozen=True)
class JurisdictionPack:
    key: str
    label: str
    applies_to: TargetMatcher
    source_categories_by_area: Mapping[str, Sequence[str]]
    search_terms_by_area: Mapping[str, Sequence[str]]
    official_source_notes: Mapping[str, Sequence[str]]
    evidence_path_templates: Sequence[str]
    limitations: Sequence[str]

    def __post_init__(self) -> None:
        for field_name in ("key", "label"):
            value = str(getattr(self, field_name)).strip()
            if not value:
                raise ValueError(f"jurisdiction pack {field_name} is required")
            object.__setattr__(self, field_name, value)

        object.__setattr__(
            self,
            "source_categories_by_area",
            _clean_mapping(self.source_categories_by_area, "source_categories_by_area"),
        )
        object.__setattr__(
            self,
            "search_terms_by_area",
            _clean_mapping(self.search_terms_by_area, "search_terms_by_area"),
        )
        object.__setattr__(
            self,
            "official_source_notes",
            _clean_mapping(self.official_source_notes, "official_source_notes"),
        )
        object.__setattr__(
            self,
            "evidence_path_templates",
            _clean_sequence(self.evidence_path_templates, "evidence_path_templates"),
        )
        object.__setattr__(
            self, "limitations", _clean_sequence(self.limitations, "limitations")
        )

    def matches(self, target: TargetProfile) -> bool:
        return bool(self.applies_to(target))

    def source_categories_for_area(self, area: str) -> tuple[str, ...]:
        return self._values_for_area(
            self.source_categories_by_area, area, "source categories"
        )

    def search_terms_for_area(self, area: str) -> tuple[str, ...]:
        return self._values_for_area(self.search_terms_by_area, area, "search terms")

    def official_source_notes_for_area(self, area: str) -> tuple[str, ...]:
        return self._values_for_area(
            self.official_source_notes, area, "official source notes"
        )

    def evidence_paths_for_area(self, area: str) -> tuple[str, ...]:
        area_slug = _slug(area)
        return tuple(
            template.format(area=area, area_slug=area_slug, jurisdiction_key=self.key)
            for template in self.evidence_path_templates
        )

    def _values_for_area(
        self,
        values_by_area: Mapping[str, Sequence[str]],
        area: str,
        label: str,
    ) -> tuple[str, ...]:
        area_key = area.strip()
        try:
            values = values_by_area[area_key]
        except KeyError as exc:
            raise KeyError(
                f"jurisdiction pack {self.key} has no {label} for {area_key}"
            ) from exc
        return tuple(values)


def _matches_spain_eu_target(target: TargetProfile) -> bool:
    jurisdiction = target.jurisdiction or ""
    identifiers = " ".join(
        f"{key} {value}" for key, value in target.identifiers.items()
    )
    domain = target.domain or ""
    haystack = f"{jurisdiction} {identifiers} {domain}".casefold()

    if re.search(
        r"\b(spain|spanish|espana|european union|europe|eu|union europea)\b",
        haystack,
    ):
        return True
    if re.search(r"\b(cif|nif|nie|es[0-9a-z])\b", identifiers.casefold()):
        return True
    return domain.casefold().endswith(".es")


def _clean_mapping(
    values_by_area: Mapping[str, Sequence[str]],
    field_name: str,
) -> dict[str, tuple[str, ...]]:
    cleaned = {
        str(area).strip(): _clean_sequence(values, field_name)
        for area, values in values_by_area.items()
        if str(area).strip()
    }
    if not cleaned:
        raise ValueError(f"jurisdiction pack {field_name} must not be empty")
    return cleaned


def _clean_sequence(values: Sequence[str], field_name: str) -> tuple[str, ...]:
    cleaned = tuple(str(value).strip() for value in values if str(value).strip())
    if not cleaned:
        raise ValueError(f"jurisdiction pack {field_name} must not be empty")
    return cleaned


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "area"


GENERIC_JURISDICTION_PACK = JurisdictionPack(
    key="generic",
    label="Generic public-source company review",
    applies_to=lambda target: True,
    source_categories_by_area={
        "registry": (
            "Official company register for the jurisdiction",
            "Official beneficial ownership or filings portal where legally public",
            "Company website legal notice or imprint",
        ),
        "news": (
            "Reputable news archives",
            "Business press",
            "Local-language media relevant to the operating jurisdiction",
        ),
        "litigation": (
            "Official court search portals or court calendars",
            "Regulator enforcement pages",
            "Public legal databases that permit manual lookup",
        ),
        "insolvency": (
            "Official insolvency register",
            "Court insolvency notices",
            "Government gazette insolvency announcements",
        ),
        "reputation": (
            "Regulator warning pages",
            "Consumer authority notices",
            "Credible review or complaint platforms with source URLs",
        ),
        "sanctions verification": (
            "Official sanctions lists from relevant authorities",
            "UN Security Council sanctions list",
            "Jurisdiction-specific consolidated sanctions search portals",
        ),
        "official notices": (
            "Government gazette",
            "Public procurement portals",
            "Regulator announcements and penalty notices",
        ),
    },
    search_terms_by_area={
        "registry": ("registry", "company register"),
        "news": (
            "fraud",
            "corruption",
            "investigation",
            "scandal",
            "fine",
            "complaint",
        ),
        "litigation": ("lawsuit", "court", "judgment", "claim", "enforcement"),
        "insolvency": ("insolvency", "bankruptcy", "administration", "creditors"),
        "reputation": ("reviews", "complaints", "warning", "consumer complaints"),
        "sanctions verification": (
            "sanctions",
            "watchlist",
            "asset freeze",
            "OFAC",
            "EU sanctions",
        ),
        "official notices": (
            "official notice",
            "gazette",
            "public procurement",
            "penalty",
        ),
    },
    official_source_notes={
        "registry": (
            "Prefer official registry or gazette records over secondary company profiles.",
            "Record legal name, identifiers, status, address, and filing date separately.",
        ),
        "news": (
            "Use attributable publisher pages and keep candidate same-name matches separate.",
        ),
        "litigation": (
            "Use public court or regulator portals where available and record search scope.",
        ),
        "insolvency": (
            "Use official insolvency registers, court notices, or government gazettes.",
        ),
        "reputation": (
            (
                "Treat complaints and reviews as unverified public signals "
                "unless independently checked."
            ),
        ),
        "sanctions verification": (
            "Verify candidate matches against official list entries and identifiers.",
        ),
        "official notices": (
            "Use official gazettes, procurement portals, and regulator announcement pages.",
        ),
    },
    evidence_path_templates=(
        "source_register.{area_slug}",
        "findings.{area_slug}",
        "next_manual_checks.{area_slug}",
    ),
    limitations=(
        "This pack only guides public-source manual research.",
        "Incomplete or negative searches must not be described as proof that no issue exists.",
    ),
)


SPAIN_EU_JURISDICTION_PACK = JurisdictionPack(
    key="spain_eu",
    label="Spain/EU public-source company review",
    applies_to=_matches_spain_eu_target,
    source_categories_by_area={
        "registry": (
            "Registro Mercantil / registradores public company data",
            "BORME company acts and filings notices",
            "Company website aviso legal, CIF/NIF, and domain ownership clues",
            "European e-Justice / EU business register access points where applicable",
        ),
        "news": (
            "Spanish national and regional news archives",
            "EU and Spanish business press",
            "Local-language adverse-media searches using Spanish risk terms",
        ),
        "litigation": (
            "CENDOJ court decision search",
            "Spanish regulator enforcement pages such as CNMV, CNMC, AEPD, and Banco de Espana",
            "EU court and regulator decision databases where relevant",
        ),
        "insolvency": (
            "Registro Publico Concursal",
            "BORME insolvency and creditor notices",
            "BOE official insolvency notices",
        ),
        "reputation": (
            "Spanish consumer authority notices",
            "CNMC/CNMV/AEPD warning or sanction pages",
            "Credible review or complaint platforms with source URLs",
        ),
        "sanctions verification": (
            "EU Sanctions Map and consolidated EU financial sanctions list",
            "UN Security Council sanctions list",
            "Spanish official sanctions-related authority notices where applicable",
        ),
        "official notices": (
            "BOE official gazette",
            "BORME commercial registry gazette",
            "Plataforma de Contratacion del Sector Publico",
            "EU TED procurement notices where applicable",
        ),
    },
    search_terms_by_area={
        "registry": (
            "registry",
            "company register",
            "Registro Mercantil",
            "BORME",
            "CIF",
            "NIF",
        ),
        "news": (
            "fraud",
            "corruption",
            "investigation",
            "scandal",
            "fine",
            "complaint",
            "fraude",
            "corrupcion",
            "investigacion",
            "multa",
            "denuncia",
        ),
        "litigation": (
            "lawsuit",
            "court",
            "judgment",
            "claim",
            "enforcement",
            "demanda",
            "sentencia",
            "procedimiento",
            "sancion",
        ),
        "insolvency": (
            "insolvency",
            "bankruptcy",
            "administration",
            "creditors",
            "concurso de acreedores",
            "insolvencia",
            "liquidacion",
        ),
        "reputation": (
            "reviews",
            "complaints",
            "warning",
            "consumer complaints",
            "reclamaciones",
            "quejas",
            "advertencia",
            "consumo",
        ),
        "sanctions verification": (
            "sanctions",
            "watchlist",
            "asset freeze",
            "OFAC",
            "EU sanctions",
            "sanciones",
            "lista de sanciones",
            "congelacion de activos",
        ),
        "official notices": (
            "official notice",
            "gazette",
            "public procurement",
            "penalty",
            "BOE",
            "BORME",
            "contratacion publica",
            "licitacion",
        ),
    },
    official_source_notes={
        "registry": (
            "Use public registry and BORME records as source evidence when available.",
            "Do not treat a secondary company-profile page as equivalent to an official filing.",
        ),
        "news": (
            "Search Spanish and EU sources with both English and Spanish terms.",
            "Record publisher, date, URL, and entity-match rationale for adverse-media candidates.",
        ),
        "litigation": (
            "Court and regulator portals have incomplete coverage and must be scoped in notes.",
            (
                "Record whether identifiers, address, directors, or other facts "
                "link the result to the target."
            ),
        ),
        "insolvency": (
            "Use Registro Publico Concursal, BOE, and BORME notices where public records exist.",
            (
                "Record date range and identifiers searched; do not infer absence "
                "from no visible match."
            ),
        ),
        "reputation": (
            "Separate public complaint signals from verified findings.",
            "Prefer regulator or consumer-authority pages over unattributed reposts.",
        ),
        "sanctions verification": (
            "Use EU and UN official list records for candidate verification.",
            "Resolve false positives with identifiers rather than name similarity alone.",
        ),
        "official notices": (
            "Use BOE, BORME, procurement, and regulator pages as public-source evidence.",
            "Record notice type, date, issuing authority, and target identifiers.",
        ),
    },
    evidence_path_templates=(
        "source_register.{jurisdiction_key}.{area_slug}",
        "findings.{jurisdiction_key}.{area_slug}",
        "next_manual_checks.{jurisdiction_key}.{area_slug}",
    ),
    limitations=(
        "Spain/EU public portals vary in coverage, indexing, and search behavior.",
        "A search with no visible match is a research note, not proof of absence.",
        "Official-source matches still require human entity matching before becoming findings.",
    ),
)


JURISDICTION_PACKS = (SPAIN_EU_JURISDICTION_PACK,)


def select_jurisdiction_pack(target: TargetProfile) -> JurisdictionPack:
    for pack in JURISDICTION_PACKS:
        if pack.matches(target):
            return pack
    return GENERIC_JURISDICTION_PACK
