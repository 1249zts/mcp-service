"""MCP service bootstrap (source-based).

This module starts the upstream MCP implementations directly:
- PostgreSQL: `vendor_sources/postgres_mcp`
- ClickHouse: `vendor_sources/clickhouse`
- MySQL: `vendor_sources/mysql_mcp_server`
"""

from __future__ import annotations

import argparse
import sys

from .launcher import launch_mcp_service


SUPPORTED_BACKENDS = ("postgres", "clickhouse", "mysql")


def _normalize_backends(raw: list[str] | None) -> list[str]:
    if not raw:
        return list(SUPPORTED_BACKENDS)
    normalized: list[str] = []
    for backend in raw:
        if backend == "pg":
            backend = "postgres"
        if backend not in SUPPORTED_BACKENDS:
            raise ValueError(f"Unsupported backend: {backend}")
        if backend not in normalized:
            normalized.append(backend)
    return normalized


def _build_postgres_args(args: argparse.Namespace) -> list[str]:
    postgres_args: list[str] = []

    if args.postgres_access_mode:
        postgres_args.extend(["--access-mode", args.postgres_access_mode])
    if args.postgres_transport:
        postgres_args.extend(["--transport", args.postgres_transport])
    if args.sse_host:
        postgres_args.extend(["--sse-host", args.sse_host])
    if args.sse_port:
        postgres_args.extend(["--sse-port", str(args.sse_port)])
    if args.streamable_http_host:
        postgres_args.extend(["--streamable-http-host", args.streamable_http_host])
    if args.streamable_http_port:
        postgres_args.extend(["--streamable-http-port", str(args.streamable_http_port)])

    return postgres_args


def run() -> None:
    parser = argparse.ArgumentParser(
        description="Start upstream MCP database services (postgres/clickhouse/mysql)."
    )
    parser.add_argument(
        "--backend",
        action="append",
        help="Backend to start (repeatable). Choices: postgres, clickhouse, mysql. "
        "Default: all backends.",
        choices=SUPPORTED_BACKENDS,
    )
    parser.add_argument(
        "--postgres-access-mode",
        choices=["unrestricted", "restricted"],
        default=None,
        help="postgres-mcp access mode.",
    )
    parser.add_argument(
        "--postgres-transport",
        choices=["stdio", "sse", "streamable-http"],
        default=None,
        help="postgres-mcp transport (requires matching clickhouse/mysql config separately).",
    )
    parser.add_argument("--sse-host", default=None, help="postgres-mcp SSE host")
    parser.add_argument("--sse-port", type=int, default=None, help="postgres-mcp SSE port")
    parser.add_argument(
        "--streamable-http-host",
        default=None,
        help="postgres-mcp streamable-http host",
    )
    parser.add_argument(
        "--streamable-http-port",
        type=int,
        default=None,
        help="postgres-mcp streamable-http port",
    )
    parser.add_argument(
        "--startup-wait",
        type=float,
        default=1.0,
        help="Delay after spawning each backend before returning startup status.",
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="Path to an .env file that should be loaded for all backends.",
    )

    parsed = parser.parse_args()
    backends = _normalize_backends(parsed.backend)
    postgres_args = _build_postgres_args(parsed)

    with launch_mcp_service(
        backends=backends,
        startup_wait=parsed.startup_wait,
        env_file=parsed.env_file,
        postgres_args=postgres_args,
    ) as svc:
        if not svc.is_running():
            raise RuntimeError("No backend process started")
        svc.wait()


if __name__ == "__main__":
    sys.exit(run())
