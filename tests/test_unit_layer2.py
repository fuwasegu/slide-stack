"""Fine-grained unit tests for Layer 2 DF-QuAD semantics, deficiency backtracking, and MCP tools."""

from __future__ import annotations

import asyncio
import json
import math
from pathlib import Path

import slide_logic_mcp as srv
from slide_logic.layer1_geometry import DemoEmbedder, SlideLogicEngine
from slide_logic.layer2_argument import ArgumentSolverEngine, DemoLLMScorer, run_dfquad


def _call_tool(mcp, name: str, args: dict):
    res = asyncio.run(mcp.call_tool(name, args))
    if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], dict):
        return res[1]
    if isinstance(res, list) and res:
        txt = getattr(res[0], "text", "")
        return json.loads(txt) if txt else {}
    return res


def test_dfquad_branches_and_continuity():
    # S == A == 0 -> stays at claim_tau
    r0 = run_dfquad(0.5, {}, [], [])
    assert r0["sigma_claim"] == 0.5

    # S == A > 0 -> exact continuity at τ
    r_bal = run_dfquad(0.5, {"s": 0.8, "a": 0.8}, [("s", "CLAIM", 0.7)], [("a", "CLAIM", 0.7)])
    assert r_bal["sigma_claim"] == 0.5

    # S < A -> pulls below τ
    r_att = run_dfquad(0.5, {"a": 0.85}, [], [("a", "CLAIM", 0.8)])
    assert r_att["sigma_claim"] < 0.5

    # 2-hop rebuttal lowers attack strength and recovers claim strength
    r_reb = run_dfquad(0.5, {"a": 0.85, "r": 0.85}, [], [("a", "CLAIM", 0.8), ("r", "a", 0.85)])
    assert r_reb["node_sigmas"]["a"] < 0.85
    assert r_reb["sigma_claim"] > r_att["sigma_claim"]

    # Epistemic ceiling caps hypothesis stacking (τ=0.30 -> ceiling=0.65)
    hyp = {f"h{i}": 0.30 for i in range(6)}
    sup_e = [(f"h{i}", "CLAIM", 0.9) for i in range(6)]
    r_ceil = run_dfquad(0.5, hyp, sup_e, [], epistemic_ceiling=True)
    r_no_ceil = run_dfquad(0.5, hyp, sup_e, [], epistemic_ceiling=False)
    assert r_ceil["ceiling_applied"] is True
    assert math.isclose(r_ceil["sigma_claim"], 0.65, abs_tol=1e-4)
    assert r_no_ceil["sigma_claim"] > 0.75

    # Ghost nodes excluded from epistemic ceiling max_tau
    r_ghost = run_dfquad(0.5, {"h0": 0.30, "GHOST_x": 0.70}, [("h0", "CLAIM", 0.9)], [("GHOST_x", "CLAIM", 0.35)], epistemic_ceiling=True)
    assert r_ghost["ceiling_val"] == 0.65


def test_normalize_items_and_empty_claim():
    l2 = ArgumentSolverEngine(SlideLogicEngine(DemoEmbedder()), None)
    norm = l2._normalize_items([
        "文字列項目",
        "   ",
        {"text": "不正種別", "evidence_type": "unknown", "role_override": "support", "weight_override": 0.9},
        {"text": ""},
    ])
    assert len(norm) == 2
    assert norm[0]["evidence_type"] == "qualitative"
    assert norm[1]["evidence_type"] == "qualitative"
    assert norm[1]["weight_override"] == 0.9

    empty = l2.solve_argument("主張", [])
    assert empty["verdict"] == "FAIL" and empty["sigma_claim"] == 0.5


def test_partially_mitigated_attack_and_missing_pillar_and_scheme_none():
    l2 = ArgumentSolverEngine(SlideLogicEngine(DemoEmbedder()), None)
    # Partially mitigated attack with low remaining claim strength (< pass_threshold)
    items = [
        {"id": "d0", "text": "高コスト", "evidence_type": "quantitative", "role_override": "attack", "pillar_override": "feasibility_cost"},
        {"id": "d1", "text": "わずかな緩和策", "evidence_type": "hypothesis", "role_override": "rebuttal", "rebuts_override": "d0", "weight_override": 0.3, "pillar_override": "feasibility_cost"},
    ]
    res = l2.solve_argument("導入すべき", items, scheme="decision_proposal")
    assert res["verdict"] == "FAIL"
    types = {d["type"] for d in res["deficiencies"]}
    assert "MISSING_PILLAR" in types
    assert "PARTIALLY_MITIGATED_ATTACK" in types

    # scheme="none" has zero required pillars (no Ghost Attack)
    res_none = l2.solve_argument(
        "現状分析",
        [{"id": "d0", "text": "待ち時間35分", "evidence_type": "quantitative", "role_override": "support"}],
        scheme="none",
    )
    assert res_none["missing_pillars"] == []


