"""Pytest setup: expose mcp/ on sys.path WITHOUT creating mcp/__init__.py."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MCP_DIR = os.environ.get("SLIDE_STACK_MCP_DIR") or str(REPO_ROOT / "mcp")
if MCP_DIR not in sys.path:
    sys.path.insert(0, MCP_DIR)
