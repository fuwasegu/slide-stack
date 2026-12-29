"""Layer 3: 17-Rule Semantic-Visual, Structural, and Density Linter.

Pure deterministic Python — NO torch/transformers/sentence_transformers imports.
"""

from __future__ import annotations

import re
from typing import Any

from slide_logic.layer3_schema import (
    BODY_W,
    FOCUS_WORDS_RE,
    LEAF_TYPES,
    MAJOR_FIG_TYPES,
    SPARSE_UNDERFILL_THRESHOLD,
    TYPO,
    count_tree_nodes,
    extract_cell_child_ast,
    walk_ast,
    wrap_text_lines,
)


def _has_any_emphasis_in_node(nd: dict[str, Any]) -> bool:
    if nd.get("emphasis") and nd.get("emphasis") != "none":
        return True
    for k in ("slots", "levels", "nodes"):
        for sub in nd.get(k, []):
            if isinstance(sub, dict) and sub.get("emphasis") not in (None, "none"):
                return True
    if nd.get("type") == "Matrix":
        for ce in nd.get("col_emphasis", []):
            if ce not in (None, "none"):
                return True
        for row in nd.get("rows", []):
            if isinstance(row, list):
                for cell in row:
                    if isinstance(cell, dict) and cell.get("emphasis") not in (None, "none"):
                        return True
    if nd.get("type") == "TimelineGrid":
        for lane in nd.get("lanes", []):
            if isinstance(lane, dict):
                for b in lane.get("bars", []):
                    if isinstance(b, dict) and b.get("emphasis") not in (None, "none"):
                        return True
    if nd.get("type") == "Tree":
        stack = [nd.get("root")]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                if cur.get("emphasis") not in (None, "none"):
                    return True
                stack.extend(cur.get("children", []))
    return False


def _chart_effective_y_max(chart: dict[str, Any]) -> float | None:
    if chart.get("shared_y_max") is not None:
        return float(chart["shared_y_max"])
    if chart.get("y_max") is not None:
        return float(chart["y_max"])
    variant = chart.get("variant", "bar")
    series = chart.get("series") or []
    if not series:
        return None
    if variant == "stacked_bar":
        n_cats = max((len(s.get("values", [])) for s in series if isinstance(s, dict)), default=0)
        if n_cats == 0:
            return None
        totals = [sum(float(s.get("values", [0] * n_cats)[i]) for s in series if isinstance(s, dict) and i < len(s.get("values", []))) for i in range(n_cats)]
        return max(totals) if totals else None
    vals = [float(v) for s in series if isinstance(s, dict) for v in s.get("values", []) if isinstance(v, (int, float))]
    return max(vals) if vals else None


def _count_complex_elements(nd: dict[str, Any]) -> int:
    nt = nd.get("type")
    if nt == "Tree":
        return count_tree_nodes(nd.get("root"))
    if nt == "Matrix":
        rows = nd.get("rows") or []
        cols = nd.get("cols") or []
        return len(rows) * max(1, len(cols))
    if nt == "TimelineGrid":
        periods = nd.get("periods") or []
        lanes = nd.get("lanes") or []
        bars = sum(len(l.get("bars", [])) + len(l.get("milestones", [])) for l in lanes if isinstance(l, dict))
        return max(bars, len(lanes) * max(1, len(periods)))
    return 0


