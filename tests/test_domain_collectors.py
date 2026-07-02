from __future__ import annotations

import json
import ssl
import unittest

from company_risk_workbench.collectors import domain_security
from company_risk_workbench.collectors import (
    collect_dns_records,
    collect_domain_security_evidence,
    collect_dmarc_record,
    collect_http_security_headers,
    collect_https_reachability,
    collect_mx_records,
    collect_spf_record,
    collect_tls_validation,
)
from company_risk_workbench.core import EvidenceStatus


class FakeAnswer:
    def __init__(self, value: str) -> None:
        self.value = value

    def __str__(self) -> str:
        return self.value


class FakeTxtAnswer:
    def __init__(self, *parts: bytes) -> None:
        self.strings = parts


class FakeMxAnswer:
    def __init__(self, preference: int, exchange: str) -> None:
        self.preference = preference
        self.exchange = exchange


class FakeResolver:
    def __init__(
        self,
        records: dict[tuple[str, str], list[object]],
        error: Exception | None = None,
    ) -> None:
        self.records = records
        self.error = error

    def resolve(self, domain: str, record_type: str) -> list[object]:
        if self.error is not None:
            raise self.error
        return self.records.get((domain, record_type), [])


class FakeResponse:
    def __init__(
        self, status_code: int, *, url: str, headers: dict[str, str] | None = None
    ) -> None:
        self.status_code = status_code
        self.url = url
        self.headers = headers or {}


class DomainCollectorsTests(unittest.TestCase):
    def test_dns_records_capture_a_aaaa_and_cname_presence(self) -> None:
        resolver = FakeResolver(
            {
                ("example.test", "A"): [FakeAnswer("192.0.2.10")],
                ("example.test", "AAAA"): [FakeAnswer("2001:db8::10")],
                ("example.test", "CNAME"): [FakeAnswer("canonical.example.test.")],
            }
        )

        evidence = collect_dns_records("example.test", resolver=resolver)

        self.assertEqual(evidence.status, EvidenceStatus.OBSERVED_FACT)
        payload = json.loads(evidence.value)
        self.assertTrue(payload["has_a_or_aaaa"])
        self.assertTrue(payload["has_cname"])
        self.assertEqual(payload["records"]["A"], ["192.0.2.10"])
        self.assertEqual(payload["records"]["CNAME"], ["canonical.example.test"])

    def test_email_records_capture_mx_spf_and_dmarc(self) -> None:
        resolver = FakeResolver(
            {
                ("example.test", "MX"): [FakeMxAnswer(10, "mail.example.test.")],
                ("example.test", "TXT"): [
                    FakeTxtAnswer(b"v=spf1 include:_spf.example.test ", b"-all")
                ],
                ("_dmarc.example.test", "TXT"): [
                    FakeTxtAnswer(b"v=DMARC1; p=quarantine")
                ],
            }
        )

        mx = collect_mx_records("example.test", resolver=resolver)
        spf = collect_spf_record("example.test", resolver=resolver)
        dmarc = collect_dmarc_record("example.test", resolver=resolver)

        self.assertEqual(json.loads(mx.value)["mx_records"], ["10 mail.example.test"])
        self.assertEqual(
            json.loads(spf.value)["spf_records"],
            ["v=spf1 include:_spf.example.test -all"],
        )
        self.assertEqual(
            json.loads(dmarc.value)["dmarc_records"], ["v=DMARC1; p=quarantine"]
        )

    def test_https_reachability_and_headers_use_injected_http_get(self) -> None:
        def fake_get(url: str) -> FakeResponse:
            return FakeResponse(
                200,
                url=url,
                headers={
                    "Strict-Transport-Security": "max-age=31536000",
                    "X-Content-Type-Options": "nosniff",
                },
            )

        reachability = collect_https_reachability("example.test", http_get=fake_get)
        headers = collect_http_security_headers("example.test", http_get=fake_get)

        self.assertTrue(json.loads(reachability.value)["is_success"])
        header_payload = json.loads(headers.value)
        self.assertTrue(header_payload["present"]["strict-transport-security"])
        self.assertTrue(header_payload["present"]["x-content-type-options"])
        self.assertFalse(header_payload["present"]["content-security-policy"])

    def test_tls_validation_records_success_and_certificate_verification_failure(
        self,
    ) -> None:
        success = collect_tls_validation(
            "example.test",
            tls_probe=lambda domain, port, timeout: {
                "valid": True,
                "hostname_matches": True,
                "not_after": "Jan  1 00:00:00 2027 GMT",
            },
        )

        def failing_probe(domain: str, port: int, timeout: float) -> dict[str, object]:
            raise ssl.SSLCertVerificationError("hostname mismatch")

        failure = collect_tls_validation("example.test", tls_probe=failing_probe)

        self.assertTrue(json.loads(success.value)["valid"])
        self.assertEqual(failure.status, EvidenceStatus.OBSERVED_FACT)
        self.assertFalse(json.loads(failure.value)["hostname_matches"])

    def test_network_and_lookup_errors_are_not_verified_evidence(self) -> None:
        resolver = FakeResolver({}, error=TimeoutError("resolver timeout"))

        dns_evidence = collect_dns_records("example.test", resolver=resolver)
        https_evidence = collect_https_reachability(
            "example.test",
            http_get=lambda url: (_ for _ in ()).throw(
                domain_security.httpx.HTTPError("connection failed")
            ),
        )
        tls_evidence = collect_tls_validation(
            "example.test",
            tls_probe=lambda domain, port, timeout: (_ for _ in ()).throw(
                TimeoutError("timed out")
            ),
        )

        self.assertEqual(dns_evidence.status, EvidenceStatus.NOT_VERIFIED)
        self.assertEqual(https_evidence.status, EvidenceStatus.NOT_VERIFIED)
        self.assertEqual(tls_evidence.status, EvidenceStatus.NOT_VERIFIED)

    def test_full_collector_returns_core_evidence_items(self) -> None:
        resolver = FakeResolver({("example.test", "A"): [FakeAnswer("192.0.2.10")]})

        def fake_get(url: str) -> FakeResponse:
            return FakeResponse(204, url=url)

        evidence_items = collect_domain_security_evidence(
            "Example.Test.",
            resolver=resolver,
            http_get=fake_get,
            tls_probe=lambda domain, port, timeout: {
                "valid": True,
                "hostname_matches": True,
            },
        )

        self.assertEqual(len(evidence_items), 7)
        self.assertTrue(
            all(item.collector == "domain_security" for item in evidence_items)
        )
        self.assertTrue(
            all(item.status == EvidenceStatus.OBSERVED_FACT for item in evidence_items)
        )


if __name__ == "__main__":
    unittest.main()
