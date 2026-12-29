"""Fine-grained unit tests for Layer 3 schema, priors, linter, solver, SVG/PPTX rendering (all overlays & primitives)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from slide_logic.layer3_linter import lint_semantic_visual
from slide_logic.layer3_priors import suggest_slide_topology
from slide_logic.layer3_render_pptx import audit_pptx, compile_slides
from slide_logic.layer3_schema import (
    CANVAS_H,
    CANVAS_W,
    circled_num,
    clamp_body_font_px,
    clamp_rect,
    emphasis_style,
    parse_aspect_ratio,
    resolve_theme,
    wrap_text_lines,
)
from slide_logic.layer3_solver import SpatialBudgetSolver, lint_and_solve_slide


def test_schema_helpers():
    assert clamp_body_font_px(2.0) == 8.8
    assert clamp_body_font_px(10.5) == 10.5
    assert clamp_body_font_px(40.0) == 12.0

    r = clamp_rect({"x": -50, "y": 900, "w": 5000, "h": 5000})
    assert 0.0 <= r["x"] and r["x"] + r["w"] <= CANVAS_W
    assert 0.0 <= r["y"] and r["y"] + r["h"] <= CANVAS_H

    th = resolve_theme(theme={"primary": "#112233"})
    assert th["primary"] == "#112233"

    for role in ("recommendation", "primary", "scope", "risk", "warn", "dim", "none"):
        st = emphasis_style(role, th)
        assert st["fill"].startswith("#") and st["stroke"].startswith("#")

    assert parse_aspect_ratio(2.0) == 2.0
    assert abs(parse_aspect_ratio("4:3") - 4.0 / 3.0) < 1e-6
    assert abs(parse_aspect_ratio("invalid") - 16.0 / 9.0) < 1e-6

    assert circled_num(1) == "①"
    assert circled_num(25) == "25"

    # Empty / multi-paragraph / kinsoku wrapping
    assert wrap_text_lines("", 100, 10) == []
    lines = wrap_text_lines("あいうえお\n\nかきくけこ。）。", 42, 10)
    assert "" in lines and len(lines) >= 3


def test_priors_cover_all_logic_branches():
    cases = [
        ("schedule", None, "roadmap", "timeline_grid_roadmap"),
        ("hierarchy", None, "team", "tree_org_chart"),
        ("quantitative_share", None, "evidence", "chart_with_insight_card"),
        ("concretize", None, "example", "asset_slot_with_points"),
        ("response", None, "solution", "tile_matrix_table"),
        ("enumeration", None, "list", "parallel_dense_cards"),
        ("unknown_logic_xyz", None, None, "parallel_dense_cards"),
    ]
    for p, s, r, expected in cases:
        out = suggest_slide_topology(p, secondary_logic=s, page_role=r, top_k=3)
        assert out["candidates"][0]["name"] == expected

    # FAIL with empty deficiencies still injects honest [TBD]
    out_tbd = suggest_slide_topology("enumeration", l2_result={"verdict": "FAIL", "sigma_claim": 0.45})
    assert out_tbd["has_tbd_placeholders"] is True
    assert "[TBD:" in str(out_tbd["candidates"][0]["ast_skeleton"])


def test_linter_empty_slots_across_all_containers():
    empties = [
        {"id": "sp", "type": "Split", "children": []},
        {"id": "sq", "type": "Sequence", "slots": []},
        {"id": "sq2", "type": "Sequence", "slots": [{"id": "s0", "title": "A", "body": {}}]},
        {"id": "hi", "type": "Hierarchy", "levels": []},
        {"id": "hi2", "type": "Hierarchy", "levels": [{"id": "l0", "label": "A", "body": {}}]},
        {"id": "mt", "type": "Matrix", "cols": [], "rows": []},
        {"id": "mt2", "type": "Matrix", "cols": ["A"], "rows": [[{"body": {}}]]},
        {"id": "cy", "type": "Cycle", "nodes": []},
        {"id": "tl", "type": "TimelineGrid", "periods": [], "lanes": []},
        {"id": "tr", "type": "Tree", "root": None},
        {"id": "ch", "type": "Chart", "series": []},
    ]
    for body in empties:
        slide = {"id": "e", "title": "空", "lead_message": "テスト", "intent": {}, "body": body, "overlays": []}
        codes = {i["code"] for i in lint_semantic_visual(slide)}
        assert "L3_EMPTY_NESTED_SLOT" in codes, f"Missing L3_EMPTY_NESTED_SLOT for {body['type']}"


def test_allocate_1d_edge_cases():
    assert SpatialBudgetSolver.allocate_1d(100.0, [], []) == ([], False)
    alloc, under = SpatialBudgetSolver.allocate_1d(100.0, [60.0, 60.0], [1.0, 1.0])
    assert under is True and abs(sum(alloc) - 100.0) < 1e-6
    alloc2, under2 = SpatialBudgetSolver.allocate_1d(100.0, [60.0, 20.0], [1.0, 1.0], fixed_ratios=[0.5, 0.5])
    assert under2 is True and abs(alloc2[0] - 50.0) < 1e-6
    alloc3, under3 = SpatialBudgetSolver.allocate_1d(200.0, [30.0, 30.0], [1.0, 3.0])
    assert under3 is False and abs(sum(alloc3) - 200.0) < 1e-6


def test_render_all_remaining_primitives_and_overlays_to_svg_and_pptx(tmp_path: Path):
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (160, 90), (30, 58, 138)).save(img_path)

    slides = [
        {
            "id": "pyramid_waterline",
            "title": "氷山モデルと水面線・全種オーバーレイ描画検証",
            "lead_message": "pyramid/iceberg 台形・waterline・return_arrow・callout・focus_frame を同期描画する。",
            "intent": {"primary_logic": "layers", "page_role": "architecture"},
            "body": {
                "id": "sp_pw",
                "type": "Split",
                "direction": "horizontal",
                "ratios": [0.5, 0.5],
                "connector": "arrow",
                "children": [
                    {
                        "id": "ice01",
                        "type": "Hierarchy",
                        "variant": "iceberg",
                        "title": "課題の深層構造",
                        "waterline_after": 0,
                        "waterline_label": "可視 / 不可視の境界",
                        "levels": [
                            {"id": "l0", "label": "表層事象", "sublabel": "解約増加", "emphasis": "warn"},
                            {"id": "l1", "label": "運用構造", "sublabel": "属人化", "emphasis": "primary"},
                            {"id": "l2", "label": "根本原因", "sublabel": "データ分断", "emphasis": "risk"},
                        ],
                    },
                    {
                        "id": "tree_lr",
                        "type": "Tree",
                        "orientation": "left_right",
                        "title": "左→右ロジックツリー",
                        "root": {
                            "id": "lr_r",
                            "label": "利益最大化",
                            "emphasis": "primary",
                            "children": [
                                {"id": "lr_a", "label": "売上向上", "sublabel": "単価×件数"},
                                {"id": "lr_b", "label": "コスト削減", "sublabel": "工数圧縮", "emphasis": "recommendation"},
                            ],
                        },
                    },
                ],
            },
            "overlays": [
                {"id": "ov_f", "type": "focus_frame", "target_ids": ["lr_b"], "label": "注力領域", "semantic_role": "recommendation"},
                {"id": "ov_ret", "type": "return_arrow", "from": "tree_lr", "to": "ice01", "label": "構造改善フィードバック", "semantic_role": "primary"},
                {"id": "ov_co", "type": "callout", "text": "ここが重要", "box": {"x": 1030, "y": 116, "w": 180, "h": 34}, "semantic_role": "risk"},
                {"id": "ov_idx", "type": "index_badge", "target_id": "l2", "index": 1, "semantic_role": "risk"},
            ],
        },
        {
            "id": "step_flow_and_real_image",
            "title": "step_flow 工程と実画像 AssetSlot の描画検証",
            "lead_message": "実画像付き AssetSlot と Cycle 強調・side_arrow の同期描画を検証する。",
            "intent": {"primary_logic": "sequence", "page_role": "process"},
            "body": {
                "id": "sf01",
                "type": "Sequence",
                "variant": "step_flow",
                "slots": [
                    {
                        "id": "sf_s0",
                        "title": "1. 画像確認",
                        "emphasis": "dim",
                        "body": {
                            "id": "as_real",
                            "type": "AssetSlot",
                            "asset_kind": "photo",
                            "aspect_ratio": "16:9",
                            "image_path": str(img_path),
                            "title": "添付イメージ",
                            "caption": "実ファイルPNGを配置",
                        },
                    },
                    {
                        "id": "sf_s1",
                        "title": "2. 循環改善",
                        "emphasis": "recommendation",
                        "body": {
                            "id": "cy_full",
                            "type": "Cycle",
                            "directed": True,
                            "center_label": "PDCA",
                            "nodes": [
                                {"id": "p", "label": "計画", "emphasis": "primary"},
                                {"id": "d", "label": "実行"},
                                {"id": "c", "label": "検証"},
                                {"id": "a", "label": "改善", "emphasis": "recommendation"},
                            ],
                        },
                    },
                ],
            },
            "overlays": [
                {"id": "ov_sa", "type": "side_arrow", "side": "right", "direction": "down", "target_id": "sf01", "label": "進行", "semantic_role": "primary"},
            ],
        },
    ]

    out = compile_slides(slides, output_dir=str(tmp_path / "full_out"), formats=["svg", "html", "pptx"], deck_name="unit_full", allow_fail=True)
    assert out["slide_count"] == 2
    assert out["pptx_audit"]["table_count"] == 0
    assert out["pptx_audit"]["out_of_bounds_count"] == 0
    assert 6.59 <= out["pptx_audit"]["min_body_pt"] <= out["pptx_audit"]["max_body_pt"] <= 9.01
    audit = audit_pptx(out["pptx_path"])
    assert audit["passed"] is True

    # Also verify non-ASCII / vertical Split arrow connector in solver
    v_arrow = {
        "id": "v_arr",
        "title": "縦矢印Splitテスト",
        "lead_message": "垂直SplitのコネクタとCardのnote/badgeを検証する。",
        "intent": {"primary_logic": "sequence", "page_role": "process"},
        "body": {
            "id": "v_sp",
            "type": "Split",
            "direction": "vertical",
            "connector": "arrow",
            "children": [
                {"id": "vc1", "type": "Card", "title": "Step 1", "badge": "完了", "lead": "要件確定", "note": "※注記テキスト"},
                {"id": "vc2", "type": "Card", "title": "Step 2", "badge": "進行", "bullets": ["設計", "実装"], "emphasis": "primary"},
            ],
        },
        "overlays": [],
    }
    res_v = lint_and_solve_slide(v_arrow)
    assert len(res_v["layout_ir"]["root"]["connectors"]) == 1
    out_v = compile_slides([v_arrow], output_dir=str(tmp_path / "v_out"), formats=["svg", "pptx"], allow_fail=True)
    assert out_v["pptx_audit"]["table_count"] == 0