def _collect_empty_nested_issues(node: dict[str, Any]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for nd, _ in walk_ast(node):
        nt = nd.get("type")
        nid = nd.get("id", nt)
        if nt == "Split":
            ch = nd.get("children")
            if not ch or not isinstance(ch, list):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Split ({nid}) に子要素がありません。"})
        elif nt == "Sequence":
            slots = nd.get("slots")
            if not slots or not isinstance(slots, list):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Sequence ({nid}) にスロットがありません。"})
            else:
                for sl in slots:
                    if isinstance(sl, dict) and sl.get("body") == {}:
                        issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": sl.get("id", nid), "message": f"Sequence スロット ({sl.get('id', nid)}) の body が空です。"})
        elif nt == "Hierarchy":
            levels = nd.get("levels")
            if not levels or not isinstance(levels, list):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Hierarchy ({nid}) に階層がありません。"})
            else:
                for lv in levels:
                    if isinstance(lv, dict) and lv.get("body") == {}:
                        issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": lv.get("id", nid), "message": f"Hierarchy レベル ({lv.get('id', nid)}) の body が空です。"})
        elif nt == "Matrix":
            if not nd.get("cols") or not nd.get("rows"):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Matrix ({nid}) の cols または rows が空です。"})
            else:
                for ri, row in enumerate(nd.get("rows", [])):
                    if isinstance(row, list):
                        for ci, cell in enumerate(row):
                            if isinstance(cell, dict) and ("body" in cell and cell["body"] == {}):
                                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": f"{nid}.r{ri}.c{ci}", "message": f"Matrix セル ({nid}.r{ri}.c{ci}) の入れ子 body が空です。"})
        elif nt == "Cycle":
            if not nd.get("nodes"):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Cycle ({nid}) にノードがありません。"})
        elif nt == "TimelineGrid":
            if not nd.get("periods") or not nd.get("lanes"):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"TimelineGrid ({nid}) の periods または lanes が空です。"})
        elif nt == "Tree":
            if not nd.get("root") or not isinstance(nd.get("root"), dict):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Tree ({nid}) に root ノードがありません。"})
        elif nt == "Chart":
            if not nd.get("series"):
                issues.append({"code": "L3_EMPTY_NESTED_SLOT", "severity": "error", "target": nid, "message": f"Chart ({nid}) に series データがありません。"})
    return issues


