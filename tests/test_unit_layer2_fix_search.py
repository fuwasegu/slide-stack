"""Unit tests for Layer 2 exact minimal argument fix solver (`layer2_fix_search.py`)."""

from __future__ import annotations

import copy

from slide_logic.layer2_deck_argument import PASS_THRESHOLD, solve_deck_argument
from slide_logic.layer2_fix_search import (
    apply_fixes,
    compute_signed_reachability,
    find_minimal_argument_fix,
    generate_candidate_fixes,
)


def _it(iid: str, role: str, ev: str, w: float = 0.80, rebuts: str | None = None) -> dict:
    d = {"id": iid, "text": iid, "role": role, "evidence_type": ev, "weight": w}
    if rebuts:
        d["rebuts"] = rebuts
    return d


def _sl(sid: str, claim: str, items: list[dict], tau: float = 0.50) -> dict:
    return {"id": sid, "claim": claim, "tau": tau, "items": items}


def _oracle_min_cost(slides: list[dict], edges: list[dict], target_id: str, **kw) -> tuple[str, int | None, float]:
    base = solve_deck_argument(slides, edges, target_id, pass_threshold=kw.get("pass_threshold", PASS_THRESHOLD))
    if base["verdict"] == "PASS":
        return ("ALREADY_PASS", 0, float(base["sigma_target"]))
    cands = generate_candidate_fixes(
        slides,
        edges,
        target_id,
        base,
        fix_costs=kw.get("fix_costs"),
        cost_overrides=kw.get("cost_overrides"),
        rebuttal_weight=kw.get("rebuttal_weight", 0.80),
        support_weight=kw.get("support_weight", 0.80),
        allow_qualitative_upgrade=kw.get("allow_qualitative_upgrade", True),
        allow_empty_slide_grounding=kw.get("allow_empty_slide_grounding", True),
    )
    max_cost = kw.get("max_cost")
    max_fixes = kw.get("max_fixes")
    pass_th = kw.get("pass_threshold", PASS_THRESHOLD)
    n = len(cands)
    best_c = None
    best_s = -1.0
    for mask in range(1, 1 << n):
        sub = [cands[i] for i in range(n) if (mask >> i) & 1]
        if max_fixes is not None and len(sub) > max_fixes:
            continue
        cost = sum(f["cost"] for f in sub)
        if max_cost is not None and cost > max_cost:
            continue
        if best_c is not None and cost > best_c:
            continue
        ev = solve_deck_argument(apply_fixes(slides, sub), edges, target_id, pass_threshold=pass_th)
        if ev["verdict"] == "PASS":
            sig = float(ev["sigma_target"])
            if best_c is None or cost < best_c or (cost == best_c and sig > best_s + 1e-12):
                best_c, best_s = cost, sig
    if best_c is None:
        return ("UNFIXABLE", None, float(base["sigma_target"]))
    return ("OPTIMAL", best_c, best_s)


def test_invalid_inputs():
    assert find_minimal_argument_fix([], [], "T")["status"] == "INVALID_INPUT"
    r = find_minimal_argument_fix([_sl("A", "c", [])], [], "MISSING")
    assert r["status"] == "INVALID_INPUT" and r["verdict"] == "FAIL"


def test_structurally_blocked_cycle_and_sign_conflict():
    cyc = find_minimal_argument_fix(
        [_sl("A", "a", []), _sl("T", "t", [])],
        [{"src": "A", "dst": "T", "kind": "support", "weight": 0.9}, {"src": "T", "dst": "A", "kind": "support", "weight": 0.9}],
        "T",
    )
    assert cyc["status"] == "STRUCTURALLY_BLOCKED"
    assert "CIRCULAR_ARGUMENT" in cyc["blocking_paradoxes"]
    assert cyc["proven_optimal"] is True

    sc = find_minimal_argument_fix(
        [_sl("A", "a", [_it("a1", "support", "quantitative", 0.85)]), _sl("B", "b", []), _sl("T", "t", [])],
        [
            {"src": "A", "dst": "B", "kind": "support", "weight": 0.85},
            {"src": "B", "dst": "T", "kind": "support", "weight": 0.85},
            {"src": "A", "dst": "T", "kind": "attack", "weight": 0.85},
        ],
        "T",
    )
    assert sc["status"] == "STRUCTURALLY_BLOCKED"
    assert "SIGN_CONFLICT_PATH" in sc["blocking_paradoxes"]


