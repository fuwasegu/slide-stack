"""Regression tests for the unified `skills/slide-stack/` single front-door layout."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import slide_logic_mcp as srv

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
MAIN_SKILL_DIR = SKILLS_DIR / "slide-stack"
SKILL_MD = MAIN_SKILL_DIR / "SKILL.md"


def test_single_unified_skill_directory() -> None:
    entries = sorted(p.name for p in SKILLS_DIR.iterdir() if p.is_dir())
    assert entries == ["slide-stack"]
    assert SKILL_MD.is_file()


def test_skill_frontmatter_and_ux_contract() -> None:
    text = SKILL_MD.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert m is not None, "SKILL.md must start with YAML frontmatter"
    fm = m.group(1)
    assert "name: slide-stack" in fm
    assert "description:" in fm

    # Start announcement (superpowers style) + completion status block (gstack style)
    assert "[slide-stack]" in text
    assert "STATUS: PASS | CONCERNS | BLOCKED | NEEDS_INPUT" in text
    assert "CHECKED:" in text
    assert "NEXT:" in text


def test_skill_references_all_26_mcp_tools() -> None:
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    mcp = srv.build_mcp_server(holder)
    registered = {t.name for t in asyncio.run(mcp.list_tools())}
    assert len(registered) == 26

    skill_text = SKILL_MD.read_text(encoding="utf-8")
    missing = sorted(name for name in registered if f"`{name}`" not in skill_text)
    assert missing == [], f"MCP tools missing from skills/slide-stack/SKILL.md: {missing}"


def test_all_reference_links_resolve_and_nonempty() -> None:
    text = SKILL_MD.read_text(encoding="utf-8")
    refs = set(re.findall(r"\((references/[A-Za-z0-9_.-]+\.md)\)", text))
    assert len(refs) == 5
    for rel in refs:
        target = MAIN_SKILL_DIR / rel
        assert target.is_file(), f"Missing reference file: {rel}"
        assert target.stat().st_size > 200, f"Reference file unexpectedly tiny: {rel}"
