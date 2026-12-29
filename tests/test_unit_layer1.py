"""Fine-grained unit tests for Layer 1 geometry, text extraction, clustering, glossary, and MCP tools."""

from __future__ import annotations

import asyncio
import json
import math
from pathlib import Path

import numpy as np
import pytest

import slide_logic_mcp as srv
from slide_logic.layer1_geometry import (
    DemoEmbedder,
    SlideLogicEngine,
    agglomerative_clusters,
    build_clustering_proposals,
    build_depth_layers,
    clean_md_label,
    cos_sim,
    extract_candidate_terms,
    l2_normalize,
    load_glossary,
    parse_markdown_outline,
    save_glossary_entries,
    sigmoid,
    silhouette_from_sim,
    softmax_1d,
)


def _call_tool(mcp, name: str, args: dict):
    res = asyncio.run(mcp.call_tool(name, args))
    if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], dict):
        return res[1]
    if isinstance(res, list) and res:
        txt = getattr(res[0], "text", "")
        return json.loads(txt) if txt else {}
    return res


def test_math_helpers():
    zero = np.zeros(4, dtype=np.float32)
    assert np.allclose(l2_normalize(zero), zero)
    v = l2_normalize(np.array([3.0, 4.0], dtype=np.float32))
    assert math.isclose(float(np.linalg.norm(v)), 1.0, rel_tol=1e-6)
    assert math.isclose(cos_sim(np.array([1.0, 0.0]), np.array([1.0, 0.0])), 1.0, rel_tol=1e-6)
    assert math.isclose(cos_sim(np.array([1.0, 0.0]), np.array([0.0, 1.0])), 0.0, abs_tol=1e-6)
    assert math.isclose(sigmoid(0.0), 0.5, rel_tol=1e-6)
    assert 0.0 < sigmoid(-100.0) < 1e-6
    assert 1.0 - 1e-6 < sigmoid(100.0) < 1.0
    p = softmax_1d([1.0, 2.0, 3.0])
    assert math.isclose(sum(p), 1.0, rel_tol=1e-9)
    assert p[2] > p[1] > p[0]


def test_extract_candidate_terms_and_clean_md():
    assert clean_md_label("**太字** __下線__ `code` [リンク](https://example.com)") == "太字 下線 code リンク"
    terms = extract_candidate_terms([
        "「VXN連携」とAPIゲートウェイ整備",
        "クラウド移行体制の見直し",
        "12345 こと 推進",
    ])
    assert "VXN連携" in terms
    assert any("API" in t for t in terms)
    assert "クラウド" in terms
    assert "12345" not in terms
    assert "推進" not in terms


def test_parse_markdown_outline_hierarchy():
    md = """
# 親A
- 子A1
  - 孫1
  - 孫2
- 子A2
## 親B
1. 項目1
2. 項目2
"""
    groups = parse_markdown_outline(md)
    parents = [g["parent"] for g in groups]
    assert "親A" in parents
    assert "子A1" in parents
    assert "親B" in parents
    assert parse_markdown_outline("# 単一見出しのみ\n- 1個だけ") == []


def test_clustering_and_silhouette_helpers():
    sim = [
        [1.0, 0.9, 0.1, 0.1],
        [0.9, 1.0, 0.1, 0.1],
        [0.1, 0.1, 1.0, 0.85],
        [0.1, 0.1, 0.85, 1.0],
    ]
    cls = agglomerative_clusters(sim, 2)
    assert len(cls) == 2
    sil = silhouette_from_sim(sim, cls)
    assert sil > 0.5
    assert silhouette_from_sim(sim, [list(range(4))]) == -1.0
    assert silhouette_from_sim(sim, [[i] for i in range(4)]) == -1.0

    # Small input (< 4)
    assert build_clustering_proposals(["a", "b"], [[1, 0], [0, 1]], [0.0, 0.1])["available"] is False
    prop = build_clustering_proposals(["a", "b", "c", "d"], sim, [-0.3, 0.1, 0.0, 0.4])
    assert prop["available"] is True
    assert prop["recommended_k"] in (2, 3)

    # Depth layers
    assert build_depth_layers(["a", "b"], [0.0, 1.0]) == []
    assert build_depth_layers(["a", "b", "c"], [0.0, 0.05, 0.1]) == []
    layers = build_depth_layers(["top", "mid", "bot"], [-0.5, 0.0, 0.5])
    assert len(layers) == 3


def test_glossary_io_and_expansion(tmp_path: Path):
    gp = tmp_path / "glossary.json"
    gp.write_text(json.dumps({"global": {"DX": "デジタル変革", "CRM": "顧客管理"}}, ensure_ascii=False), encoding="utf-8")
    g = load_glossary(str(gp), {"API": "接続仕様"})
    assert g["DX"] == "デジタル変革" and g["API"] == "接続仕様"

    eng = SlideLogicEngine(DemoEmbedder())
    assert eng.expand_with_glossary("CRM", g, False) == ("CRM", [])
    exp, keys = eng.expand_with_glossary("CRM", g, True)
    assert "顧客管理" in exp and keys == ["CRM"]
    exp2, keys2 = eng.expand_with_glossary("DXとCRMとAPI連携", g, True)
    assert len(keys2) == 3 and "デジタル変革" in exp2

    out = save_glossary_entries(str(tmp_path / "new_g.json"), {"PoC": "概念実証", "  ": "空"})
    assert out["total_terms"] == 1


