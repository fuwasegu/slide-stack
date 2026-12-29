"""Layer 2: Exact minimal argument fix solver (`find_minimal_argument_fix`).

Pure deterministic module (zero ML imports; only stdlib + `layer2_deck_argument`):
  - Signed-path polarized reachability (`compute_signed_reachability`):
      * `{+1}` positive-path slides benefit from strengthening fixes
      * `{-1}` negative-path slides benefit from attack-neutralization fixes
      * `{}` unreachable orphan slides are excluded (zero impact on target)
  - Structural paradox pre-check (`CIRCULAR_ARGUMENT`, `SIGN_CONFLICT_PATH`)
    immediately returns `STRUCTURALLY_BLOCKED`
  - Exact Branch-and-Bound search over positive-cost candidate fix subsets:
      * Root feasibility check proves `UNFIXABLE` in one evaluation when monotone-safe
      * Budget-aware monotone upper bound pruning on `S U R_feasible`
      * Automatic safety fallback (disables monotone UB pruning while keeping exact
        cost/budget-bounded DFS) when non-standard inputs (`tau > 0.50` or `w <= 0`) appear
      * Guarantees soundness, minimum total cost, inclusion-minimality, and
        deterministic tie-breaking by maximum `repaired_sigma_target`
  - Zero empirical thresholds: all policy knobs (`pass_threshold`, `fix_costs`,
    `cost_overrides`, `max_cost`, `max_fixes`, `rebuttal_weight`, `support_weight`,
    `allow_qualitative_upgrade`, `allow_empty_slide_grounding`) are explicit parameters.
"""

from __future__ import annotations

import copy
from typing import Any

from slide_logic.layer2_deck_argument import (
    PASS_THRESHOLD,
    solve_deck_argument,
)

DEFAULT_FIX_COSTS: dict[str, int] = {
    "REBUT_ATTACK": 1,
    "UPGRADE_HYPOTHESIS": 1,
    "UPGRADE_QUALITATIVE": 1,
    "GROUND_EMPTY_SLIDE": 1,
    "MITIGATE_ATTACK_SLIDE": 1,
}


def compute_signed_reachability(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    topo_order: list[str],
) -> dict[str, set[int]]:
    """Compute exact path-sign sets from each slide to `target_slide_id`."""
    slide_ids = [str(s["id"]) for s in slides]
    adj: dict[str, list[tuple[str, int]]] = {sid: [] for sid in slide_ids}
    for e in edges:
        src = str(e.get("src", ""))
        dst = str(e.get("dst", ""))
        if src in adj and dst in adj:
            sign = 1 if str(e.get("kind", "support")).strip().lower() == "support" else -1
            adj[src].append((dst, sign))

    signs_to_target: dict[str, set[int]] = {sid: set() for sid in slide_ids}
    if target_slide_id in signs_to_target:
        signs_to_target[target_slide_id] = {1}
    for u in reversed(topo_order):
        for v, edge_sign in adj.get(u, []):
            for sv in signs_to_target.get(v, set()):
                signs_to_target[u].add(edge_sign * sv)
    return signs_to_target


