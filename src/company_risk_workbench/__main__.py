from __future__ import annotations

import argparse
import sys

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m company_risk_workbench",
        description="Run the local-only company risk OSINT workbench.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host. Defaults to 127.0.0.1.")
    parser.add_argument("--port", default=DEFAULT_PORT, type=int, help="Bind port. Defaults to 8000.")
    parser.add_argument(
        "--allow-external",
        action="store_true",
        help="Allow binding to a non-localhost interface and print a warning.",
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

    if args.allow_external and not is_local_host(args.host):
        print(
            "WARNING: Binding outside localhost may expose this local workbench on your network.",
            file=sys.stderr,
        )

    import uvicorn

    from .app import create_app

    uvicorn.run(create_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
