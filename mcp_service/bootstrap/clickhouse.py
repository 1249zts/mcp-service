"""Run mcp-clickhouse directly from the checked-out source package."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _vendor_path() -> str:
    return str(Path(__file__).resolve().parents[2] / "vendor_sources" / "clickhouse")


def _ensure_import_path() -> None:
    vendor_path = _vendor_path()
    if Path(vendor_path).exists() and vendor_path not in sys.path:
        sys.path.insert(0, vendor_path)
        os.environ.setdefault("PYTHONPATH", vendor_path)


def main() -> None:
    try:
        from mcp_clickhouse.main import main as _clickhouse_main
    except ModuleNotFoundError:
        _ensure_import_path()
        from mcp_clickhouse.main import main as _clickhouse_main

    _clickhouse_main()


if __name__ == "__main__":
    main()
