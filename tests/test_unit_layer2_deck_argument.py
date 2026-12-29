"""Unit tests for Layer 2 multi-slide QBAF DAG solver (`solve_deck_argument`)."""

from __future__ import annotations

from slide_logic.layer1_geometry import DemoEmbedder, SlideLogicEngine
from slide_logic.layer2_deck_argument import (
    audit_deck_edges_semantic,
    run_deck_dfquad,
    solve_deck_argument,
)


def test_valid_multihop_deck_passes():
    slides = [
        {
            "id": "S1",
            "claim": "紙運用が遅延の主因である",
            "items": [
                {"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.9},
                {"id": "e2", "evidence_type": "quantitative", "role": "support", "weight": 0.85},
            ],
        },
        {
            "id": "S2",
            "claim": "自動連携により処理時間を短縮できる",
            "items": [
                {"id": "e3", "evidence_type": "quantitative", "role": "support", "weight": 0.9},
                {"id": "a1", "evidence_type": "qualitative", "role": "attack", "weight": 0.7},
                {"id": "r1", "evidence_type": "quantitative", "role": "rebuttal", "weight": 0.9, "rebuts": "a1"},
            ],
        },
        {"id": "S3", "claim": "全社展開すべきである", "items": []},
    ]
    edges = [
        {"src": "S1", "dst": "S3", "kind": "support", "weight": 0.9},
        {"src": "S2", "dst": "S3", "kind": "support", "weight": 0.9},
    ]
    res = solve_deck_argument(slides, edges, "S3")
    assert res["verdict"] == "PASS"
    assert res["sigma_target"] >= 0.70
    assert res["paradoxes"] == []
    assert res["propagation_mode"] == "bipolar_transitive"
    assert res["edge_semantics"]["enabled"] is False


def test_epistemic_laundering_blocked_across_hops():
    slides = [
        {
            "id": "S1",
            "claim": "仮説1",
            "items": [
                {"id": "h1", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                {"id": "h2", "evidence_type": "hypothesis", "role": "support", "weight": 0.9},
                {"id": "h3", "evidence_type": "hypothesis", "role": "support", "weight": 0.85},
            ],
        },
        {
            "id": "S2",
            "claim": "仮説2",
            "items": [
                {"id": "h4", "evidence_type": "hypothesis", "role": "support", "weight": 0.85},
                {"id": "h5", "evidence_type": "hypothesis", "role": "support", "weight": 0.85},
            ],
        },
        {"id": "S3", "claim": "中間主張", "items": []},
        {"id": "S4", "claim": "最終結論", "items": []},
    ]
    edges = [
        {"src": "S1", "dst": "S3", "kind": "support", "weight": 0.9},
        {"src": "S2", "dst": "S3", "kind": "support", "weight": 0.9},
        {"src": "S3", "dst": "S4", "kind": "support", "weight": 0.9},
        {"src": "S1", "dst": "S4", "kind": "support", "weight": 0.85},
    ]
    res = solve_deck_argument(slides, edges, "S4")
    assert res["verdict"] == "FAIL"
    assert res["raw_sigma_target"] >= 0.70
    assert res["sigma_target"] <= 0.6501
    assert res["target_ground"] <= 0.3001
    assert res["laundering_detected"] is True
    assert any(p["code"] == "EPISTEMIC_LAUNDERING" for p in res["paradoxes"])
    assert any(b["type"] == "WEAK_EVIDENCE" for b in res["bottlenecks"]["ranked"])


def test_refuted_premise_no_zombie_boost_and_empty_slide_neutral():
    # Empty slide at prior 0.50 adds zero support to target
    empty_res = run_deck_dfquad(
        slides=[
            {"id": "E1", "claim": "空", "items": []},
            {"id": "T", "claim": "結論", "items": []},
        ],
        edges=[{"src": "E1", "dst": "T", "kind": "support", "weight": 1.0}],
        target_slide_id="T",
    )
    assert abs(empty_res["sigma_target"] - 0.50) < 1e-6

    # Refuted support premise undermines downstream slide rather than boosting it
    refuted_res = solve_deck_argument(
        slides=[
            {
                "id": "S1",
                "claim": "技術的に安全",
                "items": [
                    {"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.7},
                    {"id": "a1", "evidence_type": "quantitative", "role": "attack", "weight": 0.9},
                ],
            },
            {"id": "S2", "claim": "展開可能", "items": []},
            {
                "id": "S3",
                "claim": "コスト削減余地",
                "items": [{"id": "e3", "evidence_type": "quantitative", "role": "support", "weight": 0.7}],
            },
            {"id": "S4", "claim": "全面切替すべき", "items": []},
        ],
        edges=[
            {"src": "S1", "dst": "S2", "kind": "support", "weight": 0.95},
            {"src": "S2", "dst": "S4", "kind": "support", "weight": 0.95},
            {"src": "S3", "dst": "S4", "kind": "support", "weight": 0.5},
        ],
        target_slide_id="S4",
    )
    assert refuted_res["verdict"] == "FAIL"
    assert refuted_res["slide_sigmas"]["S1"] < 0.50
    assert refuted_res["slide_sigmas"]["S2"] < 0.50
    assert refuted_res["bottlenecks"]["top_bottleneck_slide"] == "S1"

    # Refuted attack slide exerts zero attack on target
    atk_res = run_deck_dfquad(
        slides=[
            {
                "id": "A1",
                "claim": "反対理由",
                "items": [
                    {"id": "a_bad", "evidence_type": "quantitative", "role": "attack", "weight": 0.9},
                ],
            },
            {"id": "T", "claim": "結論", "items": []},
        ],
        edges=[{"src": "A1", "dst": "T", "kind": "attack", "weight": 1.0}],
        target_slide_id="T",
    )
    assert abs(atk_res["sigma_target"] - 0.50) < 1e-6


def test_global_bottleneck_beats_local_only():
    slides = [
        {
            "id": "S1",
            "claim": "中核施策",
            "items": [
                {"id": "s1_e", "evidence_type": "quantitative", "role": "support", "weight": 0.8},
                {"id": "s1_a", "evidence_type": "qualitative", "role": "attack", "weight": 0.7},
            ],
        },
        {
            "id": "S2",
            "claim": "補助施策",
            "items": [
                {"id": "s2_e", "evidence_type": "quantitative", "role": "support", "weight": 0.7},
                {"id": "s2_a", "evidence_type": "quantitative", "role": "attack", "weight": 0.95},
            ],
        },
        {
            "id": "S3",
            "claim": "制約要因",
            "items": [{"id": "s3_e", "evidence_type": "quantitative", "role": "support", "weight": 0.8}],
        },
        {"id": "S4", "claim": "最終結論", "items": []},
    ]
    edges = [
        {"src": "S1", "dst": "S4", "kind": "support", "weight": 0.95},
        {"src": "S2", "dst": "S4", "kind": "support", "weight": 0.15},
        {"src": "S3", "dst": "S4", "kind": "attack", "weight": 0.45},
    ]
    res = solve_deck_argument(slides, edges, "S4")
    ranked = res["bottlenecks"]["ranked"]
    assert res["bottlenecks"]["top_bottleneck_slide"] == "S1"
    s1_item = next(r for r in ranked if r["slide_id"] == "S1")
    s2_item = next(r for r in ranked if r["slide_id"] == "S2")
    assert s2_item["local_delta_sigma"] > s1_item["local_delta_sigma"]
    assert s1_item["global_delta_sigma"] > s2_item["global_delta_sigma"]


def test_structural_paradoxes_cycle_orphan_and_sign_conflict():
    # Cycle
    cyc = solve_deck_argument(
        slides=[
            {"id": "S1", "claim": "A"},
            {"id": "S2", "claim": "B"},
            {"id": "S3", "claim": "C"},
        ],
        edges=[
            {"src": "S1", "dst": "S2", "kind": "support", "weight": 0.8},
            {"src": "S2", "dst": "S1", "kind": "support", "weight": 0.8},
            {"src": "S2", "dst": "S3", "kind": "support", "weight": 0.8},
        ],
        target_slide_id="S3",
    )
    assert cyc["verdict"] == "FAIL"
    assert any(p["code"] == "CIRCULAR_ARGUMENT" for p in cyc["paradoxes"])
    assert cyc["bottlenecks"]["top_bottleneck_slide"] is None

    # Orphan + Sign Conflict
    par = solve_deck_argument(
        slides=[
            {"id": "S1", "claim": "A", "items": [{"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.9}]},
            {"id": "S2", "claim": "B", "items": [{"id": "e2", "evidence_type": "quantitative", "role": "support", "weight": 0.9}]},
            {"id": "S3", "claim": "孤立", "items": [{"id": "e3", "evidence_type": "qualitative", "role": "noise"}]},
            {"id": "S4", "claim": "結論"},
        ],
        edges=[
            {"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9},
            {"src": "S2", "dst": "S4", "kind": "support", "weight": 0.9},
            {"src": "S1", "dst": "S4", "kind": "attack", "weight": 0.6},
        ],
        target_slide_id="S4",
    )
    codes = {p["code"] for p in par["paradoxes"]}
    assert par["verdict"] == "FAIL"
    assert {"DISCONNECTED_ARGUMENT", "SIGN_CONFLICT_PATH"} <= codes


def test_optional_edge_semantics_and_invalid_inputs():
    # Invalid / empty inputs
    assert solve_deck_argument([], [], "S1")["verdict"] == "FAIL"
    assert solve_deck_argument([{"id": "S1", "claim": "A"}], [], "MISSING")["verdict"] == "FAIL"

    l1 = SlideLogicEngine(DemoEmbedder())
    # Empty edges
    empty_sem = audit_deck_edges_semantic([{"id": "S1", "claim": "A"}], [], l1)
    assert empty_sem["enabled"] is True and empty_sem["edge_audits"] == []

    # Empty claims
    blank_sem = audit_deck_edges_semantic(
        [{"id": "S1", "claim": ""}, {"id": "S2", "claim": "B"}],
        [{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9}],
        l1,
    )
    assert blank_sem["edge_audits"] == []

    # Full semantic check + calibration cache reuse
    slides = [
        {"id": "S1", "claim": "現状の受付待ち時間が深刻である", "items": [{"id": "e1", "evidence_type": "quantitative", "role": "support", "weight": 0.9}]},
        {"id": "S2", "claim": "自動精算機で待ち時間を短縮する", "items": []},
    ]
    edges = [{"src": "S1", "dst": "S2", "kind": "support", "weight": 0.9}]
    res1 = solve_deck_argument(slides, edges, "S2", check_edge_semantics=True, layer1_engine=l1)
    assert res1["edge_semantics"]["enabled"] is True
    assert len(res1["edge_semantics"]["edge_audits"]) == 1
    assert res1["edge_semantics"]["edge_audits"][0]["severity"] in ("OK", "REVIEW", "WARN")
    cal_first = getattr(l1, "_deck_edge_cal")
    res2 = solve_deck_argument(slides, edges, "S2", check_edge_semantics=True, layer1_engine=l1)
    assert getattr(l1, "_deck_edge_cal") == cal_first
    assert res2["edge_semantics"]["edge_audits"] == res1["edge_semantics"]["edge_audits"]


def test_exact_boundary_neutrality_and_dangling_edges():
    from slide_logic.layer2_deck_argument import _dfquad_raw, run_deck_dfquad

    # Exact s == a preserves tau exactly
    assert _dfquad_raw(0.30, 0.50, 0.50) == 0.30
    assert _dfquad_raw(0.70, 0.25, 0.25) == 0.70

    # Neutral attacking slide (sigma == 0.50 -> delta == 0.0) contributes zero attack
    res_neutral = run_deck_dfquad(
        slides=[
            {"id": "ATK", "claim": "中立", "tau": 0.50, "items": []},
            {"id": "TGT", "claim": "結論", "tau": 0.50, "items": [{"id": "s1", "evidence_type": "quantitative", "role": "support", "weight": 0.8}]},
        ],
        edges=[
            {"src": "ATK", "dst": "TGT", "kind": "attack", "weight": 0.99},
            {"src": "GHOST", "dst": "TGT", "kind": "support", "weight": 0.99},
            {"src": "TGT", "dst": "GHOST", "kind": "support", "weight": 0.99},
        ],
        target_slide_id="TGT",
    )
    no_atk = run_deck_dfquad(
        slides=[{"id": "TGT", "claim": "結論", "tau": 0.50, "items": [{"id": "s1", "evidence_type": "quantitative", "role": "support", "weight": 0.8}]}],
        edges=[],
        target_slide_id="TGT",
    )
    assert res_neutral["sigma_target"] == no_atk["sigma_target"]

    # Exact laundering boundary: raw_t >= pass_threshold and sigma_t == pass_threshold is NOT laundering
    exact_pass = run_deck_dfquad(
        slides=[{"id": "T", "claim": "c", "tau": 0.50, "items": [{"id": "s1", "evidence_type": "quantitative", "role": "support", "weight": 0.8}]}],
        edges=[],
        target_slide_id="T",
        pass_threshold=no_atk["sigma_target"],
    )
    assert exact_pass["laundering_detected"] is False
