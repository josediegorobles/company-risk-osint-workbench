from __future__ import annotations

import argparse
import secrets
import sys

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m company_risk_workbench",
        description="Run the local-only company risk OSINT workbench.",
    )
    parser.add_argument(
        "--host", default=DEFAULT_HOST, help="Bind host. Defaults to 127.0.0.1."
    )
    parser.add_argument(
        "--port", default=DEFAULT_PORT, type=int, help="Bind port. Defaults to 8000."
    )
    parser.add_argument(
        "--allow-external",
        action="store_true",
        help="Allow binding to a non-localhost interface and print a warning.",
    )
    parser.add_argument(
        "--token",
        help="Access token required in X-CRW-Token when binding outside localhost.",
    )
    return parser


def is_local_host(host: str) -> bool:
    return host in {"127.0.0.1", "localhost", "::1"}


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)

    if not is_local_host(args.host) and not args.allow_external:
        raise SystemExit(
            "Refusing to bind outside localhost without --allow-external. "
            "Use --host 127.0.0.1 for local-only access."
        )

    external_bind = not is_local_host(args.host)
    external_token = None
    if args.allow_external and external_bind:
        external_token = args.token or secrets.token_urlsafe(24)
        print(
            "WARNING: Binding outside localhost may expose this local workbench on your network.",
            file=sys.stderr,
        )
        print(f"External access token: {external_token}", file=sys.stderr)

    import uvicorn

    from .app import create_app

    uvicorn.run(
        create_app(external_token=external_token, external_bind_warning=external_bind),
        host=args.host,
        port=args.port,
    )


if __name__ == "__main__":
    main()
