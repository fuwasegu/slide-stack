"""Unit tests for Layer 3 exact 2D 0-1 knapsack budget allocator (`allocate_deck_budget`)."""

from __future__ import annotations

import itertools

from slide_logic.layer3_deck_budget import (
    allocate_deck_budget,
    largest_remainder_allocate,
    mandatory_closure,
)


def _brute_force_value(slides: list[dict], time_cap: int, slide_cap: int) -> float:
    req = set(mandatory_closure(slides))
    mand = [s for s in slides if s["id"] in req]
    opt = [s for s in slides if s["id"] not in req]
    mt = sum(s["est_sec"] for s in mand)
    mv = sum(s["value"] for s in mand)
    best = mv
    for r in range(len(opt) + 1):
        if len(mand) + r > slide_cap:
            break
        for comb in itertools.combinations(opt, r):
            if mt + sum(s["est_sec"] for s in comb) <= time_cap:
                best = max(best, mv + sum(s["value"] for s in comb))
    return best


def test_generous_budget_keeps_all_and_conserves_exact_sum():
    slides = [
        {"id": "S1", "title": "背景", "est_sec": 60, "value": 10.0},
        {"id": "S2", "title": "課題", "est_sec": 60, "value": 20.0},
        {"id": "S3", "title": "提言", "est_sec": 60, "value": 30.0, "mandatory": True},
    ]
    res = allocate_deck_budget(slides, time_budget_sec=300)
    assert res["status"] == "OPTIMAL"
    assert res["selected_ids"] == ["S1", "S2", "S3"]
    assert res["appendix_ids"] == []
    assert res["total_allocated_sec"] == 300
    assert sum(s["allocated_sec"] for s in res["main_deck"]) == 300
    assert all(s["allocated_sec"] >= s["est_sec"] for s in res["main_deck"])


def test_knapsack_trap_beats_greedy_and_matches_oracle():
    slides = [
        {"id": "S1", "title": "結論", "est_sec": 20, "value": 40.0, "mandatory": True},
        {"id": "S2", "title": "豆知識", "est_sec": 20, "value": 30.0},
        {"id": "S3", "title": "試算A", "est_sec": 50, "value": 56.0},
        {"id": "S4", "title": "試算B", "est_sec": 50, "value": 56.0},
        {"id": "S5", "title": "補足", "est_sec": 30, "value": 24.0},
    ]
    oracle_v = _brute_force_value(slides, time_cap=120, slide_cap=5)
    res = allocate_deck_budget(slides, time_budget_sec=120, max_slides=5)
    assert res["status"] == "OPTIMAL"
    assert res["selected_ids"] == ["S1", "S3", "S4"]
    assert res["total_value"] == oracle_v == 152.0
    assert res["total_allocated_sec"] == 120
    assert res["appendix_ids"] == ["S2", "S5"]


def test_tight_slide_cap_and_dag_mandatory_closure():
    slides = [
        {"id": "S1", "title": "前提", "est_sec": 50, "value": 30.0},
        {"id": "S2", "title": "試算", "est_sec": 60, "value": 35.0, "requires_ids": ["S1"]},
        {"id": "S3", "title": "結論", "est_sec": 30, "value": 50.0, "mandatory": True, "requires_ids": ["S2"]},
        {"id": "S4", "title": "余談", "est_sec": 20, "value": 28.0},
        {"id": "S5", "title": "効果", "est_sec": 50, "value": 48.0},
        {"id": "S6", "title": "移行", "est_sec": 50, "value": 48.0},
    ]
    oracle_v = _brute_force_value(slides, time_cap=240, slide_cap=5)
    res = allocate_deck_budget(slides, time_budget_sec=240, max_slides=5)
    assert res["status"] == "OPTIMAL"
    assert set(res["mandatory_ids"]) == {"S1", "S2", "S3"}
    assert {"S1", "S2", "S3"} <= set(res["selected_ids"])
    assert res["total_value"] == oracle_v
    assert res["total_allocated_sec"] == 240


def test_infeasible_and_edge_cases():
    mand = [
        {"id": "S1", "est_sec": 60, "value": 10.0, "mandatory": True},
        {"id": "S2", "est_sec": 60, "value": 10.0, "mandatory": True},
        {"id": "S3", "est_sec": 60, "value": 10.0, "mandatory": True},
    ]
    assert allocate_deck_budget(mand, time_budget_sec=100)["status"] == "INFEASIBLE"
    assert allocate_deck_budget(mand, time_budget_sec=300, max_slides=2)["status"] == "INFEASIBLE"
    assert allocate_deck_budget([], time_budget_sec=100)["status"] == "INFEASIBLE"
    assert allocate_deck_budget(mand, time_budget_sec=0)["status"] == "INFEASIBLE"
    assert allocate_deck_budget(mand, time_budget_sec=100, max_slides=0)["status"] == "INFEASIBLE"

    # largest_remainder_allocate edge cases
    assert largest_remainder_allocate([], 100) == {}
    scaled = largest_remainder_allocate([{"id": "A", "est_sec": 70}, {"id": "B", "est_sec": 50}], 100)
    assert sum(scaled.values()) == 100


def test_budget_exact_boundaries_and_zero_est():
    # Exact equality mand_time == time_cap and mand_count == slide_cap MUST be OPTIMAL
    exact = allocate_deck_budget(
        [
            {"id": "M1", "est_sec": 60, "value": 10.0, "mandatory": True},
            {"id": "M2", "est_sec": 40, "value": 15.0, "mandatory": True},
        ],
        time_budget_sec=100,
        max_slides=2,
    )
    assert exact["status"] == "OPTIMAL"
    assert exact["total_est_sec"] == 100
    assert exact["total_allocated_sec"] == 100
    assert exact["total_value"] == 25.0

    # Zero-second slide + slack distribution + negative budget guard
    assert largest_remainder_allocate([{"id": "Z", "est_sec": 0, "value": 5.0}], -10) == {"Z": 0}
    infeas = allocate_deck_budget([{"id": "M1", "est_sec": 120, "value": 10.0, "mandatory": True}], time_budget_sec=60)
    assert infeas["total_est_sec"] == 0 and infeas["total_value"] == 0.0 and infeas["total_allocated_sec"] == 0
    neg_cap = allocate_deck_budget([{"id": "S1", "est_sec": 10, "value": 5.0}], time_budget_sec=-1)
    assert neg_cap["status"] == "INFEASIBLE"
    zero_cap = allocate_deck_budget([{"id": "S1", "est_sec": 0, "value": 5.0}], time_budget_sec=0)
    assert zero_cap["status"] == "INFEASIBLE"
