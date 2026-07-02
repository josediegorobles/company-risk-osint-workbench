from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timezone
import json
import socket
import ssl
from typing import Any

from company_risk_workbench.core import EvidenceItem, EvidenceStatus

try:
    import httpx
except ImportError:  # pragma: no cover - pyproject declares httpx.

    class _HttpError(Exception):
        pass

    class _HttpxCompat:
        HTTPError = _HttpError
        Response = Any

        @staticmethod
        def get(*args: Any, **kwargs: Any) -> Any:
            raise _HttpError("httpx is not importable")

    httpx = _HttpxCompat()  # type: ignore[assignment]

try:
    import dns.exception
    import dns.resolver
except ImportError:  # pragma: no cover - pyproject declares dnspython.
    dns = None  # type: ignore[assignment]


COLLECTOR = "domain_security"
DNS_AREA = "domain dns"
EMAIL_AREA = "email security"
HTTPS_AREA = "https reachability"
TLS_AREA = "tls certificate"
HEADERS_AREA = "http security headers"

SECURITY_HEADERS = (
    "strict-transport-security",
    "content-security-policy",
    "x-content-type-options",
    "x-frame-options",
    "referrer-policy",
    "permissions-policy",
)


def collect_domain_security_evidence(
    domain: str,
    *,
    resolver: Any | None = None,
    http_get: Callable[[str], Any] | None = None,
    tls_probe: Callable[[str, int, float], dict[str, Any]] | None = None,
    timeout: float = 5.0,
) -> list[EvidenceItem]:
    """Collect direct domain, TLS, and email security measurements."""
    normalized_domain = _normalize_domain(domain)
    return [
        collect_dns_records(normalized_domain, resolver=resolver),
        collect_mx_records(normalized_domain, resolver=resolver),
        collect_spf_record(normalized_domain, resolver=resolver),
        collect_dmarc_record(normalized_domain, resolver=resolver),
        collect_https_reachability(
            normalized_domain, http_get=http_get, timeout=timeout
        ),
        collect_tls_validation(normalized_domain, tls_probe=tls_probe, timeout=timeout),
        collect_http_security_headers(
            normalized_domain, http_get=http_get, timeout=timeout
        ),
    ]


def collect_dns_records(domain: str, *, resolver: Any | None = None) -> EvidenceItem:
    domain = _normalize_domain(domain)
    measurements: dict[str, list[str]] = {}
    try:
        for record_type in ("A", "AAAA", "CNAME"):
            measurements[record_type] = _resolve_text(
                domain, record_type, resolver=resolver
            )
    except _DnsLookupError as exc:
        return _not_verified(
            domain, "dns-records", DNS_AREA, f"DNS lookup could not be verified: {exc}"
        )

    return _evidence(
        domain,
        "dns-records",
        DNS_AREA,
        "dns_lookup",
        {
            "domain": domain,
            "records": measurements,
            "has_a_or_aaaa": bool(measurements["A"] or measurements["AAAA"]),
            "has_cname": bool(measurements["CNAME"]),
        },
    )


def collect_mx_records(domain: str, *, resolver: Any | None = None) -> EvidenceItem:
    domain = _normalize_domain(domain)
    try:
        records = _resolve_text(domain, "MX", resolver=resolver)
    except _DnsLookupError as exc:
        return _not_verified(
            domain, "mx-records", EMAIL_AREA, f"MX lookup could not be verified: {exc}"
        )

    return _evidence(
        domain,
        "mx-records",
        EMAIL_AREA,
        "dns_mx_lookup",
        {"domain": domain, "mx_records": records, "has_mx": bool(records)},
    )


def collect_spf_record(domain: str, *, resolver: Any | None = None) -> EvidenceItem:
    domain = _normalize_domain(domain)
    try:
        txt_records = _resolve_txt(domain, resolver=resolver)
    except _DnsLookupError as exc:
        return _not_verified(
            domain,
            "spf-record",
            EMAIL_AREA,
            f"SPF TXT lookup could not be verified: {exc}",
        )

    spf_records = [
        record for record in txt_records if record.lower().startswith("v=spf1")
    ]
    return _evidence(
        domain,
        "spf-record",
        EMAIL_AREA,
        "dns_txt_lookup",
        {"domain": domain, "spf_records": spf_records, "has_spf": bool(spf_records)},
    )