def test_already_pass_and_non_mutation():
    slides = [
        _sl("A", "a", [_it("a1", "support", "quantitative", 0.90)]),
        _sl("T", "t", [_it("t1", "support", "quantitative", 0.85)]),
    ]
    edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.90}]
    snap = copy.deepcopy(slides)
    res = find_minimal_argument_fix(slides, edges, "T")
    assert res["status"] == "ALREADY_PASS" and res["total_cost"] == 0 and res["minimal_fixes"] == []
    assert slides == snap


def test_signed_reachability_and_candidate_generation_flags():
    slides = [
        _sl("LEAF_EMPTY", "le", []),
        _sl("SYNTH_EMPTY", "se", []),
        _sl("ORPHAN", "o", [_it("oh", "support", "hypothesis", 0.9)]),
        _sl("NEG_ACTIVE", "na", [_it("ns", "support", "quantitative", 0.9)]),
        _sl("NEG_QUIET", "nq", [_it("na1", "attack", "quantitative", 0.9)]),
        _sl("T", "t", [
            _it("tq", "support", "qualitative", 0.7),
            _it("ta", "attack", "quantitative", 0.7),
            _it("tb", "attack", "quantitative", 0.6),
            _it("tr", "rebuttal", "quantitative", 0.8, rebuts="tb"),
        ]),
    ]
    edges = [
        {"src": "LEAF_EMPTY", "dst": "SYNTH_EMPTY", "kind": "support", "weight": 0.8},
        {"src": "SYNTH_EMPTY", "dst": "T", "kind": "support", "weight": 0.8},
        {"src": "NEG_ACTIVE", "dst": "T", "kind": "attack", "weight": 0.8},
        {"src": "NEG_QUIET", "dst": "T", "kind": "attack", "weight": 0.8},
    ]
    base = solve_deck_argument(slides, edges, "T")
    signs = compute_signed_reachability(slides, edges, "T", base["topological_order"])
    assert signs["LEAF_EMPTY"] == {1}
    assert signs["SYNTH_EMPTY"] == {1}
    assert signs["NEG_ACTIVE"] == {-1}
    assert signs["NEG_QUIET"] == {-1}
    assert signs["ORPHAN"] == set()

    cands_all = generate_candidate_fixes(slides, edges, "T", base)
    ids = {c["fix_id"] for c in cands_all}
    assert "GROUND:LEAF_EMPTY" in ids
    assert "GROUND:SYNTH_EMPTY" not in ids  # Must NOT bypass upstream grounding!
    assert "REBUT:T:ta" in ids
    assert "REBUT:T:tb" not in ids  # Already rebutted
    assert "UP_QUAL:T:tq" in ids
    assert "MIT_ATT_SLIDE:NEG_ACTIVE" in ids
    assert "MIT_ATT_SLIDE:NEG_QUIET" not in ids  # Already <= 0.50
    assert not any("ORPHAN" in fid for fid in ids)

    cands_restricted = generate_candidate_fixes(
        slides, edges, "T", base, allow_qualitative_upgrade=False, allow_empty_slide_grounding=False
    )
    rids = {c["fix_id"] for c in cands_restricted}
    assert "UP_QUAL:T:tq" not in rids
    assert "GROUND:LEAF_EMPTY" not in rids


