"""Layer 3: Deck-wide visual rhythm linter & deterministic monotony-breaker search.

Pure deterministic Python — zero ML imports and zero numpy dependency (0-second startup).

Enforces the two validated deck-level visual rhythm rules:
  1. `L3_DECK_TOPOLOGY_MONOTONY`: flags >= 3 consecutive slides sharing the exact
     canonical structural signature, and optionally searches `suggest_slide_topology`
     for a non-FAIL alternative reducing `max_run_length <= 2`.
  2. `L3_DECK_EMPHASIS_OVERUSE`: flags excessive semantic accent density across the deck
     (`accent_ratio >= 0.52`) or >= 3 consecutive `risk`-dominant slides.

Per-slide occupancy and body-font bounds are reported strictly as informational summaries
(not pass/fail rules) because single-slide checks (`L3_SPARSE_UNDERFILL` and the
`[8.8, 12.0] px` font clamp) already enforce them without primitive-inherent noise.
"""

from __future__ import annotations

import copy
import math
from collections import Counter
from typing import Any

from slide_logic.layer3_priors import suggest_slide_topology
from slide_logic.layer3_schema import walk_ast
from slide_logic.layer3_solver import lint_and_solve_slide

ACCENT_ROLES: frozenset[str] = frozenset({
    "primary",
    "recommendation",
    "scope",
    "risk",
    "warn",
})

MONOTONY_RUN_THRESHOLD = 3
EMPHASIS_OVERUSE_THRESHOLD = 0.52
RISK_STREAK_THRESHOLD = 3
SLIDE_RISK_RATIO_THRESHOLD = 0.35


def topology_signature(body: dict[str, Any] | None) -> str:
    """Return the canonical structural signature of a slide body AST."""
    if not isinstance(body, dict):
        return "Empty"
    ntype = str(body.get("type", "Unknown"))
    if ntype == "Split":
        direction = str(body.get("direction", "horizontal"))
        kids = [str(c.get("type", "?")) for c in (body.get("children") or []) if isinstance(c, dict)]
        return f"Split({direction})[{','.join(kids)}]"
    if ntype == "Sequence":
        return f"Sequence({body.get('variant', 'chevron')})"
    if ntype == "Hierarchy":
        return f"Hierarchy({body.get('variant', 'pyramid')})"
    if ntype == "Matrix":
        return f"Matrix({body.get('variant', 'table')})"
    if ntype == "Chart":
        return f"Chart({body.get('variant', 'bar')})"
    return ntype


def max_consecutive_run(seq: list[str]) -> tuple[int, str, int, int]:
    """Return `(max_len, value, start_idx, end_idx_inclusive)` for the longest equal run."""
    if not seq:
        return (0, "", 0, 0)
    best_len, best_val, best_s, best_e = 1, seq[0], 0, 0
    cur_len, cur_s = 1, 0
    for i in range(1, len(seq)):
        if seq[i] == seq[i - 1]:
            cur_len += 1
        else:
            if cur_len > best_len:
                best_len, best_val, best_s, best_e = cur_len, seq[i - 1], cur_s, i - 1
            cur_len, cur_s = 1, i
    if cur_len > best_len:
        best_len, best_val, best_s, best_e = cur_len, seq[-1], cur_s, len(seq) - 1
    return (best_len, best_val, best_s, best_e)


def normalized_shannon_entropy(seq: list[str]) -> float:
    """Normalized Shannon entropy in `[0, 1]` over a sequence of signatures."""
    n = len(seq)
    if n <= 1:
        return 0.0
    counts = Counter(seq)
    if len(counts) <= 1:
        return 0.0
    h = -sum((c / n) * math.log2(c / n) for c in counts.values())
    return h / math.log2(n)


def count_slide_emphasis(body: dict[str, Any] | None) -> tuple[int, int, int]:
    """Return `(accented_count, risk_count, total_slots)` across a slide AST."""
    if not isinstance(body, dict):
        return (0, 0, 1)
    accented = 0
    risk = 0
    total = 0

    def _visit(val: Any) -> None:
        nonlocal accented, risk, total
        total += 1
        s = str(val or "none").lower()
        if s in ACCENT_ROLES:
            accented += 1
        if s == "risk":
            risk += 1

    for nd, _ in walk_ast(body):
        nt = nd.get("type")
        if nt in ("Card", "Matrix", "Sequence", "Hierarchy", "Chart", "TimelineGrid", "Cycle", "Tree"):
            _visit(nd.get("emphasis"))
        if nt == "Card":
            for sec in nd.get("sections") or []:
                if isinstance(sec, dict):
                    _visit(sec.get("emphasis"))
            if isinstance(nd.get("footer_bar"), dict):
                _visit(nd["footer_bar"].get("emphasis"))
        elif nt == "Matrix":
            for ce in nd.get("col_emphasis") or []:
                _visit(ce)
            for row in nd.get("rows") or []:
                if isinstance(row, list):
                    for cell in row:
                        if isinstance(cell, dict):
                            _visit(cell.get("emphasis"))
        elif nt == "Sequence":
            for sl in nd.get("slots") or []:
                if isinstance(sl, dict):
                    _visit(sl.get("emphasis"))
        elif nt == "Hierarchy":
            for lv in nd.get("levels") or []:
                if isinstance(lv, dict):
                    _visit(lv.get("emphasis"))
        elif nt == "TimelineGrid":
            for lane in nd.get("lanes") or []:
                if isinstance(lane, dict):
                    for b in lane.get("bars") or []:
                        if isinstance(b, dict):
                            _visit(b.get("emphasis"))
    return (accented, risk, max(total, 1))