def collect_dmarc_record(domain: str, *, resolver: Any | None = None) -> EvidenceItem:
    domain = _normalize_domain(domain)
    dmarc_domain = f"_dmarc.{domain}"
    try:
        txt_records = _resolve_txt(dmarc_domain, resolver=resolver)
    except _DnsLookupError as exc:
        return _not_verified(
            domain,
            "dmarc-record",
            EMAIL_AREA,
            f"DMARC TXT lookup could not be verified: {exc}",
        )

    dmarc_records = [
        record for record in txt_records if record.lower().startswith("v=dmarc1")
    ]
    return _evidence(
        domain,
        "dmarc-record",
        EMAIL_AREA,
        "dns_txt_lookup",
        {
            "domain": domain,
            "dmarc_domain": dmarc_domain,
            "dmarc_records": dmarc_records,
            "has_dmarc": bool(dmarc_records),
        },
    )


def collect_https_reachability(
    domain: str,
    *,
    http_get: Callable[[str], Any] | None = None,
    timeout: float = 5.0,
) -> EvidenceItem:
    domain = _normalize_domain(domain)
    url = f"https://{domain}/"
    try:
        response = _http_get(url, http_get=http_get, timeout=timeout)
    except httpx.HTTPError as exc:
        return _not_verified(
            domain,
            "https-reachability",
            HTTPS_AREA,
            f"HTTPS request could not be verified: {exc}",
        )

    return _evidence(
        domain,
        "https-reachability",
        HTTPS_AREA,
        "https_request",
        {
            "url": url,
            "status_code": response.status_code,
            "is_success": 200 <= response.status_code < 400,
            "final_url": str(response.url),
        },
        source_url=url,
    )


def collect_tls_validation(
    domain: str,
    *,
    port: int = 443,
    timeout: float = 5.0,
    tls_probe: Callable[[str, int, float], dict[str, Any]] | None = None,
) -> EvidenceItem:
    domain = _normalize_domain(domain)
    probe = tls_probe or _probe_tls_certificate
    try:
        measurements = probe(domain, port, timeout)
    except ssl.SSLCertVerificationError as exc:
        return _evidence(
            domain,
            "tls-validation",
            TLS_AREA,
            "tls_handshake",
            {
                "domain": domain,
                "port": port,
                "valid": False,
                "hostname_matches": False,
                "verification_error": str(exc),
            },
            source_url=f"https://{domain}/",
        )
    except (OSError, TimeoutError, ssl.SSLError) as exc:
        return _not_verified(
            domain,
            "tls-validation",
            TLS_AREA,
            f"TLS handshake could not be verified: {exc}",
        )

    return _evidence(
        domain,
        "tls-validation",
        TLS_AREA,
        "tls_handshake",
        {"domain": domain, "port": port, **measurements},
        source_url=f"https://{domain}/",
    )


def collect_http_security_headers(
    domain: str,
    *,
    http_get: Callable[[str], Any] | None = None,
    timeout: float = 5.0,
) -> EvidenceItem:
    domain = _normalize_domain(domain)
    url = f"https://{domain}/"
    try:
        response = _http_get(url, http_get=http_get, timeout=timeout)
    except httpx.HTTPError as exc:
        return _not_verified(
            domain,
            "http-security-headers",
            HEADERS_AREA,
            f"HTTP headers could not be verified: {exc}",
        )

    headers = {key.lower(): value for key, value in response.headers.items()}
    observed_headers = {header: headers.get(header) for header in SECURITY_HEADERS}
    return _evidence(
        domain,
        "http-security-headers",
        HEADERS_AREA,
        "http_response_headers",
        {
            "url": url,
            "status_code": response.status_code,
            "headers": observed_headers,
            "present": {
                header: observed_headers[header] is not None
                for header in SECURITY_HEADERS
            },
        },
        source_url=url,
    )


class _DnsLookupError(RuntimeError):
    pass


def _normalize_domain(domain: str) -> str:
    normalized = domain.strip().lower().rstrip(".")
    if not normalized:
        raise ValueError("domain is required")
    if "://" in normalized or "/" in normalized:
        raise ValueError("domain must be a hostname, not a URL")
    return normalized


