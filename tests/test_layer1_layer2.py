"""Regression tests for Layer 1 (7 tools), Layer 2 (3 tools + DF-QuAD invariants),
all 14 registered MCP tools, and 3-layer independent lazy loading.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import slide_logic_mcp as srv


EXPECTED_28_TOOLS = {
    # Layer 1 (12)
    "scan_unknown_terms",
    "get_glossary",
    "update_glossary",
    "lint_slide",
    "lint_outline",
    "evaluate_rewrites",
    "export_visual_map",
    "rank_information_contribution",
    "audit_mece_coverage",
    "lint_deck_flow",
    "lint_matrix_axes",
    "audit_deck_numbers",
    "audit_title_body_grounding",
    # Layer 2 (5)
    "solve_argument",
    "evaluate_argument_edits",
    "export_argument_map",
    "solve_deck_argument",
    "find_minimal_argument_fix",
    # Layer 3 (10 — Blueprint AST / Layout IR / A11y / Integrity / Mermaid / Story / Verbalization; rendering delegated to host agent)
    "suggest_slide_topology",
    "lint_slide_layout",
    "evaluate_layout_edits",
    "lint_deck_visual_rhythm",
    "allocate_deck_budget",
    "audit_deck_accessibility",
    "audit_deck_integrity",
    "export_logic_mermaid",
    "audit_story_skeleton",
    "lint_verbalization",
}


def _call_tool_sync(mcp, name: str, args: dict):
    result = asyncio.run(mcp.call_tool(name, args))
    # FastMCP returns (content_list, structured_dict) or list[TextContent]
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], dict):
        return result[1]
    if isinstance(result, list) and result:
        txt = getattr(result[0], "text", "")
        return json.loads(txt) if txt else {}
    return result


def test_mcp_exposes_exact_28_tools():
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    mcp = srv.build_mcp_server(holder)
    tools = asyncio.run(mcp.list_tools())
    names = {t.name for t in tools}
    assert names == EXPECTED_28_TOOLS
    assert holder._l1 is None and holder._l2 is None


def test_three_layer_independent_lazy_load(tmp_path: Path):
    """Layer 3 MUST never load Harrier (_l1) or Qwen (_l2); Layer 1 MUST never load Qwen (_l2)."""
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    mcp = srv.build_mcp_server(holder)
    assert holder._l1 is None and holder._l2 is None

    # Call all 4 Layer 3 tools
    topo = _call_tool_sync(mcp, "suggest_slide_topology", {"primary_logic": "contrast", "page_role": "decision"})
    assert topo["candidates"]
    slide = {
        "id": "lazy_s1",
        "title": "推奨案は効果とリスク統制の両面で優位",
        "lead_message": "評価比較と推奨方針を整理する。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": topo["candidates"][0]["ast_skeleton"],
        "overlays": topo["candidates"][0].get("recommended_overlays", []),
    }
    res_l3 = _call_tool_sync(mcp, "lint_slide_layout", {"slide_ast": slide})
    assert res_l3["verdict"] in ("PASS", "WARN")
    ed_l3 = _call_tool_sync(mcp, "evaluate_layout_edits", {"slide_ast": slide, "include_auto_repairs": True})
    assert "baseline" in ed_l3
    assert "layout_ir" in res_l3 and "root" in res_l3["layout_ir"]
    rhythm = _call_tool_sync(mcp, "lint_deck_visual_rhythm", {"slides_ast": [slide]})
    assert rhythm["verdict"] in ("PASS", "WARN")
    nums = _call_tool_sync(mcp, "audit_deck_numbers", {
        "metric_ledger": [
            {"slide": "S1", "entity": "案件", "metric": "費用", "period": "導入時", "value": 1200, "unit": "万円"},
            {"slide": "S2", "entity": "案件", "metric": "費用", "period": "導入時", "value": 0.12, "unit": "億円"},
        ],
    })
    assert nums["verdict"] == "PASS"
    bud = _call_tool_sync(mcp, "allocate_deck_budget", {
        "slides": [
            {"id": "S1", "title": "結論", "est_sec": 30, "value": 40.0, "mandatory": True},
            {"id": "S2", "title": "補足", "est_sec": 60, "value": 20.0},
        ],
        "time_budget_sec": 120,
    })
    assert bud["status"] == "OPTIMAL" and bud["total_allocated_sec"] == 120

    mm = _call_tool_sync(mcp, "export_logic_mermaid", {
        "data": {"parent": "売上拡大", "items": ["新規獲得", "継続率改善"]},
        "mode": "auto",
    })
    assert mm["verdict"] == "OK" and mm["mode"] == "hierarchy" and mm["mermaid"].startswith("flowchart ")

    st = _call_tool_sync(mcp, "audit_story_skeleton", {
        "theme": "社内検索AI導入",
        "fragments": [{"id": "F1", "text": "AI検索を入れたい", "beat": "solution", "evidence_type": "hypothesis"}],
    })
    assert st["verdict"] == "INCOMPLETE" and "STORY_UNSUPPORTED_LEAP" in st["issue_codes"]

    vb = _call_tool_sync(mcp, "lint_verbalization", {
        "title": "現状の課題",
        "items": ["業務を大幅に効率化する"],
    })
    assert vb["verdict"] == "WARN" and "VERB_TOPIC_ONLY_HEADING" in vb["issue_codes"]

    # Pure deterministic solve_deck_argument must also leave _l1 and _l2 unloaded
    dag_res = _call_tool_sync(mcp, "solve_deck_argument", {
        "slides": [
            {"id": "S1", "claim": "前提", "items": [{"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.9}]},
            {"id": "S2", "claim": "結論", "items": []},
        ],
        "edges": [{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9}],
        "target_slide_id": "S2",
        "check_edge_semantics": False,
    })
    assert dag_res["verdict"] == "PASS"

    fix_res = _call_tool_sync(mcp, "find_minimal_argument_fix", {
        "slides": [
            {"id": "S1", "claim": "試算", "items": [{"id": "h1", "evidence_type": "hypothesis", "role": "support", "weight": 0.9}]},
            {"id": "S2", "claim": "結論", "items": [{"id": "h2", "evidence_type": "hypothesis", "role": "support", "weight": 0.72}, {"id": "a1", "evidence_type": "qualitative", "role": "attack", "weight": 0.45}]},
        ],
        "edges": [{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.92}],
        "target_slide_id": "S2",
    })
    assert fix_res["status"] == "OPTIMAL" and fix_res["total_cost"] == 1

    # CRITICAL ASSERTION: both Layer 1 and Layer 2 are STILL completely unloaded!
    assert holder._l1 is None, "Layer 3 and pure Deck DAG MUST NOT load Layer 1 Embedder!"
    assert holder._l2 is None, "Layer 3 and pure Deck DAG MUST NOT load Layer 2 LLM Scorer!"

    # Now call Layer 1 tools -> loads _l1 ONLY, _l2 stays None
    gpath = str(tmp_path / "glossary.json")
    _call_tool_sync(mcp, "update_glossary", {"glossary_path": gpath, "entries": {"CRM": "顧客管理システム"}})
    g = _call_tool_sync(mcp, "get_glossary", {"glossary_path": gpath})
    assert g["total_terms"] == 1
    assert holder._l1 is None and holder._l2 is None  # glossary I/O doesn't even need _l1

    ls = _call_tool_sync(mcp, "lint_slide", {"parent": "売上拡大", "items": ["新規獲得", "継続率改善", "単価向上"]})
    assert ls["item_count"] == 3
    tb = _call_tool_sync(mcp, "audit_title_body_grounding", {"title": "売上拡大", "body_items": ["新規獲得", "継続率改善"]})
    assert tb["pythagoras_err"] < 1e-9
    assert holder._l1 is not None
    assert holder._l2 is None, "Layer 1 MUST NOT load Layer 2 LLM Scorer!"

    # Now call Layer 2 tool -> loads _l2
    arg = _call_tool_sync(mcp, "solve_argument", {
        "claim": "CRMを導入すべき",
        "items": [{"id": "d0", "text": "失注が年3,000万円", "evidence_type": "quantitative", "role_override": "support"}],
    })
    assert "sigma_claim" in arg
    assert holder._l2 is not None


def test_lightweight_mode_never_loads_llm_scorer():
    holder = srv.DualLazyEngineHolder("demo", "demo", no_llm_sensor=True, demo=True)
    l2 = holder.get_layer2()
    assert l2.scorer is None
    res = l2.solve_argument(
        "PoCを実施すべき",
        [{"id": "d0", "text": "現行業務で月120時間の手作業負荷が発生", "evidence_type": "quantitative"}],
    )
    assert res["models"]["llm_sensor"] == "disabled (--no-llm-sensor)"
    assert any(h["code"] == "LIGHTWEIGHT_MODE_ROLE_HINT" for h in res["audit_hints"])


def test_layer2_dfquad_math_invariants_and_full_selftest():
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    srv.run_self_test(holder)


def test_layer2_epistemic_ceiling_blocks_hypothesis_stacking():
    holder = srv.DualLazyEngineHolder("demo", "demo", no_llm_sensor=True, demo=True)
    l2 = holder.get_layer2()
    hyp_items = [
        {"id": "h0", "text": "課題があるはずだ", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "problem_urgency"},
        {"id": "h1", "text": "効果が出る見込みだ", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "h2", "text": "回収できると考えられる", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "feasibility_cost"},
        {"id": "h3", "text": "定着も問題ないはずだ", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "h4", "text": "現場も歓迎する見込み", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "problem_urgency"},
    ]
    res = l2.solve_argument("全社展開すべき", hyp_items)
    assert res["sigma_claim"] <= 0.6501
    assert res["verdict"] == "FAIL"
    assert any(d["type"] == "WEAK_EVIDENCE" and d["severity"] == "critical" for d in res["deficiencies"])