def generate_candidate_fixes(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    base_res: dict[str, Any],
    *,
    fix_costs: dict[str, int] | None = None,
    cost_overrides: dict[str, int] | None = None,
    rebuttal_weight: float = 0.80,
    support_weight: float = 0.80,
    allow_qualitative_upgrade: bool = True,
    allow_empty_slide_grounding: bool = True,
) -> list[dict[str, Any]]:
    """Generate deterministic candidate edits polarized by signed reachability."""
    topo_order = list(base_res.get("topological_order") or [])
    signs_map = compute_signed_reachability(slides, edges, target_slide_id, topo_order)
    slide_sigmas = base_res.get("slide_sigmas") or {}

    in_edge_count: dict[str, int] = {str(s["id"]): 0 for s in slides}
    for e in edges:
        dst = str(e.get("dst", ""))
        if dst in in_edge_count:
            in_edge_count[dst] += 1

    type_costs = {**DEFAULT_FIX_COSTS, **(fix_costs or {})}
    id_costs = cost_overrides or {}

    def _cost_for(fix_id: str, fix_type: str) -> int:
        raw = id_costs.get(fix_id, type_costs.get(fix_type, 1))
        return max(1, int(raw))

    fixes: list[dict[str, Any]] = []
    for slide in slides:
        sid = str(slide["id"])
        signs = signs_map.get(sid, set())
        if len(signs) != 1:
            # Exclude unreachable slides (empty) and conflicting slides (handled before search).
            continue
        sign = next(iter(signs))
        items = slide.get("items") or []

        if sign == 1:
            rebutted = {
                str(it.get("rebuts"))
                for it in items
                if str(it.get("role", "")).strip().lower() == "rebuttal" and it.get("rebuts")
            }
            has_local_support = False
            for idx, it in enumerate(items):
                iid = str(it.get("id") or f"{sid}_i{idx}")
                role = str(it.get("role", "support")).strip().lower()
                ev = str(it.get("evidence_type", "qualitative")).strip().lower()

                if role == "attack" and iid not in rebutted:
                    fid = f"REBUT:{sid}:{iid}"
                    fixes.append(
                        {
                            "fix_id": fid,
                            "slide_id": sid,
                            "fix_type": "REBUT_ATTACK",
                            "target": iid,
                            "weight": float(rebuttal_weight),
                            "cost": _cost_for(fid, "REBUT_ATTACK"),
                            "action": f"スライド '{sid}' の反証 '{iid}' に定量的な緩和策・試算反駁を追加",
                        }
                    )
                elif role == "support":
                    has_local_support = True
                    if ev == "hypothesis":
                        fid = f"UP_HYP:{sid}:{iid}"
                        fixes.append(
                            {
                                "fix_id": fid,
                                "slide_id": sid,
                                "fix_type": "UPGRADE_HYPOTHESIS",
                                "target": iid,
                                "cost": _cost_for(fid, "UPGRADE_HYPOTHESIS"),
                                "action": f"スライド '{sid}' の仮説根拠 '{iid}' を定量実績へ昇格",
                            }
                        )
                    elif ev == "qualitative" and allow_qualitative_upgrade:
                        fid = f"UP_QUAL:{sid}:{iid}"
                        fixes.append(
                            {
                                "fix_id": fid,
                                "slide_id": sid,
                                "fix_type": "UPGRADE_QUALITATIVE",
                                "target": iid,
                                "cost": _cost_for(fid, "UPGRADE_QUALITATIVE"),
                                "action": f"スライド '{sid}' の定性根拠 '{iid}' を定量実績へ補強",
                            }
                        )

            # Leaf-only empty slide grounding prevents bypassing upstream epistemic grounding.
            if allow_empty_slide_grounding and in_edge_count.get(sid, 0) == 0 and not has_local_support:
                fid = f"GROUND:{sid}"
                fixes.append(
                    {
                        "fix_id": fid,
                        "slide_id": sid,
                        "fix_type": "GROUND_EMPTY_SLIDE",
                        "target": sid,
                        "weight": float(support_weight),
                        "cost": _cost_for(fid, "GROUND_EMPTY_SLIDE"),
                        "action": f"葉スライド '{sid}' に定量的な支持根拠を追加",
                    }
                )

        elif sign == -1:
            if float(slide_sigmas.get(sid, 0.50)) > 0.50:
                fid = f"MIT_ATT_SLIDE:{sid}"
                fixes.append(
                    {
                        "fix_id": fid,
                        "slide_id": sid,
                        "fix_type": "MITIGATE_ATTACK_SLIDE",
                        "target": sid,
                        "weight": float(rebuttal_weight),
                        "cost": _cost_for(fid, "MITIGATE_ATTACK_SLIDE"),
                        "action": f"負経路の攻撃スライド '{sid}' に対策・反証項目を追加して攻撃力を中和",
                    }
                )

    fixes.sort(key=lambda f: f["fix_id"])
    return fixes


