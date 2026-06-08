"""Helpers to launch and manage upstream MCP implementations."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from contextlib import ContextDecorator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _load_env_file(env_file: str, env: dict[str, str]) -> dict[str, str]:
    env_path = Path(env_file)
    if not env_path.exists():
        raise FileNotFoundError(f".env file not found: {env_file}")

    with env_path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if "=" not in s:
                continue
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip().strip("\"'").strip()
    return env


def _to_text_env(raw: dict[str, Any] | None) -> dict[str, str]:
    if not raw:
        return {}
    return {str(k): str(v) for k, v in raw.items()}


def _normalize_backends(raw: list[str] | None) -> list[str]:
    if not raw:
        env_backends = os.getenv("MCP_SERVICE_BACKENDS")
        if env_backends:
            raw = [s.strip() for s in env_backends.split(",") if s.strip()]

    candidates = raw or ["postgres", "clickhouse", "mysql"]
    normalized: list[str] = []
    for name in candidates:
        b = name.strip().lower()
        if b == "pg":
            b = "postgres"
        if b not in {"postgres", "clickhouse", "mysql"}:
            raise ValueError(f"Unsupported backend: {name}")
        if b not in normalized:
            normalized.append(b)
    return normalized


def _env_bool(raw: str | None, default: bool) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "y"}


def _required_for_backend(backend: str, env: dict[str, str]) -> bool:
    if backend == "postgres":
        if "DATABASE_URI" in env or "POSTGRES_DSN" in env:
            return True
        required = ("POSTGRES_HOST", "POSTGRES_USER", "POSTGRES_PASSWORD")
        if all(k in env and env[k] != "" for k in required):
            return True
        return "POSTGRES_HOST" in env and "POSTGRES_USER" in env
    if backend == "clickhouse":
        enabled = env.get("CLICKHOUSE_ENABLED", "true").lower() == "true"
        if not enabled:
            return False
        required = ("CLICKHOUSE_HOST", "CLICKHOUSE_USER", "CLICKHOUSE_PASSWORD")
        return all(v in env for v in required)
    if backend == "mysql":
        required = ("MYSQL_USER", "MYSQL_PASSWORD")
        if not all(k in env for k in required):
            return False
        return True
    return False


@dataclass
class MCPServiceLauncher(ContextDecorator):
    """Manage lifecycle of upstream MCP services.

    - `python_executable`: python interpreter to run with.
    - `backends`: backend list (postgres/clickhouse/mysql).
    - `env`: extra env vars injected for DB credentials.
    - `env_file`: optional `.env` path loaded before startup.
    - `cwd`: working directory for backend processes.
    - `startup_wait`: delay after each spawn before continuing.
    - `postgres_args`: arguments forwarded to postgres_mcp.
    - `skip_if_missing`: skip backends that do not meet required env checks.
    """

    python_executable: str = sys.executable
    backends: list[str] | None = None
    env: dict[str, Any] | None = None
    env_file: str | None = None
    cwd: str | None = None
    ready_timeout: float = 5.0
    startup_poll_interval: float = 0.2
    startup_wait: float = 1.0
    postgres_args: list[str] | None = None
    skip_if_missing: bool = True
    processes: dict[str, subprocess.Popen[Any]] = field(default_factory=dict, init=False)
    running_backends: list[str] = field(default_factory=list, init=False)
    failed_backends: dict[str, str] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.cwd is None:
            self.cwd = os.getcwd()

    def _build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update(_to_text_env(self.env))
        if self.env_file:
            _load_env_file(self.env_file, env)
        if "DATABASE_URI" not in env and env.get("POSTGRES_DSN"):
            env["DATABASE_URI"] = env["POSTGRES_DSN"]
        return env

    def _backend_module(self, name: str) -> str:
        return f"mcp_service.bootstrap.{name}"

    def _backend_args(self, name: str) -> list[str]:
        if name == "postgres":
            return self.postgres_args or []
        return []

    def _wait_for_process_start(self, backend: str, proc: subprocess.Popen[Any], timeout: float) -> tuple[bool, str | None]:
        deadline = time.time() + max(0.1, timeout)
        while time.time() < deadline:
            if proc.poll() is not None:
                return False, f"{backend} exited during startup with code={proc.returncode}"
            time.sleep(self.startup_poll_interval)

        if proc.poll() is not None:
            return False, f"{backend} exited during startup with code={proc.returncode}"
        return True, None

    def start(self) -> "MCPServiceLauncher":
        backends = _normalize_backends(self.backends)
        env = self._build_env()
        skip_if_missing = self.skip_if_missing and _env_bool(env.get("MCP_SERVICE_SKIP_MISSING"), True)
        self.failed_backends = {}
        self.running_backends = []
        self.processes = {}

        for backend in backends:
            required = _required_for_backend(backend, env)
            if not required and not skip_if_missing:
                raise ValueError(f"Missing required env config for backend {backend}.")
            if skip_if_missing and not required:
                continue

            cmd = [self.python_executable, "-m", self._backend_module(backend)]
            cmd.extend(self._backend_args(backend))

            proc = subprocess.Popen(
                cmd,
                cwd=self.cwd,
                env=env,
                stdout=None,
                stderr=None,
                text=True,
                shell=False,
            )
            self.processes[backend] = proc
            raw_ready_timeout = env.get("MCP_SERVICE_READY_TIMEOUT", str(self.ready_timeout))
            try:
                startup_timeout = float(raw_ready_timeout)
            except (TypeError, ValueError):
                startup_timeout = self.ready_timeout
            started, reason = self._wait_for_process_start(
                backend=backend,
                proc=proc,
                timeout=startup_timeout,
            )

            if not started:
                self.failed_backends[backend] = reason or "unknown startup failure"
                self.processes.pop(backend, None)
                if not skip_if_missing:
                    raise RuntimeError(f"MCP backend '{backend}' failed to start: {reason}")
                continue

            self.running_backends.append(backend)
            time.sleep(self.startup_wait)

        if not self.processes:
            if not skip_if_missing:
                raise RuntimeError(
                    "No MCP backend started. "
                    f"Check env vars or set MCP_SERVICE_BACKENDS explicitly. "
                    f"Failures: {self.failed_backends}"
                )

        return self

    def started_backends(self) -> list[str]:
        return list(self.running_backends)

    def started_summary(self) -> dict[str, Any]:
        return {
            "running": self.started_backends(),
            "failed": dict(self.failed_backends),
        }

    def is_running(self, backend: str | None = None) -> bool:
        if backend:
            proc = self.processes.get(backend)
            return bool(proc and proc.poll() is None)

        if not self.processes:
            return False
        return any(proc.poll() is None for proc in self.processes.values())

    def stop(self, timeout: float = 5.0) -> None:
        for proc in list(self.processes.values()):
            if proc.poll() is not None:
                continue
            proc.terminate()

        for proc in list(self.processes.values()):
            if proc.poll() is not None:
                continue
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=timeout)

        self.processes = {}
        self.running_backends = []

    def wait(self, poll_interval: float = 1.0) -> None:
        try:
            while self.is_running():
                time.sleep(poll_interval)
        except KeyboardInterrupt:
            self.stop()

    def __enter__(self) -> "MCPServiceLauncher":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()


def launch_mcp_service(
    *,
    python_executable: str = sys.executable,
    backends: list[str] | None = None,
    env: dict[str, Any] | None = None,
    env_file: str | None = None,
    cwd: str | None = None,
    startup_wait: float = 1.0,
    postgres_args: list[str] | None = None,
    skip_if_missing: bool = True,
) -> MCPServiceLauncher:
    """Create and start upstream MCP services linked to host app lifecycle."""
    return MCPServiceLauncher(
        python_executable=python_executable,
        backends=backends,
        env=env,
        env_file=env_file,
        cwd=cwd,
        startup_wait=startup_wait,
        postgres_args=postgres_args,
        skip_if_missing=skip_if_missing,
    ).start()