def test_knapsack_synergy_matches_brute_force_oracle():
    slides = [
        _sl("A", "a", [_it("ah", "support", "hypothesis", 0.90)]),
        _sl("B", "b", [_it("bh", "support", "hypothesis", 0.90)]),
        _sl("T", "t", [_it("ta", "attack", "quantitative", 0.95), _it("tq", "support", "qualitative", 0.60)]),
    ]
    edges = [
        {"src": "A", "dst": "T", "kind": "support", "weight": 0.90},
        {"src": "B", "dst": "T", "kind": "support", "weight": 0.90},
    ]
    costs = {"UP_HYP:A:ah": 2, "UP_HYP:B:bh": 2, "UP_QUAL:T:tq": 1, "REBUT:T:ta": 5}
    snap = copy.deepcopy(slides)
    res = find_minimal_argument_fix(slides, edges, "T", cost_overrides=costs, max_alternatives=3)
    o_st, o_cost, o_sig = _oracle_min_cost(slides, edges, "T", cost_overrides=costs)
    assert res["status"] == o_st == "OPTIMAL"
    assert res["total_cost"] == o_cost == 6
    assert abs(res["repaired_sigma_target"] - o_sig) < 1e-6
    assert res["proven_optimal"] is True
    assert slides == snap  # Never mutates caller input
    assert solve_deck_argument(res["repaired_slides"], edges, "T")["verdict"] == "PASS"


def test_negative_path_mitigation_and_alternatives():
    slides = [
        _sl("R", "リスク", [_it("r1", "support", "quantitative", 0.95)]),
        _sl("S", "効果", [_it("s1", "support", "quantitative", 0.85)]),
        _sl("T", "承認", [_it("t1", "support", "qualitative", 0.70)]),
    ]
    edges = [
        {"src": "R", "dst": "T", "kind": "attack", "weight": 0.90},
        {"src": "S", "dst": "T", "kind": "support", "weight": 0.90},
    ]
    res = find_minimal_argument_fix(slides, edges, "T", max_alternatives=2)
    assert res["status"] == "OPTIMAL" and res["total_cost"] == 1
    assert any(f["fix_type"] == "MITIGATE_ATTACK_SLIDE" for f in res["minimal_fixes"])


def test_unfixable_root_and_budget_caps_and_max_fixes():
    weak_slides = [
        _sl("A", "a", [_it("ah", "support", "hypothesis", 0.35)]),
        _sl("T", "t", [_it("ta1", "attack", "quantitative", 0.95), _it("ta2", "attack", "quantitative", 0.95)]),
    ]
    weak_edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.40}]
    u1 = find_minimal_argument_fix(weak_slides, weak_edges, "T")
    assert u1["status"] == "UNFIXABLE" and u1["search_stats"]["root_unfixable"] is True
    assert u1["proven_optimal"] is True and u1["total_cost"] is None

    cap_slides = [
        _sl("A", "a", [_it("ah", "support", "hypothesis", 0.90)]),
        _sl("T", "t", [_it("ta", "attack", "quantitative", 0.90)]),
    ]
    cap_edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.90}]
    u2 = find_minimal_argument_fix(
        cap_slides, cap_edges, "T", fix_costs={"UPGRADE_HYPOTHESIS": 3, "REBUT_ATTACK": 3}, max_cost=2
    )
    assert u2["status"] == "UNFIXABLE" and u2["proven_optimal"] is True

    u3 = find_minimal_argument_fix(cap_slides, cap_edges, "T", max_fixes=1)
    o_st, o_c, _ = _oracle_min_cost(cap_slides, cap_edges, "T", max_fixes=1)
    assert u3["status"] == o_st
    assert u3["total_cost"] == o_c