def lint_semantic_visual(slide: dict[str, Any]) -> list[dict[str, Any]]:
    """Pre-solve semantic, visual, and AST structural rules."""
    issues: list[dict[str, Any]] = []
    intent = slide.get("intent", {})
    p_logic = intent.get("primary_logic", "")
    page_role = intent.get("page_role", "")
    body = slide["body"]
    overlays = slide.get("overlays", [])
    lead = slide.get("lead_message", "")
    title = slide.get("title", "")

    # 1. Title 1-line strict
    t_lines = wrap_text_lines(title, BODY_W - 10.0, TYPO["title_px"])
    if len(t_lines) > 1:
        issues.append({
            "code": "L3_TITLE_OVERFLOW",
            "severity": "error",
            "message": f"タイトルが {len(t_lines)} 行に折り返しています（1行厳守・20px）。",
        })

    # 2. Lead 2-line strict
    l_lines = wrap_text_lines(lead, BODY_W - 24.0, TYPO["lead_px"])
    if len(l_lines) > 2:
        issues.append({
            "code": "L3_LEAD_OVERFLOW",
            "severity": "error",
            "message": f"リード文が {len(l_lines)} 行に溢れています（2行厳守・13px）。",
        })

    all_nodes = list(walk_ast(body))
    max_depth = max((d for _, d in all_nodes), default=0)

    # 3. Parallel logic using chevron
    if p_logic in ("enumeration", "typology") and body.get("type") == "Sequence" and body.get("variant") == "chevron":
        issues.append({
            "code": "L3_PARALLEL_CHEVRON",
            "severity": "error",
            "message": f"主ロジックが並列系 ({p_logic}) なのに矢羽根 (Sequence/chevron) を使用しています。",
        })

    # 4. Sequential logic without flow indicator
    if p_logic in ("sequence", "maturity") and body.get("type") == "Split" and body.get("connector", "none") == "none":
        ch_titles = [c.get("title", "") for c in body.get("children", []) if isinstance(c, dict)]
        has_nums = bool(ch_titles) and all(bool(re.match(r"^(?:[0-9０-９]+|Step|Phase|フェーズ)", t)) for t in ch_titles if t)
        if not has_nums:
            issues.append({
                "code": "L3_ORDER_WITHOUT_FLOW",
                "severity": "error",
                "message": f"主ロジックが順序系 ({p_logic}) なのに接続矢印・矢羽根・番号がありません。",
            })

    # 5. Derivation / response flat equal split without connector
    if p_logic in ("derivation", "response") and body.get("type") == "Split" and len(body.get("children", [])) == 2:
        ratios = body.get("ratios")
        conn = body.get("connector", "none")
        if conn == "none" and (ratios is None or ratios == "auto" or (isinstance(ratios, list) and abs(ratios[0] - ratios[1]) < 0.08)):
            issues.append({
                "code": "L3_DERIVATION_FLAT_SPLIT",
                "severity": "warning",
                "message": "導出・課題→解決ロジックに対して等幅2列かつ導出三角がありません。",
            })

    # 6. Symmetric contrast
    if p_logic == "contrast":
        emph_set: set[str] = set()
        if body.get("type") == "Split":
            for ch in body.get("children", []):
                if isinstance(ch, dict):
                    emph_set.add(ch.get("emphasis", "none"))
                    if ch.get("type") == "Matrix":
                        emph_set.update(ch.get("col_emphasis", ["none"]))
        elif body.get("type") == "Matrix":
            emph_set.update(body.get("col_emphasis", ["none"]))
        if len(emph_set) <= 1:
            issues.append({
                "code": "L3_SYMMETRIC_CONTRAST",
                "severity": "error",
                "message": "比較・推奨ロジック (contrast) なのに両案の強調が対称です。",
            })

    # 7. Lead has focus word but diagram has no emphasis/overlay
    has_any_emphasis = any(_has_any_emphasis_in_node(nd) for nd, _ in all_nodes)
    if any(ov.get("type") in ("focus_frame", "callout", "index_badge") for ov in overlays):
        has_any_emphasis = True
    if FOCUS_WORDS_RE.search(lead) and not has_any_emphasis:
        issues.append({
            "code": "L3_NO_EMPHASIS_ON_FOCUS",
            "severity": "warning",
            "message": "リード文に焦点語がありますが、図中に強調がありません。",
        })

    # 8, 9, 10: Node-level checks
    charts_by_unit: dict[str, list[tuple[str, float | None, float | None]]] = {}
    for nd, _ in all_nodes:
        nt = nd.get("type")
        nid = nd.get("id", nt)
        if nt == "Cycle" and not nd.get("directed", True):
            issues.append({
                "code": "L3_UNDIRECTED_CYCLE",
                "severity": "error",
                "target": nid,
                "message": f"循環図 ({nid}) に進行方向の矢印がありません。",
            })
        if nd.get("flow_direction") == "rtl":
            issues.append({
                "code": "L3_REVERSE_FLOW",
                "severity": "warning",
                "target": nid,
                "message": f"ノード ({nid}) が右→左 (rtl) です。",
            })
        fpx = nd.get("font_px")
        if fpx is not None and float(fpx) > TYPO["body_max_px"] + 0.01:
            issues.append({
                "code": "L3_FONT_TOO_LARGE",
                "severity": "error",
                "target": nid,
                "message": f"ノード ({nid}) の本文サイズ {fpx}px が上限 12px を超えています。",
            })
        if nt == "Chart":
            unit = str(nd.get("unit", "")).strip()
            if unit:
                explicit = nd.get("shared_y_max") if nd.get("shared_y_max") is not None else nd.get("y_max")
                eff = _chart_effective_y_max(nd)
                charts_by_unit.setdefault(unit, []).append((str(nid), float(explicit) if explicit is not None else None, eff))

    # 11. Color role collision
    color_roles = slide.get("color_role_map", {})
    by_color: dict[str, list[str]] = {}
    for role_name, hex_col in color_roles.items():
        if isinstance(hex_col, str):
            by_color.setdefault(hex_col.upper(), []).append(role_name)
    for hex_col, roles in by_color.items():
        if len(roles) >= 2:
            issues.append({
                "code": "L3_COLOR_ROLE_COLLISION",
                "severity": "error",
                "message": f"同一アクセント色 ({hex_col}) が複数ロール {roles} に多重割当されています。",
            })

    # 12. Too many major figures
    if body.get("type") == "Split":
        major_children = [ch for ch in body.get("children", []) if isinstance(ch, dict) and ch.get("type") in MAJOR_FIG_TYPES]
        if len(major_children) >= 4:
            issues.append({
                "code": "L3_TOO_MANY_MAJOR_FIGS",
                "severity": "error",
                "message": f"1頁に独立した主要図表が {len(major_children)} 個並んでいます（上限3）。",
            })

    # 13. Ring org chart
    if page_role == "team" and p_logic == "hierarchy" and body.get("type") == "Cycle":
        issues.append({
            "code": "L3_RING_ORG_CHART",
            "severity": "warning",
            "message": "体制・指揮系統に循環図が使われています。",
        })

    # 14. Excessive nesting depth
    if max_depth > 3:
        issues.append({
            "code": "L3_EXCESSIVE_NESTING",
            "severity": "warning",
            "message": f"入れ子深度が {max_depth} 段に達しています。",
        })

    # 15. Unified chart scale (new rule)
    for unit, items in charts_by_unit.items():
        if len(items) >= 2:
            explicits = [e for _, e, _ in items]
            effs = [ef for _, _, ef in items if ef is not None]
            has_mismatch_explicit = len({round(e, 4) for e in explicits if e is not None}) >= 2
            has_unshared_diff = any(e is None for e in explicits) and len(effs) >= 2 and (max(effs) - min(effs)) / max(1e-6, max(effs)) > 0.10
            if has_mismatch_explicit or has_unshared_diff:
                issues.append({
                    "code": "L3_UNIFIED_CHART_SCALE",
                    "severity": "warning",
                    "message": f"同一単位 ({unit}) の複数 Chart で y 軸上限 (shared_y_max) が不統一です。",
                })

    # 16. Complex figure without callout/emphasis/index_badge (new rule)
    has_overlay_callout = any(ov.get("type") in ("focus_frame", "callout", "index_badge") for ov in overlays)
    for nd, _ in all_nodes:
        if nd.get("type") in ("Tree", "Matrix", "TimelineGrid"):
            cnt = _count_complex_elements(nd)
            if cnt >= 12 and not _has_any_emphasis_in_node(nd) and not has_overlay_callout:
                issues.append({
                    "code": "L3_COMPLEX_WITHOUT_CALLOUT",
                    "severity": "warning",
                    "target": nd.get("id"),
                    "message": f"{nd.get('type')} ({nd.get('id')}) は {cnt} 要素ありますが、強調・focus_frame・index_badge が0件です。",
                })

    # 17. Empty nested slot (new rule)
    issues.extend(_collect_empty_nested_issues(body))

    return issues