def test_llm_demo_scorer_and_audit_hints():
    l2 = ArgumentSolverEngine(SlideLogicEngine(DemoEmbedder()), DemoLLMScorer())
    res = l2.solve_argument(
        "まず小規模PoCを実施すべき",
        [
            {"id": "d0", "text": "一般調査で効果があるとされる", "evidence_type": "quantitative"},
            {"id": "d1", "text": "個人情報審査が未完了", "evidence_type": "qualitative"},
            {"id": "d2", "text": "ダミーデータで先行検証可能", "evidence_type": "qualitative"},
            {"id": "d3", "text": "年末の親睦会連絡", "evidence_type": "qualitative"},
        ],
    )
    assert "audit_hints" in res
    assert len(res["items"]) == 4


def test_evaluate_argument_edits_remove_update_add_str_and_dict():
    l2 = ArgumentSolverEngine(SlideLogicEngine(DemoEmbedder()), None)
    base = [
        {"id": "d0", "text": "課題あり", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "problem_urgency"},
        {"id": "d1", "text": "効果あり", "evidence_type": "hypothesis", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "d2", "text": "ノイズ", "evidence_type": "qualitative", "role_override": "noise"},
    ]
    ed = l2.evaluate_argument_edits(
        claim="導入すべき",
        items=base,
        scenarios=[
            {
                "name": "全改善",
                "remove_ids": ["d2"],
                "update_items": [
                    {"id": "d0", "evidence_type": "quantitative"},
                    {"id": "d1", "evidence_type": "quantitative"},
                ],
                "add_items": [
                    {"id": "d3", "text": "14ヶ月回収", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "feasibility_cost"},
                    "補足情報",
                ],
            }
        ],
    )
    assert ed["best_scenario"] == "全改善"
    assert ed["ranked_scenarios"][0]["verdict"] == "PASS"


def test_all_3_layer2_mcp_tools(tmp_path: Path):
    holder = srv.DualLazyEngineHolder("demo", "demo", no_llm_sensor=True, demo=True)
    mcp = srv.build_mcp_server(holder)
    items = [
        {"id": "d0", "text": "失注3,000万円", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
        {"id": "d1", "text": "受注率+12%", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "d2", "text": "回収14ヶ月", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "feasibility_cost"},
    ]
    s = _call_tool(mcp, "solve_argument", {"claim": "導入すべき", "items": items})
    assert s["verdict"] == "PASS"
    e = _call_tool(mcp, "evaluate_argument_edits", {"claim": "導入すべき", "items": items, "scenarios": [{"name": "維持"}]})
    assert e["best_scenario"] == "維持"
    out_html = str(tmp_path / "l2.html")
    ex = _call_tool(mcp, "export_argument_map", {"claim": "導入すべき", "items": items, "output_path": out_html})
    assert Path(ex["output_path"]).exists()


def test_dfquad_intermediate_support_and_bias_calibration():
    from slide_logic.layer2_argument import run_dfquad

    # Intermediate node receives support AND attack -> verify exact DF-QuAD formula
    res = run_dfquad(
        claim_tau=0.50,
        nodes_tau={"mid": 0.40, "sup": 0.80, "att": 0.20},
        sup_edges=[("sup", "mid", 0.50), ("mid", "CLAIM", 0.80)],
        att_edges=[("att", "mid", 0.50)],
        epistemic_ceiling=False,
    )
    s_mid = 0.50 * 0.80
    a_mid = 0.50 * 0.20
    expected_mid = 0.40 + (1.0 - 0.40) * (s_mid - a_mid)
    assert abs(res["node_sigmas"]["mid"] - expected_mid) < 1e-3

    # Verify demo LLM calibration centers prior bias around zero mean
    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    l2 = holder.get_layer2()
    pb = l2.cal["prior_bias"]
    assert len(pb) == 4
    assert abs(sum(pb)) < 0.01
    assert l2.cal["reb_span"] >= 0.25
