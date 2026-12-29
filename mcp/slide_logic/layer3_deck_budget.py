"""Layer 3: Exact 2D Budget 0-1 Knapsack DP for Deck Time & Slide-Count Allocation.

Pure deterministic Python (`math`, `collections.deque` only) — zero ML imports,
zero numpy dependency, and zero empirical heuristic thresholds (0-second startup).

Features:
  - Transitive mandatory prerequisite DAG closure (`requires_ids`)
  - Honest `INFEASIBLE` reporting when mandatory slides exceed time or slide-count budget
  - Exact 2D 0-1 Knapsack DP with GCD time-step compression (globally optimal)
  - Largest-Remainder integer speaking-time allocation conserving `sum(alloc) == time_budget_sec`
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any


def mandatory_closure(slides: list[dict[str, Any]]) -> list[str]:
    """Return mandatory slide IDs including all transitive `requires_ids` in original order."""
    by_id = {str(s["id"]): s for s in slides}
    req = {str(s["id"]) for s in slides if bool(s.get("mandatory", False))}
    q = deque(req)
    while q:
        cur = q.popleft()
        for dep in by_id.get(cur, {}).get("requires_ids") or []:
            dep_id = str(dep)
            if dep_id in by_id and dep_id not in req:
                req.add(dep_id)
                q.append(dep_id)
    return [str(s["id"]) for s in slides if str(s["id"]) in req]


def largest_remainder_allocate(
    selected_slides: list[dict[str, Any]],
    total_budget_sec: int,
) -> dict[str, int]:
    """Allocate exact integer seconds summing strictly to `total_budget_sec`."""
    if not selected_slides:
        return {}
    budget = max(0, int(total_budget_sec))
    base_sum = sum(max(0, int(s["est_sec"])) for s in selected_slides)
    if base_sum <= budget:
        slack = budget - base_sum
        weights = [max(1.0, float(s.get("value", 1.0))) for s in selected_slides]
        w_sum = sum(weights)
        exact_extra = [
            (str(s["id"]), slack * (w / w_sum))
            for s, w in zip(selected_slides, weights)
        ]
        floors = {sid: int(ex) for sid, ex in exact_extra}
        rem = slack - sum(floors.values())
        order = sorted(exact_extra, key=lambda kv: (-(kv[1] - int(kv[1])), kv[0]))
        for i in range(rem):
            floors[order[i][0]] += 1
        return {
            str(s["id"]): max(0, int(s["est_sec"])) + floors[str(s["id"])]
            for s in selected_slides
        }

    # Proportional fallback when total estimated seconds exceed budget
    denom = max(base_sum, 1)
    exact = [
        (str(s["id"]), budget * (max(0, int(s["est_sec"])) / denom))
        for s in selected_slides
    ]
    floors = {sid: int(v) for sid, v in exact}
    rem = budget - sum(floors.values())
    order = sorted(exact, key=lambda kv: (-(kv[1] - int(kv[1])), kv[0]))
    for i in range(rem):
        floors[order[i][0]] += 1
    return floors


def allocate_deck_budget(
    slides: list[dict[str, Any]],
    time_budget_sec: int,
    max_slides: int | None = None,
) -> dict[str, Any]:
    """Optimally select main-deck vs appendix slides under time and slide-count budgets."""
    if not slides:
        return {
            "status": "INFEASIBLE",
            "error": "slides が空です。少なくとも 1 枚以上のスライドを指定してください。",
            "selected_ids": [],
            "appendix_ids": [],
            "mandatory_ids": [],
            "main_deck": [],
            "appendix_slides": [],
            "total_value": 0.0,
            "total_est_sec": 0,
            "total_allocated_sec": 0,
        }

    time_cap = int(time_budget_sec)
    if time_cap <= 0:
        return {
            "status": "INFEASIBLE",
            "error": "time_budget_sec は正の整数である必要があります。",
            "selected_ids": [],
            "appendix_ids": [str(s["id"]) for s in slides],
            "mandatory_ids": mandatory_closure(slides),
            "main_deck": [],
            "appendix_slides": [],
            "total_value": 0.0,
            "total_est_sec": 0,
            "total_allocated_sec": 0,
        }

    slide_cap = len(slides) if max_slides is None else int(max_slides)
    if slide_cap <= 0:
        return {
            "status": "INFEASIBLE",
            "error": "max_slides は正の整数である必要があります。",
            "selected_ids": [],
            "appendix_ids": [str(s["id"]) for s in slides],
            "mandatory_ids": mandatory_closure(slides),
            "main_deck": [],
            "appendix_slides": [],
            "total_value": 0.0,
            "total_est_sec": 0,
            "total_allocated_sec": 0,
        }

    mand_ids_list = mandatory_closure(slides)
    mand_ids = set(mand_ids_list)
    mandatory = [s for s in slides if str(s["id"]) in mand_ids]
    optional = [s for s in slides if str(s["id"]) not in mand_ids]

    mand_time = sum(max(0, int(s["est_sec"])) for s in mandatory)
    mand_count = len(mandatory)
    if mand_time > time_cap or mand_count > slide_cap:
        return {
            "status": "INFEASIBLE",
            "reason": (
                f"必須スライド群（DAG 前提閉包含む）だけで {mand_count} 枚 / {mand_time} 秒を要し、"
                f"予算（{slide_cap} 枚 / {time_cap} 秒）を超過しています。"
            ),
            "min_required_slides": mand_count,
            "min_required_sec": mand_time,
            "time_budget_sec": time_cap,
            "max_slides": slide_cap,
            "selected_ids": [],
            "appendix_ids": [str(s["id"]) for s in slides],
            "mandatory_ids": mand_ids_list,
            "main_deck": [],
            "appendix_slides": [],
            "total_value": 0.0,
            "total_est_sec": 0,
            "total_allocated_sec": 0,
        }

    rem_time = time_cap - mand_time
    rem_k = slide_cap - mand_count

    # GCD compression on time axis preserves exact global optimality
    gcd_step = rem_time
    for s in optional:
        gcd_step = math.gcd(gcd_step, max(0, int(s["est_sec"])))
    step = max(1, gcd_step)
    cap_t = rem_time // step

    dp = [[-1.0] * (cap_t + 1) for _ in range(rem_k + 1)]
    parent: list[list[list[bool]]] = []
    dp[0][0] = 0.0

    for s in optional:
        wt = max(0, int(s["est_sec"])) // step
        val = max(0.0, float(s.get("value", 0.0)))
        take_layer = [[False] * (cap_t + 1) for _ in range(rem_k + 1)]
        for k in range(rem_k, 0, -1):
            for t in range(cap_t, wt - 1, -1):
                prev = dp[k - 1][t - wt]
                if prev >= 0.0:
                    cand = prev + val
                    if cand > dp[k][t] + 1e-12:
                        dp[k][t] = cand
                        take_layer[k][t] = True
        parent.append(take_layer)

    best_v, best_k, best_t = -1.0, 0, 0
    for k in range(rem_k + 1):
        for t in range(cap_t + 1):
            if dp[k][t] > best_v + 1e-12:
                best_v, best_k, best_t = dp[k][t], k, t

    chosen_opt: set[str] = set()
    ck, ct = best_k, best_t
    for i in range(len(optional) - 1, -1, -1):
        if parent[i][ck][ct]:
            s = optional[i]
            chosen_opt.add(str(s["id"]))
            ct -= max(0, int(s["est_sec"])) // step
            ck -= 1

    sel_set = mand_ids | chosen_opt
    selected = [s for s in slides if str(s["id"]) in sel_set]
    unselected = [s for s in slides if str(s["id"]) not in sel_set]
    alloc = largest_remainder_allocate(selected, time_cap)

    main_deck = [
        {
            "id": str(s["id"]),
            "title": str(s.get("title", "")),
            "mandatory": str(s["id"]) in mand_ids,
            "est_sec": max(0, int(s["est_sec"])),
            "allocated_sec": alloc[str(s["id"])],
            "value": float(s.get("value", 0.0)),
        }
        for s in selected
    ]
    appendix_slides = [
        {
            "id": str(s["id"]),
            "title": str(s.get("title", "")),
            "est_sec": max(0, int(s["est_sec"])),
            "value": float(s.get("value", 0.0)),
            "reason": "時間・枚数予算の最適配分により Appendix へ退避",
        }
        for s in unselected
    ]

    return {
        "status": "OPTIMAL",
        "time_budget_sec": time_cap,
        "max_slides": slide_cap,
        "selected_ids": [s["id"] for s in main_deck],
        "appendix_ids": [s["id"] for s in appendix_slides],
        "mandatory_ids": mand_ids_list,
        "total_value": round(sum(float(s.get("value", 0.0)) for s in selected), 4),
        "total_est_sec": sum(max(0, int(s["est_sec"])) for s in selected),
        "total_allocated_sec": sum(alloc.values()),
        "main_deck": main_deck,
        "appendix_slides": appendix_slides,
    }