def lint_post_solve(slide: dict[str, Any], layout_ir: dict[str, Any]) -> list[dict[str, Any]]:
    """Post-solve rules requiring resolved node boxes and occupancy metrics."""
    issues: list[dict[str, Any]] = []
    node_boxes = layout_ir.get("node_boxes", {})
    overlays = slide.get("overlays", [])

    # L3_BROKEN_OVERLAY_REF (error)
    for idx, ov in enumerate(overlays):
        otype = ov.get("type")
        oid = ov.get("id", f"ov_{idx}")
        refs: list[str] = []
        if otype == "focus_frame":
            refs.extend(str(t) for t in (ov.get("target_ids") or []))
        elif otype == "return_arrow":
            if ov.get("from"):
                refs.append(str(ov["from"]))
            if ov.get("to"):
                refs.append(str(ov["to"]))
        elif otype in ("side_arrow", "index_badge"):
            if ov.get("target_id"):
                refs.append(str(ov["target_id"]))
        elif otype == "callout":
            if ov.get("target_id") and not ov.get("box"):
                refs.append(str(ov["target_id"]))
        missing = [r for r in refs if r not in node_boxes]
        if missing:
            issues.append({
                "code": "L3_BROKEN_OVERLAY_REF",
                "severity": "error",
                "target": oid,
                "message": f"Overlay ({oid}/{otype}) が存在しないノード ID {missing} を参照しています。",
            })

    # L3_SPARSE_UNDERFILL (warning)
    metrics = layout_ir.get("metrics", {})
    for leaf in metrics.get("leaf_occupancies", []):
        occ = float(leaf["occupancy"])
        if occ < SPARSE_UNDERFILL_THRESHOLD:
            issues.append({
                "code": "L3_SPARSE_UNDERFILL",
                "severity": "warning",
                "target": leaf["id"],
                "message": f"枠 ({leaf['id']}/{leaf['type']}) の占有率が {occ*100:.1f}% とスカスカです（基準 {SPARSE_UNDERFILL_THRESHOLD*100:.0f}% 以上）。下段に具体タスク・定量補足・成果物帯を縦スタックで追加するか、行高/枠サイズを圧縮してください。",
            })
    overall_occ = float(metrics.get("overall_occupancy", 1.0))
    if overall_occ < SPARSE_UNDERFILL_THRESHOLD:
        issues.append({
            "code": "L3_SPARSE_UNDERFILL",
            "severity": "warning",
            "target": "BODY",
            "message": f"スライド全体のコンテンツ占有率が {overall_occ*100:.1f}% とスカスカです（基準 {SPARSE_UNDERFILL_THRESHOLD*100:.0f}% 以上）。",
        })

    return issues
