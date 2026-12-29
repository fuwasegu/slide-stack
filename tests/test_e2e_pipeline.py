"""End-to-end pipeline test: Layer 2 -> Layer 3 topology -> Lint -> Auto-repair -> SVG/HTML/PPTX compile & audit."""

from __future__ import annotations

from pathlib import Path

import slide_logic_mcp as srv
from slide_logic.layer3_priors import suggest_slide_topology
from slide_logic.layer3_render_pptx import compile_slides
from slide_logic.layer3_solver import evaluate_layout_edits, lint_and_solve_slide


def test_e2e_l2_fail_tbd_and_mitigated_pass_to_pptx(tmp_path: Path):
    holder = srv.DualLazyEngineHolder("demo", "demo", no_llm_sensor=True, demo=True)
    l2 = holder.get_layer2()

    # 1. Undefeated attack -> L2 FAIL
    items_raw = [
        {"id": "d0", "text": "引き継ぎ漏れで失注が年3,000万円発生", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "problem_urgency"},
        {"id": "d1", "text": "受注率12%向上が見込める試算", "evidence_type": "quantitative", "role_override": "support", "pillar_override": "solution_efficacy"},
        {"id": "d2", "text": "初期費用4,500万円で今期予算を超過", "evidence_type": "quantitative", "role_override": "attack", "pillar_override": "feasibility_cost"},
    ]
    l2_fail = l2.solve_argument("B社CRMを来月全社一斉導入すべき", items_raw)
    assert l2_fail["verdict"] == "FAIL"

    # L2 FAIL -> suggest_slide_topology MUST inject honest [TBD: ...] placeholder
    topo_fail = suggest_slide_topology("contrast", page_role="decision", l2_result=l2_fail)
    assert topo_fail["has_tbd_placeholders"] is True
    assert "[TBD:" in str(topo_fail["candidates"][0]["ast_skeleton"])

    # 2. Add quantitative rebuttal -> L2 PASS with attack + rebuttal
    items_mit = list(items_raw) + [
        {"id": "d3", "text": "補助金と分割契約で初年度1,200万円へ圧縮", "evidence_type": "quantitative", "role_override": "rebuttal", "rebuts_override": "d2", "pillar_override": "feasibility_cost"},
    ]
    l2_pass = l2.solve_argument("B社CRMを段階導入すべき", items_mit)
    assert l2_pass["verdict"] == "PASS"

    # L2 PASS (attack+rebuttal) -> boost eval_matrix_with_recommendation with NO TBD
    topo_pass = suggest_slide_topology("contrast", page_role="decision", l2_result=l2_pass)
    assert topo_pass["candidates"][0]["name"] == "eval_matrix_with_recommendation"
    assert topo_pass["has_tbd_placeholders"] is False

    slide_1 = {
        "id": "e2e_s1",
        "title": "B社CRMは補助金活用の段階導入で投資対効果と予算制約を両立",
        "lead_message": "初期費用4,500万円の懸念を補助金で1,200万円へ圧縮し、年間3,000万円の失注防止効果を獲得する。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": topo_pass["candidates"][0]["ast_skeleton"],
        "overlays": topo_pass["candidates"][0].get("recommended_overlays", []),
    }
    res1 = lint_and_solve_slide(slide_1)
    assert res1["verdict"] == "PASS", f"E2E slide 1 failed: {res1['issues']}"

    # 3. Also test L1 3-tier AU ladder -> Hierarchy + nested Matrix -> compile deck
    l1_mock = {
        "spread_off_au": 0.68,
        "layers": [
            {"key": "abstract", "items": [{"text": "自社開発力の確立"}]},
            {"key": "middle", "items": [{"text": "開発基盤整備"}, {"text": "採用・育成強化"}]},
            {"key": "concrete", "items": [{"text": "AI駆動開発アセット導入"}, {"text": "Git実践ハンズオン"}, {"text": "技術面接刷新"}]},
        ],
    }
    topo_au = suggest_slide_topology("enumeration", l1_result=l1_mock)
    assert topo_au["candidates"][0]["name"] == "hierarchy_with_nested_matrix"
    slide_2 = {
        "id": "e2e_s2",
        "title": "内製化支援の施策を3層構造で整理し粒度を統一する",
        "lead_message": "戦略目的から仕組み設計・現場施策までを階層化し、各層の実行責務を明確にする。",
        "intent": {"primary_logic": "layers", "page_role": "architecture"},
        "body": topo_au["candidates"][0]["ast_skeleton"],
        "overlays": [],
    }
    # Ensure complex nested matrix passes (or run evaluate_layout_edits if needed)
    res2 = lint_and_solve_slide(slide_2)
    assert res2["verdict"] in ("PASS", "WARN")
    _ = evaluate_layout_edits(slide_2, include_auto_repairs=True)

    # 4. Compile full deck to SVG/HTML/PPTX with allow_fail=False and strict PPTX audit
    comp = compile_slides(
        [slide_1, slide_2],
        output_dir=str(tmp_path / "e2e_out"),
        formats=["svg", "html", "pptx"],
        deck_name="e2e_deck",
        allow_fail=False,
    )
    assert comp["slide_count"] == 2
    assert len(comp["svg_paths"]) == 2
    assert Path(comp["html_path"]).exists()
    assert Path(comp["pptx_path"]).exists()
    audit = comp["pptx_audit"]
    assert audit["table_count"] == 0
    assert audit["out_of_bounds_count"] == 0
    assert 6.59 <= audit["min_body_pt"] <= audit["max_body_pt"] <= 9.01
    assert audit["title_max_lines"] <= 1
    assert audit["lead_max_lines"] <= 2
    assert audit["passed"] is True
