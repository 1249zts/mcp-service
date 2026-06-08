"""Helpers for host application integration."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import ContextDecorator
from typing import Any, Union

from .launcher import MCPServiceLauncher, launch_mcp_service


def launch_for_host(
    *,
    backends: list[str] | None = None,
    env_file: str | None = None,
    postgres_access_mode: str | None = None,
    env: dict[str, Any] | None = None,
    startup_wait: float = 1.0,
    skip_if_missing: bool = True,
) -> MCPServiceLauncher:
    """Create a launcher for host app bootstrap.

    This is the simplest one-line entry:
    `with launch_for_host(...) as svc: ...`.
    """
    postgres_args = []
    if postgres_access_mode:
        postgres_args.extend(["--access-mode", postgres_access_mode])

    return launch_mcp_service(
        backends=backends,
        env_file=env_file if env_file else None,
        env=env,
        startup_wait=startup_wait,
        postgres_args=postgres_args or None,
        skip_if_missing=skip_if_missing,
    )


class MCPServiceManager(ContextDecorator):
    """Context manager wrapper for embedding MCP service into a host app."""

    def __init__(
        self,
        *,
        backends: list[str] | None = None,
        env_file: str | None = None,
        postgres_access_mode: str | None = None,
        env: dict[str, Any] | None = None,
        startup_wait: float = 1.0,
        skip_if_missing: bool = True,
    ) -> None:
        self.backends = backends
        self.env_file = env_file
        self.postgres_access_mode = postgres_access_mode
        self.env = env
        self.startup_wait = startup_wait
        self.skip_if_missing = skip_if_missing
        self._launcher = launch_for_host(
            backends=self.backends,
            env_file=self.env_file,
            postgres_access_mode=self.postgres_access_mode,
            env=self.env,
            startup_wait=self.startup_wait,
            skip_if_missing=self.skip_if_missing,
        )

    def __enter__(self) -> MCPServiceLauncher:
        return self._launcher.__enter__()

    def __exit__(self, *exc) -> None:
        self._launcher.__exit__(*exc)
        return None

    @property
    def started_backends(self) -> list[str]:
        return self._launcher.started_backends()


def run_with_mcp(
    main_func: Callable[..., Any],
    *args: Any,
    backends: list[str] | None = None,
    env_file: str | None = None,
    postgres_access_mode: str | None = None,
    env: dict[str, Any] | None = None,
    startup_wait: float = 1.0,
    skip_if_missing: bool = True,
    **kwargs: Any,
) -> Any:
    """Run a host callback with MCP services managed by context."""
    with launch_for_host(
        backends=backends,
        env_file=env_file,
        postgres_access_mode=postgres_access_mode,
        env=env,
        startup_wait=startup_wait,
        skip_if_missing=skip_if_missing,
    ):
        return main_func(*args, **kwargs)


def get_available_backends(
    service: Union[MCPServiceLauncher, MCPServiceManager],
) -> list[str]:
    """Return running backends for conditional model tool routing."""
    if isinstance(service, MCPServiceManager):
        return service.started_backends
    return service.started_backends()
