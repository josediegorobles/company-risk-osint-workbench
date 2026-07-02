from __future__ import annotations

import contextlib
import io
import pathlib
import unittest
from unittest.mock import patch

from company_risk_workbench.__main__ import (
    DEFAULT_HOST,
    build_parser,
    is_local_host,
    main,
)
from company_risk_workbench.core import (
    EvidenceItem,
    EvidenceStatus,
    Finding,
    Report,
    TargetProfile,
)


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ReleaseIntegrationTests(unittest.TestCase):
    def test_default_cli_bind_is_local_only_and_external_bind_requires_opt_in(
        self,
    ) -> None:
        parser = build_parser()
        args = parser.parse_args([])

        self.assertEqual(args.host, DEFAULT_HOST)
        self.assertEqual(args.host, "127.0.0.1")
        self.assertFalse(args.allow_external)
        self.assertTrue(is_local_host("127.0.0.1"))
        self.assertTrue(is_local_host("localhost"))
        self.assertTrue(is_local_host("::1"))
        self.assertFalse(is_local_host("0.0.0.0"))

        with self.assertRaisesRegex(SystemExit, "Refusing to bind outside localhost"):
            main(["--host", "0.0.0.0"])

    def test_external_cli_generates_and_prints_access_token(self) -> None:
        stderr = io.StringIO()
        with (
            patch("secrets.token_urlsafe", return_value="generated-token"),
            patch("uvicorn.run") as run_server,
            contextlib.redirect_stderr(stderr),
        ):
            main(["--allow-external", "--host", "0.0.0.0"])

        self.assertIn("External access token: generated-token", stderr.getvalue())
        self.assertEqual(run_server.call_args.kwargs["host"], "0.0.0.0")

    def test_candidate_and_confirmed_statuses_remain_distinct_in_report_data(
        self,
    ) -> None:
        candidate = EvidenceItem(
            id="ev-candidate",
            area="sanctions",
            source_type="official_sanctions_list_candidate",
            value="Fuzzy match to a similarly named fictional entity.",
            source_url="https://example.test/sanctions",
            retrieved_at="2026-06-22T12:00:00Z",
            collector="fixture",
            status=EvidenceStatus.CANDIDATE_MATCH,
        )
        confirmed = EvidenceItem(
            id="ev-confirmed",
            area="registry",
            source_type="registry_extract",
            value="Human reviewer confirmed the fictional registry identifier.",
            source_url="https://registry.example.test/acme",
            retrieved_at="2026-06-22T12:05:00Z",
            collector="fixture",
            status=EvidenceStatus.HUMAN_CONFIRMED,
        )
        findings = [
            Finding.from_evidence(
                id="finding-candidate",
                area="sanctions",
                severity="medium",
                reason="a candidate match requires identity review.",
                evidence_ids=[candidate.id],
                source_register=[candidate, confirmed],
            ),
            Finding.from_evidence(
                id="finding-confirmed",
                area="registry",
                severity="low",
                reason="the fictional registry identifier was checked by a reviewer.",
                evidence_ids=[confirmed.id],
                source_register=[candidate, confirmed],
            ),
        ]

        report = Report.build(
            target=TargetProfile(name="Fictional Acme Widgets Ltd"),
            coverage=["sanctions", "registry"],
            evidence=[candidate, confirmed],
            findings=findings,
        )
        statuses_by_id = {finding.id: finding.status for finding in report.findings}
        evidence_statuses = {item.id: item.status for item in report.source_register}

        self.assertEqual(
            statuses_by_id["finding-candidate"], EvidenceStatus.CANDIDATE_MATCH
        )
        self.assertEqual(
            statuses_by_id["finding-confirmed"], EvidenceStatus.HUMAN_CONFIRMED
        )
        self.assertEqual(
            evidence_statuses["ev-candidate"], EvidenceStatus.CANDIDATE_MATCH
        )
        self.assertEqual(
            evidence_statuses["ev-confirmed"], EvidenceStatus.HUMAN_CONFIRMED
        )

    def test_docs_and_config_do_not_assume_telemetry_or_api_keys(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        privacy = (ROOT / "PRIVACY.md").read_text(encoding="utf-8").lower()
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8").lower()

        self.assertIn("does not include telemetry", readme)
        self.assertIn("api keys", readme)
        self.assertIn("does not include telemetry", privacy)
        self.assertIn("external api keys", privacy)

        for disallowed_dependency in (
            "opentelemetry",
            "sentry-sdk",
            "segment",
            "posthog",
        ):
            self.assertNotIn(disallowed_dependency, pyproject)

        config_docs = "\n".join(
            path.read_text(encoding="utf-8").lower()
            for path in (ROOT / "README.md", ROOT / "pyproject.toml")
        )
        for disallowed_assumption in (
            "api_key=",
            "api-key=",
            "secret_key=",
            "telemetry=true",
        ):
            self.assertNotIn(disallowed_assumption, config_docs)

    def test_runs_directory_is_gitignored(self) -> None:
        patterns = {
            line.strip()
            for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }

        self.assertIn("runs/", patterns)

    def test_license_files_and_safety_docs_are_present(self) -> None:
        required_files = (
            "ACCEPTABLE_USE.md",
            "DISCLAIMER.md",
            "LICENSE",
            "LICENSE-DOCS.md",
            "PRIVACY.md",
            "SECURITY.md",
        )

        for filename in required_files:
            with self.subTest(filename=filename):
                path = ROOT / filename
                self.assertTrue(path.is_file())
                self.assertGreater(len(path.read_text(encoding="utf-8").strip()), 20)


if __name__ == "__main__":
    unittest.main()