def test_non_monotone_fallback_and_node_cap():
    # tau > 0.50 disables monotone UB pruning while keeping exact optimality.
    slides = [
        _sl("A", "a", [_it("ah", "support", "hypothesis", 0.85)], tau=0.60),
        _sl("T", "t", [_it("ta", "attack", "quantitative", 0.80)], tau=0.50),
    ]
    edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.90}]
    res = find_minimal_argument_fix(slides, edges, "T")
    assert res["search_stats"]["monotone_safe"] is False
    o_st, o_cost, _ = _oracle_min_cost(slides, edges, "T")
    assert res["status"] == o_st and res["total_cost"] == o_cost

    # w == 0 also triggers safe fallback
    z_edges = [{"src": "A", "dst": "T", "kind": "support", "weight": 0.0}]
    rz = find_minimal_argument_fix([_sl("A", "a", [], tau=0.50), _sl("T", "t", [_it("ta", "attack", "quantitative", 0.80)])], z_edges, "T")
    assert rz["search_stats"]["monotone_safe"] is False

    # Tight max_search_nodes sets proven_optimal = False cleanly
    capped = find_minimal_argument_fix(
        [
            _sl("A", "a", [_it("ah", "support", "hypothesis", 0.85), _it("aa", "attack", "quantitative", 0.70)]),
            _sl("B", "b", [_it("bh", "support", "hypothesis", 0.85), _it("ba", "attack", "quantitative", 0.70)]),
            _sl("T", "t", [_it("ta", "attack", "quantitative", 0.85)]),
        ],
        [{"src": "A", "dst": "T", "kind": "support", "weight": 0.85}, {"src": "B", "dst": "T", "kind": "support", "weight": 0.85}],
        "T",
        max_search_nodes=1,
    )
    assert capped["proven_optimal"] is False


def test_apply_fixes_handles_unknown_slide_and_missing_item_id():
    slides = [_sl("T", "t", [{"text": "qual", "role": "support", "evidence_type": "qualitative", "weight": 0.8}])]
    out = apply_fixes(
        slides,
        [
            {"fix_id": "x", "slide_id": "UNKNOWN", "fix_type": "GROUND_EMPTY_SLIDE", "target": "UNKNOWN", "cost": 1},
            {"fix_id": "y", "slide_id": "T", "fix_type": "UPGRADE_QUALITATIVE", "target": "T_i0", "cost": 1},
        ],
    )
    assert out[0]["items"][0]["evidence_type"] == "quantitative"


def test_fix_search_stats_costs_tiebreak_and_alternatives():
    from slide_logic.layer2_fix_search import DEFAULT_FIX_COSTS

    assert all(c >= 1 for c in DEFAULT_FIX_COSTS.values())
    assert DEFAULT_FIX_COSTS["REBUT_ATTACK"] == 1

    # Two identical leaf hypotheses + target attack -> verify exact stats & alternatives cap
    slides = [
        _sl("L1", "l1", [_it("h1", "support", "hypothesis", 0.90)]),
        _sl("L2", "l2", [_it("h2", "support", "hypothesis", 0.90)]),
        _sl("T", "t", [_it("ta", "attack", "quantitative", 0.85), _it("ts", "support", "qualitative", 0.70)]),
    ]
    edges = [
        {"src": "L1", "dst": "T", "kind": "support", "weight": 0.90},
        {"src": "L2", "dst": "T", "kind": "support", "weight": 0.90},
        {"src": "UNKNOWN", "dst": "T", "kind": "support", "weight": 0.90},
    ]
    res = find_minimal_argument_fix(slides, edges, "T", max_alternatives=1, max_fixes=2)
    assert res["status"] == "OPTIMAL"
    assert len(res["alternative_minimal_fixes"]) <= 1
    st = res["search_stats"]
    assert st["nodes_visited"] >= 1
    assert st["evals"] >= st["candidates"] + 1
    assert isinstance(st["pruned_by_ub"], int) and st["pruned_by_ub"] >= 0
    assert isinstance(st["pruned_by_cost"], int) and st["pruned_by_cost"] >= 0
    assert isinstance(st["pruned_by_budget"], int) and st["pruned_by_budget"] >= 0
    # Verify tie-break sigma is >= every alternative's sigma at equal minimal cost
    for alt in res["alternative_minimal_fixes"]:
        assert res["repaired_sigma_target"] >= alt["repaired_sigma_target"] - 1e-9
        assert sum(f["cost"] for f in alt["fixes"]) == res["total_cost"]