def suggest_monotony_breaker(
    slides_ast: list[dict[str, Any]],
    signatures: list[str],
    run_start: int,
    run_end: int,
    theme: dict[str, str] | None = None,
    theme_path: str | None = None,
    monotony_run_threshold: int = MONOTONY_RUN_THRESHOLD,
) -> dict[str, Any]:
    """Deterministically find a non-FAIL topology substitution breaking a monotony run."""
    run_th = max(2, int(monotony_run_threshold))
    if run_end - run_start + 1 < run_th:
        return {"needed": False, "repaired": True}

    target_idx = (run_start + run_end) // 2
    target_slide = slides_ast[target_idx]
    intent = target_slide.get("intent") or {}
    p_logic = str(intent.get("primary_logic") or "enumeration")
    p_role = intent.get("page_role")

    cand_pool: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for lg, rl in [
        (p_logic, p_role),
        ("contrast", "decision"),
        ("schedule", "roadmap"),
        ("quantitative_share", "analysis"),
        ("enumeration", None),
    ]:
        topo = suggest_slide_topology(primary_logic=lg, page_role=rl, top_k=4)
        for c in topo.get("candidates", []):
            if c["name"] not in seen_names:
                seen_names.add(c["name"])
                cand_pool.append(c)

    scored: list[dict[str, Any]] = []
    for c in cand_pool:
        cand_sig = topology_signature(c["ast_skeleton"])
        new_sigs = list(signatures)
        new_sigs[target_idx] = cand_sig
        new_max_run, _, _, _ = max_consecutive_run(new_sigs)
        if new_max_run > run_th - 1:
            continue
        trial = copy.deepcopy(target_slide)
        trial["body"] = copy.deepcopy(c["ast_skeleton"])
        trial["overlays"] = copy.deepcopy(c.get("recommended_overlays", []))
        res = lint_and_solve_slide(trial, theme=theme, theme_path=theme_path)
        if res["verdict"] == "FAIL":
            continue
        scored.append({
            "candidate_name": c["name"],
            "new_signature": cand_sig,
            "new_max_run": new_max_run,
            "verdict": res["verdict"],
            "warning_count": res["warning_count"],
            "avg_occupancy": res["metrics"]["avg_occupancy"],
            "prior_score": c["score"],
            "ast_skeleton": c["ast_skeleton"],
            "recommended_overlays": c.get("recommended_overlays", []),
        })

    scored.sort(
        key=lambda x: (
            0 if x["verdict"] == "PASS" else 1,
            x["warning_count"],
            -x["prior_score"],
            -x["avg_occupancy"],
        )
    )
    if not scored:
        return {
            "needed": True,
            "repaired": False,
            "target_slide_index": target_idx,
            "target_slide_id": target_slide.get("id", f"slide_{target_idx+1}"),
            "old_signature": signatures[target_idx],
        }
    best = scored[0]
    return {
        "needed": True,
        "repaired": True,
        "target_slide_index": target_idx,
        "target_slide_id": target_slide.get("id", f"slide_{target_idx+1}"),
        "old_signature": signatures[target_idx],
        **best,
    }