def apply_fixes(slides: list[dict[str, Any]], fixes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pure non-mutating deepcopy transform applying candidate fixes to slides."""
    cloned = copy.deepcopy(slides)
    if not fixes:
        return cloned
    by_id = {str(s["id"]): s for s in cloned}
    for f in fixes:
        sid = f["slide_id"]
        slide = by_id.get(sid)
        if slide is None:
            continue
        ftype = f["fix_type"]
        items = slide.setdefault("items", [])
        if ftype == "REBUT_ATTACK":
            items.append(
                {
                    "id": f"FIX_REB_{f['target']}",
                    "text": f"rebuttal for {f['target']}",
                    "evidence_type": "quantitative",
                    "role": "rebuttal",
                    "weight": float(f.get("weight", 0.80)),
                    "rebuts": f["target"],
                }
            )
        elif ftype in ("UPGRADE_HYPOTHESIS", "UPGRADE_QUALITATIVE"):
            target_id = f["target"]
            for idx, it in enumerate(items):
                iid = str(it.get("id") or f"{sid}_i{idx}")
                if iid == target_id:
                    it["evidence_type"] = "quantitative"
                    break
        elif ftype == "GROUND_EMPTY_SLIDE":
            items.append(
                {
                    "id": f"FIX_SUP_{sid}",
                    "text": f"quantitative support for {sid}",
                    "evidence_type": "quantitative",
                    "role": "support",
                    "weight": float(f.get("weight", 0.80)),
                }
            )
        elif ftype == "MITIGATE_ATTACK_SLIDE":
            items.append(
                {
                    "id": f"FIX_MIT_{sid}",
                    "text": f"counter-evidence mitigating {sid}",
                    "evidence_type": "quantitative",
                    "role": "attack",
                    "weight": float(f.get("weight", 0.80)),
                }
            )
    return cloned


def _is_monotone_safe(slides: list[dict[str, Any]], edges: list[dict[str, Any]]) -> bool:
    for s in slides:
        if float(s.get("tau", 0.50)) > 0.50 + 1e-12:
            return False
    for e in edges:
        if float(e.get("weight", 0.80)) <= 0.0:
            return False
    return True


def _public_fix_view(f: dict[str, Any]) -> dict[str, Any]:
    return {
        "fix_id": f["fix_id"],
        "slide_id": f["slide_id"],
        "fix_type": f["fix_type"],
        "target": f["target"],
        "cost": f["cost"],
        "action": f["action"],
    }


def _eval_subset(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_id: str,
    fixes: list[dict[str, Any]],
    pass_threshold: float,
) -> dict[str, Any]:
    mod = apply_fixes(slides, fixes)
    return solve_deck_argument(mod, edges, target_id, pass_threshold=pass_threshold)


def find_minimal_argument_fix(
    slides: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_slide_id: str,
    *,
    pass_threshold: float = PASS_THRESHOLD,
    fix_costs: dict[str, int] | None = None,
    cost_overrides: dict[str, int] | None = None,
    max_cost: int | None = None,
    max_fixes: int | None = None,
    rebuttal_weight: float = 0.80,
    support_weight: float = 0.80,
    allow_qualitative_upgrade: bool = True,
    allow_empty_slide_grounding: bool = True,
    max_alternatives: int = 3,
    max_search_nodes: int = 50_000,
) -> dict[str, Any]:
    """Exact minimum-cost Branch-and-Bound solver for multi-slide QBAF DAG repair."""
    target_id = str(target_slide_id)
    slide_ids = {str(s["id"]) for s in slides}
    if not slides or target_id not in slide_ids:
        return {
            "status": "INVALID_INPUT",
            "verdict": "FAIL",
            "error": "slides が空、または target_slide_id が slides に存在しません。",
            "minimal_fixes": [],
            "alternative_minimal_fixes": [],
            "total_cost": None,
            "base_sigma_target": 0.0,
            "repaired_sigma_target": 0.0,
            "max_achievable_sigma": 0.0,
            "proven_optimal": True,
            "search_stats": {},
            "repaired_slides": copy.deepcopy(slides),
            "recommendation": "入力スライドと target_slide_id を確認してください。",
        }

    base_eval = solve_deck_argument(slides, edges, target_id, pass_threshold=pass_threshold)
    base_sigma = float(base_eval["sigma_target"])
    paradox_codes = {p["code"] for p in base_eval.get("paradoxes") or []}
    blocking = sorted(paradox_codes & {"CIRCULAR_ARGUMENT", "SIGN_CONFLICT_PATH"})
    if blocking:
        return {
            "status": "STRUCTURALLY_BLOCKED",
            "verdict": "FAIL",
            "blocking_paradoxes": blocking,
            "paradoxes": base_eval["paradoxes"],
            "minimal_fixes": [],
            "alternative_minimal_fixes": [],
            "total_cost": None,
            "base_sigma_target": base_sigma,
            "repaired_sigma_target": base_sigma,
            "max_achievable_sigma": base_sigma,
            "proven_optimal": True,
            "search_stats": {"candidates": 0, "nodes_visited": 0, "monotone_safe": False},
            "repaired_slides": copy.deepcopy(slides),
            "recommendation": (
                f"構造的矛盾（{', '.join(blocking)}）があるため項目修正では解消できません。"
                "スライド間のエッジ構造を先に修正してください。"
            ),
        }

    if base_eval["verdict"] == "PASS":
        return {
            "status": "ALREADY_PASS",
            "verdict": "PASS",
            "minimal_fixes": [],
            "alternative_minimal_fixes": [],
            "total_cost": 0,
            "base_sigma_target": base_sigma,
            "repaired_sigma_target": base_sigma,
            "max_achievable_sigma": base_sigma,
            "proven_optimal": True,
            "search_stats": {"candidates": 0, "nodes_visited": 0, "monotone_safe": _is_monotone_safe(slides, edges)},
            "repaired_slides": copy.deepcopy(slides),
            "recommendation": "すでに基準を満たしているため追加修正は不要です。",
        }

    candidates = generate_candidate_fixes(
        slides,
        edges,
        target_id,
        base_eval,
        fix_costs=fix_costs,
        cost_overrides=cost_overrides,
        rebuttal_weight=rebuttal_weight,
        support_weight=support_weight,
        allow_qualitative_upgrade=allow_qualitative_upgrade,
        allow_empty_slide_grounding=allow_empty_slide_grounding,
    )

    monotone_safe = _is_monotone_safe(slides, edges)

    # Single-step sensitivity for heuristic variable ordering (finds tight incumbent early).
    scored: list[tuple[float, float, int, str, dict[str, Any]]] = []
    for f in candidates:
        s_eval = _eval_subset(slides, edges, target_id, [f], pass_threshold)
        d = float(s_eval["sigma_target"]) - base_sigma
        ratio = d / float(f["cost"])
        scored.append((-ratio, -d, int(f["cost"]), f["fix_id"], {**f, "single_delta_sigma": round(d, 4)}))
    scored.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    ordered = [t[4] for t in scored]
    n = len(ordered)

    # Root feasibility check when monotone_safe holds.
    max_achievable = base_sigma
    if monotone_safe:
        full_eval = _eval_subset(slides, edges, target_id, ordered, pass_threshold)
        max_achievable = float(full_eval["sigma_target"])
        if full_eval["verdict"] != "PASS":
            return {
                "status": "UNFIXABLE",
                "verdict": "FAIL",
                "minimal_fixes": [],
                "alternative_minimal_fixes": [],
                "total_cost": None,
                "base_sigma_target": base_sigma,
                "repaired_sigma_target": base_sigma,
                "max_achievable_sigma": max_achievable,
                "proven_optimal": True,
                "search_stats": {
                    "candidates": n,
                    "evals": n + 1,
                    "nodes_visited": 1,
                    "pruned_by_ub": 1,
                    "pruned_by_cost": 0,
                    "pruned_by_budget": 0,
                    "monotone_safe": True,
                    "root_unfixable": True,
                },
                "repaired_slides": copy.deepcopy(slides),
                "recommendation": (
                    f"全 {n} 件の候補修正を適用しても上限 σ={max_achievable:.4f} < {pass_threshold:.2f} です。"
                    "新規の定量エビデンスを調達するか、主張を検証・PoC スコープへ引き下げてください。"
                ),
            }

    best_cost: int | None = None
    best_sigma: float = -1.0
    best_sols: list[tuple[list[dict[str, Any]], float]] = []

    nodes_visited = 0
    evals = n + (1 if monotone_safe else 0)
    pruned_by_ub = 0
    pruned_by_cost = 0
    pruned_by_budget = 0
    proven_optimal = True

    def _record_solution(chosen: list[dict[str, Any]], cur_cost: int, sig: float) -> None:
        nonlocal best_cost, best_sigma, best_sols
        if best_cost is None or cur_cost < best_cost:
            best_cost = cur_cost
            best_sigma = sig
            best_sols = [(list(chosen), sig)]
        elif cur_cost == best_cost:
            if sig > best_sigma + 1e-12:
                best_sigma = sig
                best_sols.insert(0, (list(chosen), sig))
            else:
                best_sols.append((list(chosen), sig))
            best_sols.sort(key=lambda item: (-item[1], tuple(x["fix_id"] for x in item[0])))
            if len(best_sols) > max(1, max_alternatives + 1):
                best_sols = best_sols[: max(1, max_alternatives + 1)]

    def _eff_cost_limit() -> int | None:
        if best_cost is not None and max_cost is not None:
            return min(best_cost, max_cost)
        return best_cost if best_cost is not None else max_cost

    def _dfs(idx: int, chosen: list[dict[str, Any]], cur_cost: int) -> None:
        nonlocal nodes_visited, evals, pruned_by_ub, pruned_by_cost, pruned_by_budget, proven_optimal, max_achievable

        if nodes_visited >= max_search_nodes:
            proven_optimal = False
            return
        nodes_visited += 1

        if max_cost is not None and cur_cost > max_cost:
            pruned_by_budget += 1
            return
        if max_fixes is not None and len(chosen) > max_fixes:
            pruned_by_budget += 1
            return
        if best_cost is not None and cur_cost > best_cost:
            pruned_by_cost += 1
            return

        if chosen:
            cur_eval = _eval_subset(slides, edges, target_id, chosen, pass_threshold)
            evals += 1
            cur_sig = float(cur_eval["sigma_target"])
            if not monotone_safe and cur_sig > max_achievable:
                max_achievable = cur_sig
            if cur_eval["verdict"] == "PASS":
                _record_solution(chosen, cur_cost, cur_sig)
                # All fix costs >= 1, so extending a passing set strictly increases cost.
                return

        if idx >= n:
            return
        if max_fixes is not None and len(chosen) == max_fixes:
            pruned_by_budget += 1
            return
        if best_cost is not None and cur_cost >= best_cost:
            pruned_by_cost += 1
            return

        if monotone_safe:
            eff_lim = _eff_cost_limit()
            if eff_lim is not None:
                rem_budget = eff_lim - cur_cost
                r_feas = [f for f in ordered[idx:] if f["cost"] <= rem_budget]
            else:
                r_feas = ordered[idx:]
            if not r_feas:
                pruned_by_budget += 1
                return
            ub_eval = _eval_subset(slides, edges, target_id, chosen + r_feas, pass_threshold)
            evals += 1
            if ub_eval["verdict"] != "PASS":
                pruned_by_ub += 1
                return

        nxt = ordered[idx]
        nxt_cost = cur_cost + int(nxt["cost"])
        eff_lim = _eff_cost_limit()
        if (eff_lim is None or nxt_cost <= eff_lim) and (max_fixes is None or len(chosen) + 1 <= max_fixes):
            chosen.append(nxt)
            _dfs(idx + 1, chosen, nxt_cost)
            chosen.pop()
        else:
            pruned_by_budget += 1

        _dfs(idx + 1, chosen, cur_cost)

    _dfs(0, [], 0)

    if not best_sols:
        reason = "予算・手数制約" if (max_cost is not None or max_fixes is not None) else "候補集合"
        return {
            "status": "UNFIXABLE",
            "verdict": "FAIL",
            "minimal_fixes": [],
            "alternative_minimal_fixes": [],
            "total_cost": None,
            "base_sigma_target": base_sigma,
            "repaired_sigma_target": base_sigma,
            "max_achievable_sigma": max_achievable,
            "proven_optimal": proven_optimal,
            "search_stats": {
                "candidates": n,
                "evals": evals,
                "nodes_visited": nodes_visited,
                "pruned_by_ub": pruned_by_ub,
                "pruned_by_cost": pruned_by_cost,
                "pruned_by_budget": pruned_by_budget,
                "monotone_safe": monotone_safe,
            },
            "repaired_slides": copy.deepcopy(slides),
            "recommendation": (
                f"{reason}内では PASS（σ ≥ {pass_threshold:.2f}）へ到達する修正集合が存在しません。"
                f"（無制約上限 σ={max_achievable:.4f}）予算を緩和するか主張トーンを調整してください。"
            ),
        }

    primary_fixes, primary_sigma = best_sols[0]
    alts = [
        {"fixes": [_public_fix_view(x) for x in sol_fixes], "repaired_sigma_target": sol_sig}
        for sol_fixes, sol_sig in best_sols[1 : 1 + max_alternatives]
    ]
    repaired_slides = apply_fixes(slides, primary_fixes)
    return {
        "status": "OPTIMAL",
        "verdict": "PASS",
        "minimal_fixes": [_public_fix_view(x) for x in primary_fixes],
        "alternative_minimal_fixes": alts,
        "total_cost": best_cost,
        "base_sigma_target": base_sigma,
        "repaired_sigma_target": primary_sigma,
        "max_achievable_sigma": max_achievable,
        "proven_optimal": proven_optimal,
        "search_stats": {
            "candidates": n,
            "evals": evals,
            "nodes_visited": nodes_visited,
            "pruned_by_ub": pruned_by_ub,
            "pruned_by_cost": pruned_by_cost,
            "pruned_by_budget": pruned_by_budget,
            "monotone_safe": monotone_safe,
        },
        "repaired_slides": repaired_slides,
        "recommendation": (
            f"最小コスト {best_cost}（{len(primary_fixes)} 手）で σ={base_sigma:.4f} → {primary_sigma:.4f}（PASS）へ修復可能です。"
        ),
    }