def _resolve_text(domain: str, record_type: str, *, resolver: Any | None) -> list[str]:
    active_resolver = resolver or _default_resolver()
    try:
        answers = active_resolver.resolve(domain, record_type)
    except _no_records_exceptions():
        return []
    except _dns_error_exceptions() as exc:
        raise _DnsLookupError(str(exc)) from exc
    return [_record_to_text(answer, record_type) for answer in answers]


def _resolve_txt(domain: str, *, resolver: Any | None) -> list[str]:
    active_resolver = resolver or _default_resolver()
    try:
        answers = active_resolver.resolve(domain, "TXT")
    except _no_records_exceptions():
        return []
    except _dns_error_exceptions() as exc:
        raise _DnsLookupError(str(exc)) from exc
    return [_txt_to_text(answer) for answer in answers]


def _default_resolver() -> Any:
    if dns is None:
        raise _DnsLookupError("dnspython is not importable")
    return dns.resolver.Resolver()


def _no_records_exceptions() -> tuple[type[BaseException], ...]:
    if dns is None:
        return ()
    return (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN)


def _dns_error_exceptions() -> tuple[type[BaseException], ...]:
    if dns is None:
        return (Exception,)
    return (dns.exception.DNSException, OSError, TimeoutError)


def _record_to_text(answer: Any, record_type: str) -> str:
    if record_type == "MX":
        exchange = getattr(answer, "exchange", None)
        preference = getattr(answer, "preference", None)
        if exchange is not None and preference is not None:
            return f"{preference} {str(exchange).rstrip('.')}"
    if record_type == "CNAME":
        target = getattr(answer, "target", None)
        if target is not None:
            return str(target).rstrip(".")
    return str(answer).rstrip(".")


def _txt_to_text(answer: Any) -> str:
    strings = getattr(answer, "strings", None)
    if strings is not None:
        return "".join(part.decode("utf-8", errors="replace") for part in strings)
    return str(answer).strip('"')


def _http_get(
    url: str,
    *,
    http_get: Callable[[str], Any] | None,
    timeout: float,
) -> Any:
    if http_get is not None:
        return http_get(url)
    return httpx.get(url, timeout=timeout, follow_redirects=True)


def _probe_tls_certificate(domain: str, port: int, timeout: float) -> dict[str, Any]:
    context = ssl.create_default_context()
    with socket.create_connection((domain, port), timeout=timeout) as tcp_socket:
        with context.wrap_socket(tcp_socket, server_hostname=domain) as tls_socket:
            certificate = tls_socket.getpeercert()
    return {
        "valid": True,
        "hostname_matches": True,
        "not_after": certificate.get("notAfter"),
        "subject": _name_tuples_to_strings(certificate.get("subject", ())),
        "issuer": _name_tuples_to_strings(certificate.get("issuer", ())),
    }


def _name_tuples_to_strings(value: Iterable[Any]) -> list[str]:
    result = []
    for relative_distinguished_name in value:
        result.append(
            ", ".join(f"{key}={item}" for key, item in relative_distinguished_name)
        )
    return result


def _evidence(
    domain: str,
    suffix: str,
    area: str,
    source_type: str,
    value: dict[str, Any],
    *,
    source_url: str | None = None,
) -> EvidenceItem:
    return EvidenceItem(
        id=f"ev-domain-{_id_part(domain)}-{suffix}",
        area=area,
        source_type=source_type,
        value=json.dumps(value, sort_keys=True),
        source_url=source_url,
        retrieved_at=datetime.now(timezone.utc),
        collector=COLLECTOR,
        status=EvidenceStatus.OBSERVED_FACT,
    )


def _not_verified(domain: str, suffix: str, area: str, note: str) -> EvidenceItem:
    return EvidenceItem(
        id=f"ev-domain-{_id_part(domain)}-{suffix}-not-verified",
        area=area,
        source_type="collector_error",
        value="Technical measurement was not verified.",
        source_url=None,
        retrieved_at=datetime.now(timezone.utc),
        collector=COLLECTOR,
        status=EvidenceStatus.NOT_VERIFIED,
        note=note,
    )


def _id_part(value: str) -> str:
    return "".join(
        character if character.isalnum() else "-" for character in value.lower()
    ).strip("-")
