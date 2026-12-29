"""Fine-grained unit tests for Layer 3 schema, priors, linter, and Layout IR solver (all overlays & primitives)."""

from __future__ import annotations

import base64
from pathlib import Path

from slide_logic.layer3_linter import lint_semantic_visual
from slide_logic.layer3_priors import suggest_slide_topology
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


def test_solve_all_remaining_primitives_and_overlays_to_layout_ir(tmp_path: Path):
    img_path = tmp_path / "sample.png"
    # Minimal valid 1x1 PNG (zero Pillow dependency)
    img_path.write_bytes(
        base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC")
    )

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

    for s in slides:
        solved = lint_and_solve_slide(s)
        ir = solved["layout_ir"]
        box = ir["root"]["box"]
        assert 0.0 <= box["x"] and box["x"] + box["w"] <= CANVAS_W + 0.5
        assert 0.0 <= box["y"] and box["y"] + box["h"] <= CANVAS_H + 0.5
        assert ir["metrics"]["min_body_font_px"] >= 8.79
        assert ir["metrics"]["max_body_font_px"] <= 12.01

    # Verify vertical Split arrow connector in Layout IR solver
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
    assert res_v["verdict"] in ("PASS", "WARN")


def test_layer3_schema_priors_and_layout_ir_invariants():
    from slide_logic import layer3_schema as sc
    from slide_logic.layer3_priors import _has_attack_and_rebuttal, _has_three_tier_au_ladder, suggest_slide_topology

    # Geometry constants & clamp_rect invariants
    assert sc.BODY_W == sc.CANVAS_W - 2.0 * sc.MARGIN_X
    assert sc.BODY_H == sc.CANVAS_H - sc.BODY_Y - 26.0
    cb = sc.clamp_rect({"x": -50, "y": -10, "w": 2000, "h": 900})
    assert cb["x"] == 0.0 and cb["y"] == 0.0 and cb["x"] + cb["w"] <= sc.CANVAS_W + 1e-6

    # Text width & emphasis styles
    assert sc.char_em_width(" ") < sc.char_em_width("W")
    assert sc.emphasis_style("scope", sc.DEFAULT_THEME)["stroke"] != sc.emphasis_style("dim", sc.DEFAULT_THEME)["stroke"]
    assert sc.emphasis_style("muted", sc.DEFAULT_THEME) == sc.emphasis_style("dim", sc.DEFAULT_THEME)

    # Prior helper boundaries
    assert _has_attack_and_rebuttal({"items": [{"role": "attack"}, {"role": "rebuttal"}]}) is True
    assert _has_attack_and_rebuttal({"items": [{"role": "attack"}]}) is False
    assert _has_three_tier_au_ladder({"spread_off_au": 0.45, "layers": [{}, {}, {}]}) is True
    assert _has_three_tier_au_ladder({"spread_off_au": 0.44, "layers": [{}, {}, {}]}) is False
    topo_tbd = suggest_slide_topology("contrast", l2_result={"verdict": "FAIL", "deficiencies": [{"type": "MISSING_PILLAR", "severity": "critical", "detail": "費用不足"}]})
    assert topo_tbd["has_tbd_placeholders"] is True

    # Sequence chevron Layout IR bounds & font invariants
    slide = {
        "id": "ir_chk",
        "title": 'A & B "Quote" Check',
        "lead_message": "Layout IRの座標・フォント境界を検証する。",
        "intent": {"primary_logic": "sequence", "page_role": "process"},
        "body": {
            "type": "Sequence",
            "variant": "chevron",
            "items": [
                {"label": "Step 1", "detail": "調査 & 整理", "emphasis": "recommendation"},
                {"label": "Step 2", "detail": "実装", "emphasis": "dim"},
            ],
        },
        "overlays": [],
    }
    solved = lint_and_solve_slide(slide)
    ir = solved["layout_ir"]
    assert 0.0 <= ir["root"]["box"]["x"] and ir["root"]["box"]["x"] + ir["root"]["box"]["w"] <= sc.CANVAS_W + 0.5
    assert 8.79 <= ir["metrics"]["min_body_font_px"] <= ir["metrics"]["max_body_font_px"] <= 12.01

    # Verify Split child boxes partition parent width without overlapping
    sp_slide = {
        "id": "sp_geom",
        "title": "分割ジオメトリ検証",
        "lead_message": "子要素ボックスの非重複と総幅整合性を検証する。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": {
            "type": "Split",
            "direction": "horizontal",
            "children": [
                {"type": "Card", "title": "左", "lead": "説明L"},
                {"type": "Card", "title": "右", "lead": "説明R"},
            ],
        },
        "overlays": [],
    }
    sp_ir = lint_and_solve_slide(sp_slide)["layout_ir"]["root"]
    c0, c1 = sp_ir["children"][0]["box"], sp_ir["children"][1]["box"]
    assert c0["x"] + c0["w"] <= c1["x"] + 0.5
    assert 0.0 <= c0["x"] and c1["x"] + c1["w"] <= sc.CANVAS_W + 0.5