def test_lint_slide_branches_and_errors():
    eng = SlideLogicEngine(DemoEmbedder())
    assert eng.lint_slide("親", ["", "  "], {})["status"] == "EMPTY"
    assert eng.lint_slide("親", ["項目1"], {})["item_count"] == 1
    assert eng.lint_slide("親", ["項目1", "項目2"], {})["item_count"] == 2

    # Force depth outliers using tight threshold
    r_depth = eng.lint_slide(
        "内製化支援",
        ["採用", "基盤", "ハンズオン", "非常に具体的で詳細な現場作業手順ステップを網羅したドキュメント作成"],
        {},
        thresholds={"depth_dev_au": 0.05, "spread_au": 0.05},
    )
    codes = {w["code"] for w in r_depth["warnings"]}
    assert codes & {"DEPTH_TOO_CONCRETE", "DEPTH_TOO_ABSTRACT", "GRANULARITY_WIDE_SPREAD"}

    # Force wide spread without outlier
    r_spread = eng.lint_slide(
        "内製化支援",
        ["a", "b", "c", "d"],
        {},
        thresholds={"depth_dev_au": 10.0, "spread_au": 0.01},
    )
    assert any(w["code"] == "GRANULARITY_WIDE_SPREAD" for w in r_spread["warnings"])

    # Force containment / overlap via low similarity thresholds
    r_pair = eng.lint_slide(
        "親",
        ["項目A", "項目B", "項目C"],
        {},
        thresholds={"sim_abs": -1.0, "sim_margin": -1.0, "contain_diff_au": 0.0},
    )
    assert any(w["code"] == "CONTAINMENT_CONFLICT" for w in r_pair["warnings"])

    r_ov = eng.lint_slide(
        "親",
        ["項目A", "項目B", "項目C"],
        {},
        thresholds={"sim_abs": -1.0, "sim_margin": -1.0, "contain_diff_au": 99.0},
    )
    assert any(w["code"] == "OVERLAP_CONFIRMATION" for w in r_ov["warnings"])

    assert eng.lint_outline("# 見出しのみ", {})["status"] == "EMPTY"

    with pytest.raises(ValueError):
        eng.evaluate_rewrites("親", ["a", "b"], 5, ["c"], {})


def test_outline_nesting_depth_span_and_scan_bounds():
    eng = SlideLogicEngine(DemoEmbedder())
    # Deeply nested markdown outline with heading levels and bullet stacks
    md = "# 親方針\n## 中分類A\n- 施策1\n  - 詳細1\n  - 詳細2\n- 施策2\n## 中分類B\n- 施策3\n- 施策4\n"
    out = eng.lint_outline(md, {})
    assert out["summary"]["total_parent_nodes"] >= 3
    for node in out["results"]:
        if "depth_span_au" in node:
            assert node["depth_span_au"] >= 0.0

    # Short 1-char token and overly long >16-char token should be filtered by scan_terms
    sc = eng.scan_terms(["A", "超長文すぎる未知の専門用語文字列テストケースです", "CRM連携確認"], glossary={})
    cand_terms = {c["term"] for c in sc.get("unknown_candidates", []) + sc.get("polysemous_candidates", [])}
    assert "A" not in cand_terms
    assert "超長文すぎる未知の専門用語文字列テストケースです" not in cand_terms


def test_all_7_layer1_mcp_tools(tmp_path: Path):
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    mcp = srv.build_mcp_server(holder)
    gp = str(tmp_path / "g.json")

    _call_tool(mcp, "update_glossary", {"glossary_path": gp, "entries": {"アセット": "開発支援ツール群"}})
    assert _call_tool(mcp, "get_glossary", {"glossary_path": gp})["total_terms"] == 1
    sc = _call_tool(mcp, "scan_unknown_terms", {"texts": ["VXN連携", "ガバナンス整備"], "glossary_path": gp})
    assert sc["total_scanned"] >= 2
    ls = _call_tool(mcp, "lint_slide", {"parent": "開発", "items": ["設計", "実装", "検証"], "glossary_path": gp})
    assert ls["item_count"] == 3
    lo = _call_tool(mcp, "lint_outline", {"markdown_outline": "# 親\n- 子1\n- 子2\n", "glossary_path": gp})
    assert lo["summary"]["total_parent_nodes"] == 1
    rw = _call_tool(mcp, "evaluate_rewrites", {"parent": "売上", "items": ["新規", "単価", "色変更"], "target_index": 2, "candidates": ["継続率", "解約率"], "glossary_path": gp})
    assert rw["best_candidate"] is not None
    html_out = str(tmp_path / "l1.html")
    ex = _call_tool(mcp, "export_visual_map", {"parent": "売上", "items": ["新規", "単価"], "output_path": html_out, "glossary_path": gp})
    assert Path(ex["output_path"]).exists()
