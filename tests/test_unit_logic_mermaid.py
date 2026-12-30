"""Exhaustive unit, boundary, adversarial, and structural validation tests for `layer3_mermaid.py`."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import pytest

from slide_logic.layer3_mermaid import (
    CLASS_DEFS,
    MERMAID_RESERVED_IDS,
    detect_mermaid_mode,
    export_logic_mermaid,
    sanitize_mermaid_id,
    sanitize_mermaid_label,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
MERMAID_SRC = REPO_ROOT / "mcp" / "slide_logic" / "layer3_mermaid.py"

_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NODE_DECL_RE = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(\["([^"]*)"\]\)|\["([^"]*)"\])\s*$')
_EDGE_RE = re.compile(
    r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:-->|-\.->|==>|<\.-\.>|<\-\.->)(?:\|"([^"]*)"\|)?\s*([A-Za-z_][A-Za-z0-9_]*)\s*$'
)
_SUBGRAPH_RE = re.compile(r'^\s*subgraph\s+([A-Za-z_][A-Za-z0-9_]*)\["([^"]*)"\]\s*$')
_CLASSDEF_RE = re.compile(r"^\s*classDef\s+([A-Za-z_][A-Za-z0-9_]*)\s+.+$")
_CLASS_RE = re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*$")


def assert_valid_mermaid_flowchart(mermaid_text: str) -> dict[str, Any]:
    """Strict structural validator for Mermaid flowchart output."""
    lines = [ln for ln in mermaid_text.splitlines() if ln.strip()]
    assert lines, "Mermaid output must not be empty"
    assert lines[0] in ("flowchart TD", "flowchart LR"), f"Bad header: {lines[0]!r}"

    declared_nodes: set[str] = set()
    declared_subgraphs: set[str] = set()
    defined_classes: set[str] = set()
    edges: list[tuple[str, str]] = []
    class_refs: list[tuple[str, str]] = []
    sg_depth = 0

    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "end":
            sg_depth -= 1
            assert sg_depth >= 0, f"Unmatched 'end' in:\n{mermaid_text}"
            continue

        m_sg = _SUBGRAPH_RE.match(line)
        if m_sg:
            sg_id, sg_lbl = m_sg.group(1), m_sg.group(2)
            assert _ID_RE.match(sg_id)
            assert sg_id.lower() not in MERMAID_RESERVED_IDS
            assert sg_id not in declared_subgraphs
            assert sg_id not in declared_nodes
            assert '"' not in sg_lbl and "<" not in sg_lbl and ">" not in sg_lbl and "\n" not in sg_lbl
            declared_subgraphs.add(sg_id)
            sg_depth += 1
            continue

        m_cd = _CLASSDEF_RE.match(line)
        if m_cd:
            defined_classes.add(m_cd.group(1))
            continue

        m_cl = _CLASS_RE.match(line)
        if m_cl:
            class_refs.append((m_cl.group(1), m_cl.group(2)))
            continue

        m_nd = _NODE_DECL_RE.match(line)
        if m_nd:
            nid = m_nd.group(1)
            lbl = m_nd.group(2) if m_nd.group(2) is not None else m_nd.group(3)
            assert _ID_RE.match(nid), f"Invalid node id: {nid!r}"
            assert nid.lower() not in MERMAID_RESERVED_IDS, f"Reserved node id leaked: {nid!r}"
            assert nid not in declared_nodes, f"Duplicate node id: {nid!r}"
            assert nid not in declared_subgraphs, f"Node/subgraph collision: {nid!r}"
            assert '"' not in lbl and "<" not in lbl and ">" not in lbl and "\n" not in lbl, (
                f"Unsafe label content: {lbl!r}"
            )
            assert lbl != "", "Node label must not be empty"
            declared_nodes.add(nid)
            continue

        m_ed = _EDGE_RE.match(line)
        if m_ed:
            src, elbl, dst = m_ed.group(1), m_ed.group(2), m_ed.group(3)
            if elbl is not None:
                assert '"' not in elbl and "<" not in elbl and ">" not in elbl and "\n" not in elbl
            edges.append((src, dst))
            continue

        raise AssertionError(f"Unrecognized Mermaid line: {line!r}\nFull diagram:\n{mermaid_text}")

    assert sg_depth == 0, f"Unclosed subgraph (depth={sg_depth}):\n{mermaid_text}"
    for src, dst in edges:
        assert src in declared_nodes, f"Dangling edge src {src!r} in:\n{mermaid_text}"
        assert dst in declared_nodes, f"Dangling edge dst {dst!r} in:\n{mermaid_text}"
    for nid, cls in class_refs:
        assert nid in declared_nodes, f"Class targets undeclared node {nid!r}"
        assert cls in defined_classes, f"Class {cls!r} used without classDef"

    return {
        "nodes": declared_nodes,
        "subgraphs": declared_subgraphs,
        "edges": edges,
        "classes": defined_classes,
    }


def _assert_no_internal_jargon(tldr: dict[str, Any]) -> None:
    joined = " ".join([tldr["headline"], tldr["status_label"], tldr["one_liner"], *tldr["bullet_points"]])
    for banned in ("DF-QuAD", "QBAF", "σ(C)", "Δσ", "1 AU", "Layout IR"):
        assert banned not in joined, f"Internal jargon {banned!r} leaked into TL;DR: {joined}"


# ===========================================================================
# Zero-ML / Zero-NumPy Import Check
# ===========================================================================
def test_zero_ml_and_numpy_imports() -> None:
    tree = ast.parse(MERMAID_SRC.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"numpy", "torch", "transformers", "sentence_transformers", "pptx", "PIL"})


# ===========================================================================
# Sanitizer Unit & Boundary Tests
# ===========================================================================
def test_sanitize_mermaid_id_reserved_digits_unicode_duplicates() -> None:
    used: set[str] = set()
    reserved_samples = ["end", "END", "subgraph", "class", "style", "graph", "default", "click", "direction", "classDef"]
    for kw in reserved_samples:
        nid = sanitize_mermaid_id(kw, used)
        assert _ID_RE.match(nid)
        assert nid.lower() not in MERMAID_RESERVED_IDS
        assert nid.startswith("N_")

    assert sanitize_mermaid_id("123slide", used) == "N_123slide"
    assert sanitize_mermaid_id("課題A", used) == "A"
    assert sanitize_mermaid_id("課題", used) == "N_node"
    assert sanitize_mermaid_id("!!!", used) == "N_node_2"
    assert sanitize_mermaid_id("", used, prefix="9") == "P_9_node"

    # Exact duplicate handling + length cap (<= 32)
    dup_ids = [sanitize_mermaid_id("alpha", used) for _ in range(4)]
    assert len(set(dup_ids)) == 4
    assert dup_ids == ["alpha", "alpha_2", "alpha_3", "alpha_4"]

    long_raw = "x" * 60
    lid1 = sanitize_mermaid_id(long_raw, used)
    lid2 = sanitize_mermaid_id(long_raw, used)
    assert len(lid1) <= 32 and len(lid2) <= 32 and lid1 != lid2


def test_sanitize_mermaid_label_adversarial_and_truncation() -> None:
    dirty = 'A "quoted"\r\n<b>bold</b><script>alert(1)</script>\t#tag; `code` | pipe \\ slash'
    clean = sanitize_mermaid_label(dirty, max_len=200)
    for forbidden in ('"', "<", ">", "#", ";", "`", "|", "\\", "\n", "\r", "\t"):
        assert forbidden not in clean
    assert "''" not in clean or "'" in clean
    assert "＜script＞" in clean

    assert sanitize_mermaid_label("") == "(無題)"
    assert sanitize_mermaid_label("   \n\t  ") == "(無題)"
    assert sanitize_mermaid_label(None, fallback="空") == "空"

    # Exact truncation boundaries
    assert sanitize_mermaid_label("12345678", max_len=8) == "12345678"
    assert sanitize_mermaid_label("123456789", max_len=8) == "1234567…"
    # Clamp max_len < 8 to 8
    assert sanitize_mermaid_label("1234567890", max_len=2) == "1234567…"


# ===========================================================================
# Validation & Auto Mode Detection Tests
# ===========================================================================
def test_invalid_inputs_and_mode_detection() -> None:
    assert export_logic_mermaid("not-a-dict")["verdict"] == "INVALID_INPUT"  # type: ignore[arg-type]
    assert export_logic_mermaid({"claim": "x"}, mode="bogus")["verdict"] == "INVALID_INPUT"
    assert export_logic_mermaid({}, mode="auto")["verdict"] == "INVALID_INPUT"
    assert export_logic_mermaid({"claim": "x"}, direction="UP")["verdict"] == "INVALID_INPUT"

    assert detect_mermaid_mode({"claim": "c", "items": []}) == "argument"
    assert detect_mermaid_mode({"target_slide_id": "S1", "slides": []}) == "deck"
    assert detect_mermaid_mode({"slide_sigmas": {"S1": 0.6}}) == "deck"
    assert detect_mermaid_mode({"deck_result": {}}) == "deck"
    assert detect_mermaid_mode({"parent": "P", "items": ["a"]}) == "hierarchy"
    assert detect_mermaid_mode({"results": [{"parent": "P", "items": ["a"]}]}) == "hierarchy"
    assert detect_mermaid_mode({"slides": [{"id": "S1", "title": "t"}]}) == "flow"
    assert detect_mermaid_mode({"slide_texts": ["a", "b"]}) == "flow"
    assert detect_mermaid_mode({"main_deck": []}) == "flow"
    assert detect_mermaid_mode({"jumps": []}) == "flow"


# ===========================================================================
# View 1: Argument
# ===========================================================================
def test_argument_view_full_fail_all_roles() -> None:
    data = {
        "verdict": "FAIL",
        "claim": 'B社CRMを"全社"一斉導入すべき\n<急ぎ>',
        "sigma_claim": 0.56,
        "pass_threshold": 0.70,
        "items": [
            {"id": "d1", "text": "失注が年3,000万円発生", "evidence_type": "quantitative", "role": "support"},
            {"id": "d2", "text": "現場入力が定着しやすい", "evidence_type": "qualitative", "role": "support"},
            {"id": "d3", "text": "解約率が下がるはず", "evidence_type": "hypothesis", "role": "support"},
            {"id": "end", "text": "初期費用4,500万円で予算超過", "evidence_type": "quantitative", "role": "attack"},
            {"id": "d5", "text": "補助金で1,200万円へ圧縮", "evidence_type": "quantitative", "role": "rebuttal", "rebuts": "end"},
            {"id": "d6", "text": "追加の補足メモ", "evidence_type": "qualitative", "role": "rebuttal", "rebuts": "missing"},
            {"id": "d7", "text": "ボタン配色の一般調査", "evidence_type": "quantitative", "role": "leap"},
            {"id": "d8", "text": "無関係な社内イベント情報", "evidence_type": "qualitative", "role": "noise"},
            "素の文字列根拠",
            {"id": "d1", "text": "重複IDの根拠", "evidence_type": "quantitative", "role": "support"},
        ],
        "missing_pillars": [{"pillar": "risk_mitigation", "label": "リスク対策"}],
        "deficiencies": [
            {"type": "UNDEFEATED_ATTACK", "target": "end", "delta_sigma": 0.14},
            {"type": "MISSING_PILLAR", "target": "リスク対策", "delta_sigma": 0.08},
        ],
    }
    res = export_logic_mermaid(data, mode="auto")
    assert res["verdict"] == "OK"
    assert res["mode"] == "argument"
    assert res["direction"] == "LR"
    assert res["mermaid_fenced"].startswith("```mermaid\nflowchart LR\n")
    assert res["mermaid_fenced"].endswith("\n```")

    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    # 1 claim + 10 items + 1 missing pillar = 12 nodes, 11 edges
    assert res["stats"]["node_count"] == 12
    assert res["stats"]["edge_count"] == 11
    assert len(parsed["nodes"]) == 12
    assert len(parsed["edges"]) == 11
    assert res["stats"]["highlight_count"] == 5  # hyp + attack + leap + noise + gap
    assert '-->|"根拠"|' in res["mermaid"]
    assert '-.->|"仮説"|' in res["mermaid"]
    assert '-.->|"反論"|' in res["mermaid"]
    assert '-->|"反論に回答"|' in res["mermaid"]
    assert '-->|"補足"|' in res["mermaid"]
    assert '-.->|"因果不足"|' in res["mermaid"]
    assert '-.->|"要整理"|' in res["mermaid"]
    assert '-.->|"不足"|' in res["mermaid"]
    assert "要補強（説得力 56/100・目安 70 未満）" in res["tldr"]["status_label"]
    assert any("+14pt" in b for b in res["tldr"]["bullet_points"])
    _assert_no_internal_jargon(res["tldr"])


def test_argument_view_pass_and_no_styles() -> None:
    res = export_logic_mermaid(
        {"verdict": "PASS", "claim": "小規模PoCを実施する", "sigma_claim": 0.82, "items": [{"id": "a", "text": "工数削減", "evidence_type": "quantitative", "role": "support"}]},
        mode="argument",
        direction="TD",
        include_styles=False,
    )
    assert res["direction"] == "TD"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert not parsed["classes"]
    assert "言い切れる（説得力 82/100）" in res["tldr"]["status_label"]
    _assert_no_internal_jargon(res["tldr"])


# ===========================================================================
# View 2: Deck Argument DAG
# ===========================================================================
def test_deck_view_with_fix_paradoxes_and_flagged_edges() -> None:
    data = {
        "slides": [
            {"id": "S1", "claim": "市場成長の仮説"},
            {"id": "S2", "claim": "中間試算"},
            {"id": "S3", "claim": "移行リスク"},
            {"id": "S4", "claim": "全社導入を決定する"},
            {"id": "end", "claim": "孤立した補足"},
        ],
        "edges": [
            {"src": "S1", "dst": "S2", "kind": "support"},
            {"src": "S2", "dst": "S4", "kind": "support"},
            {"src": "S3", "dst": "S4", "kind": "attack"},
            {"src": "S1", "dst": "NON_EXISTENT", "kind": "support"},
        ],
        "deck_result": {
            "verdict": "FAIL",
            "target_slide_id": "S4",
            "sigma_target": 0.62,
            "pass_threshold": 0.70,
            "laundering_detected": True,
            "slide_sigmas": {"S1": 0.58, "S2": 0.60, "S3": 0.75, "S4": 0.62, "end": 0.50},
            "paradoxes": [
                {"type": "DISCONNECTED_ARGUMENT", "slide_id": "end"},
                {"type": "CIRCULAR_ARGUMENT", "slide_ids": ["S1", "S2"]},
            ],
            "bottlenecks": {"top_bottleneck_slide": "S2"},
            "edge_semantics": {"flagged_edges": [{"src": "S1", "dst": "S2"}]},
        },
        "fix_result": {
            "total_cost": 1,
            "minimal_fixes": [{"slide_id": "S1", "action": "定量根拠を追加"}],
        },
    }
    res = export_logic_mermaid(data, mode="auto")
    assert res["verdict"] == "OK"
    assert res["mode"] == "deck"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert len(parsed["nodes"]) == 5
    assert len(parsed["edges"]) == 3  # dangling NON_EXISTENT skipped safely
    assert '==>|"根拠(関連弱)"|' in res["mermaid"]
    assert '-.->|"反論"|' in res["mermaid"]
    assert "[最短修正] S1:" in res["mermaid"]
    assert "[要確認] S2:" in res["mermaid"]
    assert 'S_end["[要確認] end:' in res["mermaid"]
    assert any("仮説の積み上げ" in b for b in res["tldr"]["bullet_points"])
    assert any("コスト 1" in b for b in res["tldr"]["bullet_points"])
    _assert_no_internal_jargon(res["tldr"])


def test_deck_view_slide_sigmas_only() -> None:
    res = export_logic_mermaid({"slide_sigmas": {"A": 0.81, "B": 0.74}, "verdict": "PASS", "sigma_target": 0.74})
    assert res["mode"] == "deck"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert len(parsed["nodes"]) == 2
    assert "最終結論は妥当（説得力 74/100）" in res["tldr"]["status_label"]


# ===========================================================================
# View 3: Hierarchy (lint_slide + lint_outline + raw)
# ===========================================================================
def test_hierarchy_view_clustering_umbrella_and_pairs() -> None:
    data = {
        "status": "FAIL",
        "parent": "内製化支援",
        "nodes": [
            {"index": 0, "text": "採用強化", "status": "too_abstract"},
            {"index": 1, "text": "AI開発アセット整備", "status": "ok"},
            {"index": 2, "text": "AI要件定義アセット整備", "status": "ok"},
            {"index": 3, "text": "Gitハンズオン実施", "status": "too_concrete"},
            {"index": 4, "text": "未分類の補足タスク", "status": "ok"},
        ],
        "clustering": {
            "available": True,
            "recommended_k": 2,
            "options": {
                "2": {
                    "groups": [
                        {
                            "head_index": 1,
                            "head_text": "AI開発アセット整備",
                            "needs_new_umbrella_heading": True,
                            "member_indices": [1, 2],
                        },
                        {
                            "head_index": 0,
                            "head_text": "採用強化",
                            "needs_new_umbrella_heading": False,
                            "member_indices": [0, 3],
                        },
                    ]
                }
            },
        },
        "pair_candidates": [
            {"parent_index": 1, "child_index": 2, "kind": "directed_containment"},
            {"parent_index": 0, "child_index": 3, "kind": "ambiguous_overlap"},
        ],
    }
    res = export_logic_mermaid(data, mode="auto")
    assert res["mode"] == "hierarchy"
    assert res["direction"] == "TD"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert res["stats"]["subgraph_count"] == 2
    assert len(parsed["subgraphs"]) == 2
    assert "[上位見出し案が必要]" in res["mermaid"]
    assert "[細かすぎ]" in res["mermaid"]
    assert "[広すぎ]" in res["mermaid"]
    assert '-.->|"包含関係?"|' in res["mermaid"]
    assert '<-.->|"内容重複?"|' in res["mermaid"]
    assert len(parsed["nodes"]) == 7  # 1 root + 5 items + 1 umbrella
    assert any("包含関係 1 件・内容重複 1 件" in b for b in res["tldr"]["bullet_points"])
    _assert_no_internal_jargon(res["tldr"])


def test_hierarchy_view_outline_multilevel() -> None:
    data = {
        "results": [
            {
                "path": "内製化支援",
                "parent": "内製化支援",
                "status": "WARN",
                "nodes_summary": [
                    {"text": "採用強化", "status": "ok"},
                    {"text": "基盤整備", "status": "ok"},
                ],
            },
            {
                "path": "内製化支援 > 基盤整備",
                "parent": "基盤整備",
                "status": "FAIL",
                "nodes_summary": [
                    {"text": "CI設定ファイル修正", "status": "too_concrete"},
                    {"text": "テスト標準化", "status": "ok"},
                ],
            },
        ]
    }
    res = export_logic_mermaid(data, mode="auto")
    assert res["mode"] == "hierarchy"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert len(parsed["nodes"]) == 5  # 基盤整備 reused across levels!
    assert len(parsed["edges"]) == 4
    assert "FAIL 1・WARN 1" in res["tldr"]["status_label"]


def test_hierarchy_view_raw_items() -> None:
    res = export_logic_mermaid({"parent": "売上拡大", "items": ["新規獲得", "継続率改善", "単価向上"]})
    assert res["mode"] == "hierarchy"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert len(parsed["nodes"]) == 4
    assert len(parsed["edges"]) == 3


# ===========================================================================
# View 4: Flow (Deck progression + budget + integrity + BFS orphans)
# ===========================================================================
def test_flow_view_combined_budget_flow_integrity() -> None:
    data = {
        "slides": [
            {"id": "M1", "title": "背景と課題", "references": ["A1"]},
            {"id": "M2", "title": "別トピックの雑談", "references": []},
            {"id": "M3", "title": "解決策", "references": []},
            {"id": "M4", "title": "効果検証", "references": []},
        ],
        "budget_result": {
            "time_budget_sec": 300,
            "total_allocated_sec": 240,
            "main_deck": [
                {"id": "M1", "title": "背景と課題", "allocated_sec": 60},
                {"id": "M2", "title": "別トピックの雑談", "allocated_sec": 60},
                {"id": "M3", "title": "解決策", "allocated_sec": 60},
                {"id": "M4", "title": "効果検証", "allocated_sec": 60},
            ],
            "appendix_slides": [
                {"id": "A1", "title": "詳細見積", "est_sec": 45},
                {"id": "A2", "title": "迷子データ", "est_sec": 30},
            ],
        },
        "flow_result": {
            "jumps": [
                {"from_index": 0, "to_index": 1, "level": "WARN"},
                {"from_index": 1, "to_index": 2, "level": "REVIEW"},
            ],
            "local_detours": [{"slide_index": 1, "level": "WARN"}],
            "redundancies": [{"pair": [0, 3], "level": "WARN"}],
            "backtracks": [{"slide_index": 3, "returns_to_index": 0, "level": "WARN"}],
        },
        "integrity_result": {
            "summary": {"orphan_appendix_ids": ["A2"]},
            "violations": [{"code": "INT_ORPHAN_APPENDIX", "slide_id": "A2"}],
        },
    }
    res = export_logic_mermaid(data, mode="flow")
    assert res["verdict"] == "OK"
    parsed = assert_valid_mermaid_flowchart(res["mermaid"])
    assert res["stats"]["subgraph_count"] == 2
    assert len(parsed["nodes"]) == 6
    assert '-.->|"話題ジャンプ⚠"|' in res["mermaid"]
    assert '-.->|"つなぎ要確認"|' in res["mermaid"]
    assert '<-.->|"内容かぶり"|' in res["mermaid"]
    assert '-.->|"話が戻る"|' in res["mermaid"]
    assert '-.->|"参照"|' in res["mermaid"]
    assert "[寄り道?]" in res["mermaid"]
    assert "[迷子Appendix] A2:" in res["mermaid"]
    assert "構成の見直しポイントあり" in res["tldr"]["status_label"]
    assert any("A2" in b for b in res["tldr"]["bullet_points"])
    _assert_no_internal_jargon(res["tldr"])


def test_flow_view_raw_bfs_orphan_and_slide_texts() -> None:
    raw = {
        "slides": [
            {"id": "M1", "title": "結論", "role": "main", "references": ["A1"]},
            {"id": "A1", "title": "参照あり", "role": "appendix", "references": []},
            {"id": "A2", "title": "参照なし", "role": "appendix", "references": []},
        ]
    }
    res = export_logic_mermaid(raw, mode="auto")
    assert res["mode"] == "flow"
    assert_valid_mermaid_flowchart(res["mermaid"])
    assert "[迷子Appendix] A2:" in res["mermaid"]
    assert "[迷子Appendix] A1:" not in res["mermaid"]

    txt_res = export_logic_mermaid({"slide_texts": ["現状", "課題", "提案", "まとめ"]})
    assert txt_res["mode"] == "flow"
    parsed = assert_valid_mermaid_flowchart(txt_res["mermaid"])
    assert len(parsed["nodes"]) == 4 and len(parsed["edges"]) == 3
    assert "流れはスムーズ" in txt_res["tldr"]["status_label"]

    # Flow from jumps-only dict
    jump_res = export_logic_mermaid(
        {"jumps": [{"from_index": 0, "to_index": 1, "level": "WARN", "texts": ["前段", "急な別話"]}]}
    )
    assert jump_res["mode"] == "flow"
    parsed_j = assert_valid_mermaid_flowchart(jump_res["mermaid"])
    assert len(parsed_j["nodes"]) == 2 and len(parsed_j["edges"]) == 1


def test_mermaid_stats_deficiencies_and_edge_branches() -> None:
    # Exact invalid stats check
    inv = export_logic_mermaid({}, mode="auto")
    assert inv["stats"] == {"node_count": 0, "edge_count": 0, "subgraph_count": 0, "highlight_count": 0}

    # Exact deck stats, empty claim/target fallbacks, bool scores rejected, deficiency translations
    arg_w = export_logic_mermaid(
        {
            "claim": "",
            "verdict": "FAIL",
            "sigma_claim": True,
            "items": [],
            "deficiencies": [
                {"type": "MISSING_WARRANT", "target": "w1", "delta_sigma": 0.08},
            ],
        },
        mode="argument",
    )
    assert arg_w["stats"] == {"node_count": 1, "edge_count": 0, "subgraph_count": 0, "highlight_count": 0}
    assert "因果" in " ".join(arg_w["tldr"]["bullet_points"])
    assert "説得力 " not in arg_w["tldr"]["status_label"]

    arg_weak = export_logic_mermaid(
        {
            "claim": "案A",
            "verdict": "PASS",
            "items": [],
            "deficiencies": [{"type": "WEAK_EVIDENCE", "delta_sigma": 0.0}],
        },
        mode="argument",
    )
    assert "定量データ補強" in " ".join(arg_weak["tldr"]["bullet_points"])

    arg_fb = export_logic_mermaid(
        {
            "claim": "案B",
            "items": [{"id": "a", "text": "懸念1", "role": "attack"}],
            "deficiencies": [{"type": "CUSTOM_ISSUE", "detail": "σ(C)とΔσを確認"}],
        },
        mode="argument",
    )
    assert arg_fb["stats"]["highlight_count"] == 1
    assert "懸念・反論：1 件" in " ".join(arg_fb["tldr"]["bullet_points"])
    _assert_no_internal_jargon(arg_fb["tldr"])

    # Exact deck stats + code-based paradox + blank fix slide_id ignored
    dk = export_logic_mermaid(
        {
            "slides": [{"id": "A", "claim": "前提"}, {"id": "B", "claim": "結論"}],
            "edges": [{"src": "A", "dst": "B", "kind": "support"}],
            "target_slide_id": "B",
            "paradoxes": [{"code": "SIGN_CONFLICT_PATH", "slide_id": "A"}],
            "minimal_fixes": [{"slide_id": ""}],
        },
        mode="deck",
    )
    assert dk["stats"] == {"node_count": 2, "edge_count": 1, "subgraph_count": 0, "highlight_count": 1}
    assert "賛成と反対" in " ".join(dk["tldr"]["bullet_points"])

    # Exact outline stats
    ol = export_logic_mermaid(
        {
            "results": [
                {"path": "P", "parent": "P", "status": "PASS", "nodes_summary": [{"text": "X", "status": "ok"}, {"text": "Y", "status": "too_abstract"}]},
            ]
        },
        mode="hierarchy",
    )
    assert ol["stats"] == {"node_count": 3, "edge_count": 2, "subgraph_count": 0, "highlight_count": 1}

    # Exact 60s formatting boundary in flow view
    fl = export_logic_mermaid(
        {
            "budget_result": {
                "time_budget_sec": 60,
                "total_allocated_sec": 60,
                "main_deck": [{"id": "M1", "title": "結論", "allocated_sec": 60}],
                "appendix_slides": [{"id": "A1", "title": "補足", "est_sec": True}],
            }
        },
        mode="flow",
    )
    assert "(1分)" in fl["mermaid"]
    assert fl["stats"] == {"node_count": 2, "edge_count": 0, "subgraph_count": 2, "highlight_count": 0}

    # Story view exact stats + self-prereq skipped + concern fallback text + hyp badge
    st = export_logic_mermaid(
        {
            "theme": "T",
            "verdict": "INCOMPLETE",
            "deficit_total": 3,
            "readiness_pct": 25,
            "story_beats": [
                {"id": "b1", "label": "B1", "required": True, "level": 1, "prereqs": ["b1"], "fragment_ids": ["f1"]},
                {"id": "b2", "label": "B2", "required": True, "level": 0, "prereqs": ["b1"], "fragment_ids": []},
            ],
            "unaddressed_concerns": [{"id": "c1", "text": ""}],
            "next_questions": [],
        },
        mode="story",
    )
    assert_valid_mermaid_flowchart(st["mermaid"])
    assert st["stats"] == {"node_count": 3, "edge_count": 2, "subgraph_count": 0, "highlight_count": 3}
    assert "[仮説のみ] B1 (1件)" in st["mermaid"]
    assert "[未対応の懸念] c1" in st["mermaid"]