def lint_deck_visual_rhythm(
    slides_ast: list[dict[str, Any]],
    theme: dict[str, str] | None = None,
    theme_path: str | None = None,
    suggest_repairs: bool = True,
    monotony_run_threshold: int = MONOTONY_RUN_THRESHOLD,
    max_accent_ratio: float = EMPHASIS_OVERUSE_THRESHOLD,
    risk_streak_threshold: int = RISK_STREAK_THRESHOLD,
    slide_risk_ratio_threshold: float = SLIDE_RISK_RATIO_THRESHOLD,
) -> dict[str, Any]:
    """Audit deck-wide topology monotony and semantic emphasis overuse (pure deterministic)."""
    run_th = max(2, int(monotony_run_threshold))
    acc_th = max(0.0, min(1.0, float(max_accent_ratio)))
    rsk_streak_th = max(1, int(risk_streak_threshold))
    slide_rsk_th = max(0.0, min(1.0, float(slide_risk_ratio_threshold)))

    if not slides_ast:
        return {
            "verdict": "FAIL",
            "error": "slides_ast が空です。少なくとも 1 枚以上のスライド AST を指定してください。",
            "issues": [],
            "metrics": {},
            "per_slide_summary": [],
            "monotony_breaker": {"needed": False, "repaired": False},
        }

    signatures: list[str] = []
    per_slide: list[dict[str, Any]] = []
    total_acc = 0
    total_slots = 0
    risk_streak = 0
    cur_risk = 0
    page_fail_count = 0

    for idx, sl in enumerate(slides_ast):
        sig = topology_signature(sl.get("body"))
        signatures.append(sig)
        res = lint_and_solve_slide(sl, theme=theme, theme_path=theme_path)
        m = res["metrics"]
        if res["verdict"] == "FAIL":
            page_fail_count += 1
        acc, rsk, tot = count_slide_emphasis(sl.get("body"))
        total_acc += acc
        total_slots += tot
        slide_risk_ratio = rsk / max(tot, 1)
        is_risk_dom = (
            slide_risk_ratio >= slide_rsk_th
            or str((sl.get("body") or {}).get("emphasis", "")).lower() == "risk"
        )
        if is_risk_dom:
            cur_risk += 1
            if cur_risk > risk_streak:
                risk_streak = cur_risk
        else:
            cur_risk = 0
        per_slide.append({
            "index": idx,
            "slide_id": sl.get("id", f"slide_{idx+1}"),
            "signature": sig,
            "verdict": res["verdict"],
            "avg_occupancy": m["avg_occupancy"],
            "overall_occupancy": m["overall_occupancy"],
            "min_body_font_px": m["min_body_font_px"],
            "max_body_font_px": m["max_body_font_px"],
            "accent_ratio": round(acc / max(tot, 1), 4),
            "risk_dominant": is_risk_dom,
        })

    max_run_len, run_sig, run_start, run_end = max_consecutive_run(signatures)
    norm_ent = normalized_shannon_entropy(signatures)
    accent_ratio = total_acc / max(total_slots, 1)

    issues: list[dict[str, Any]] = []
    monotony_breaker: dict[str, Any] = {"needed": False, "repaired": True}

    if max_run_len >= run_th:
        issues.append({
            "code": "L3_DECK_TOPOLOGY_MONOTONY",
            "severity": "warning",
            "targets": [per_slide[i]["slide_id"] for i in range(run_start, run_end + 1)],
            "detail": (
                f"同一レイアウト骨格 '{run_sig}' が {max_run_len} 頁連続しています"
                f"（スライド {run_start + 1}〜{run_end + 1}）。視覚的単調さを解消してください。"
            ),
        })
        if suggest_repairs:
            monotony_breaker = suggest_monotony_breaker(
                slides_ast=slides_ast,
                signatures=signatures,
                run_start=run_start,
                run_end=run_end,
                theme=theme,
                theme_path=theme_path,
                monotony_run_threshold=run_th,
            )

    if accent_ratio >= acc_th or risk_streak >= rsk_streak_th:
        reasons: list[str] = []
        if accent_ratio >= acc_th:
            reasons.append(f"強調比率 {accent_ratio:.1%} ≥ {acc_th:.0%}")
        if risk_streak >= rsk_streak_th:
            reasons.append(f"risk 優勢スライドが {risk_streak} 頁連続")
        issues.append({
            "code": "L3_DECK_EMPHASIS_OVERUSE",
            "severity": "warning",
            "targets": [p["slide_id"] for p in per_slide if p["risk_dominant"]] or [p["slide_id"] for p in per_slide],
            "detail": f"デッキ全体で意味強調色が過剰です（{' / '.join(reasons)}）。強調を重要論点に絞ってください。",
        })

    verdict = "WARN" if (issues or page_fail_count > 0) else "PASS"
    return {
        "verdict": verdict,
        "slide_count": len(slides_ast),
        "issue_count": len(issues),
        "page_fail_count": page_fail_count,
        "issues": issues,
        "metrics": {
            "max_run_length": max_run_len,
            "dominant_run_signature": run_sig,
            "dominant_run_range": [run_start, run_end],
            "normalized_entropy": round(norm_ent, 4),
            "deck_accent_ratio": round(accent_ratio, 4),
            "risk_streak": risk_streak,
        },
        "thresholds": {
            "monotony_run": run_th,
            "emphasis_overuse_ratio": acc_th,
            "risk_streak": rsk_streak_th,
            "slide_risk_ratio": slide_rsk_th,
        },
        "per_slide_summary": per_slide,
        "monotony_breaker": monotony_breaker,
    }
