"""Layer 3: High-density 2-Pass Spatial Budget Constraint Solver + 4 Auto-Repair Strategies.

Implements:
  - All 10 primitives: Split, Sequence, Hierarchy, Matrix (tile rectangle grid, Shrink-to-Fit,
    colspan/rowspan, nested cell AST), Cycle, Card (sections + footer_bar), TimelineGrid, Tree,
    Chart (bar/stacked_bar/line/scatter_2x2), AssetSlot
  - All 5 overlays: focus_frame, return_arrow, side_arrow, callout, index_badge
  - Occupancy / font / nesting metrics
  - 4 auto-repair strategies: rebalance_ratios, cross_slide_zoom_extract, cross_slide_focus_step,
    cross_slide_carry_over

Pure deterministic Python — NO torch/transformers/sentence_transformers imports.
"""

from __future__ import annotations

import copy
import math
from typing import Any

from slide_logic.layer3_linter import lint_post_solve, lint_semantic_visual
from slide_logic.layer3_schema import (
    BODY_H,
    BODY_W,
    BODY_X,
    BODY_Y,
    CANVAS_H,
    CANVAS_W,
    HEADER_Y,
    LEAD_H,
    LEAD_Y,
    MATRIX_CELL_PAD_NEST_PX,
    MATRIX_COL_GAP_PX,
    MATRIX_HEADER_GAP_PX,
    MATRIX_MAX_ROW_H_PX,
    MATRIX_MIN_ROW_CAP_PX,
    MATRIX_ROW_GAP_PX,
    MATRIX_SHRINK_RATIO_CAP,
    TITLE_H,
    TYPO,
    circled_num,
    clamp_body_font_px,
    clamp_rect,
    count_tree_nodes,
    estimate_text_block_h,
    extract_cell_child_ast,
    is_ast_node,
    parse_aspect_ratio,
    rect_intersection_area,
    resolve_theme,
    text_width_px,
    walk_ast,
    wrap_text_lines,
)


def _matrix_cell_span(cell: Any) -> tuple[int, int]:
    if isinstance(cell, dict):
        cs = max(1, int(cell.get("colspan", 1) or 1))
        rs = max(1, int(cell.get("rowspan", 1) or 1))
        return cs, rs
    return 1, 1


def _matrix_cell_text(cell: Any) -> tuple[str, str | None, str, str | None]:
    if isinstance(cell, dict):
        if extract_cell_child_ast(cell) is not None and not cell.get("text") and not cell.get("mark"):
            return "", None, str(cell.get("emphasis", "none")), cell.get("badge")
        return (
            str(cell.get("text", "")),
            str(cell["mark"]) if cell.get("mark") is not None else None,
            str(cell.get("emphasis", "none")),
            str(cell["badge"]) if cell.get("badge") is not None else None,
        )
    return str(cell), None, "none", None


def _build_matrix_grid_map(rows: list[list[Any]], n_cols: int) -> tuple[list[dict[str, Any]], int]:
    """Normalize Matrix rows with colspan/rowspan into placed cell descriptors."""
    n_rows = len(rows)
    occupied: set[tuple[int, int]] = set()
    placed: list[dict[str, Any]] = []
    for ri in range(n_rows):
        row = rows[ri] if isinstance(rows[ri], list) else []
        ci = 0
        for raw_cell in row:
            while ci < n_cols and (ri, ci) in occupied:
                ci += 1
            if ci >= n_cols:
                break
            cs, rs = _matrix_cell_span(raw_cell)
            cs = min(cs, n_cols - ci)
            rs = min(rs, n_rows - ri)
            for dr in range(rs):
                for dc in range(cs):
                    occupied.add((ri + dr, ci + dc))
            placed.append({
                "r0": ri,
                "c0": ci,
                "rowspan": rs,
                "colspan": cs,
                "raw": raw_cell,
            })
            ci += cs
        # Fill any uncovered non-spanned trailing cells with blank tiles
        while ci < n_cols:
            if (ri, ci) not in occupied:
                occupied.add((ri, ci))
                placed.append({"r0": ri, "c0": ci, "rowspan": 1, "colspan": 1, "raw": ""})
            ci += 1
    return placed, n_rows


def _assign_timeline_tracks(bars: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Greedily pack overlapping Gantt bars onto sub-tracks inside a single lane."""
    sorted_bars = sorted(enumerate(bars), key=lambda kv: (int(kv[1].get("start_col", 0)), int(kv[1].get("end_col", 0))))
    track_ends: list[int] = []
    assigned: list[dict[str, Any]] = []
    for orig_i, b in sorted_bars:
        sc = max(0, int(b.get("start_col", 0)))
        ec = max(sc, int(b.get("end_col", sc)))
        track = -1
        for ti, tend in enumerate(track_ends):
            if sc > tend:
                track = ti
                track_ends[ti] = ec
                break
        if track < 0:
            track = len(track_ends)
            track_ends.append(ec)
        assigned.append({
            "orig_idx": orig_i,
            "start_col": sc,
            "end_col": ec,
            "text": str(b.get("text", "")),
            "emphasis": str(b.get("emphasis", "primary")),
            "track": track,
        })
    return assigned, max(1, len(track_ends))


class SpatialBudgetSolver:
    def __init__(self, slide: dict[str, Any], theme: dict[str, str] | None = None):
        self.slide = slide
        self.theme = resolve_theme(theme)
        self.node_boxes: dict[str, dict[str, float]] = {}
        self.text_boxes: list[dict[str, Any]] = []
        self.spatial_issues: list[dict[str, Any]] = []
        self.leaf_occupancies: list[dict[str, Any]] = []
        self.body_fonts_used: list[float] = []

    def _record_font(self, fpx: float) -> float:
        clamped = clamp_body_font_px(fpx)
        self.body_fonts_used.append(clamped)
        return clamped

    def _record_occupancy(self, nid: str, ntype: str, box: dict[str, float], used_area: float) -> float:
        box_area = max(1.0, float(box["w"]) * float(box["h"]))
        occ = max(0.0, min(1.0, float(used_area) / box_area))
        self.leaf_occupancies.append({
            "id": nid,
            "type": ntype,
            "box_area": round(box_area, 1),
            "used_area": round(min(box_area, used_area), 1),
            "occupancy": round(occ, 4),
        })
        return occ

    # -----------------------------------------------------------------------
    # Pass 1: Bottom-up minimum bounding measurement
    # -----------------------------------------------------------------------
    def measure_min(self, node: dict[str, Any]) -> dict[str, float]:
        ntype = node.get("type", "Card")
        if ntype == "Card":
            bullets = node.get("bullets", []) or []
            sections = node.get("sections", []) or []
            lead = node.get("lead", "")
            title = node.get("title", "")
            note = node.get("note", "")
            kpi = node.get("kpi")
            footer_bar = node.get("footer_bar")
            total_chars = (
                len(str(title))
                + len(str(lead))
                + sum(len(str(b)) for b in bullets)
                + sum(len(str(s.get("heading", ""))) + len(str(s.get("detail", ""))) for s in sections if isinstance(s, dict))
                + len(str(note))
                + (len(str(footer_bar.get("text", ""))) if isinstance(footer_bar, dict) else 0)
            )
            min_w = 140.0
            ref_w = 210.0
            f_min = TYPO["body_min_px"]
            h = 16.0
            if title:
                h += 18.0
            if kpi:
                h += 32.0
            if lead:
                lh, _ = estimate_text_block_h(lead, ref_w - 18, f_min + 0.4, 1.30)
                h += lh + 5.0
            for sec in sections:
                if not isinstance(sec, dict):
                    continue
                sh = 16.0 if sec.get("heading") or sec.get("metric") else 0.0
                dh, _ = estimate_text_block_h(str(sec.get("detail", "")), ref_w - 26, f_min, 1.30) if sec.get("detail") else (0.0, [])
                h += sh + dh + 11.0
            for b in bullets:
                bh, _ = estimate_text_block_h("・" + str(b), ref_w - 18, f_min, 1.32)
                h += bh + 3.0
            if note:
                nh, _ = estimate_text_block_h(str(note), ref_w - 18, f_min, 1.28)
                h += nh + 4.0
            if isinstance(footer_bar, dict):
                fh, _ = estimate_text_block_h(str(footer_bar.get("text", "")), ref_w - 40, f_min, 1.28)
                h += max(24.0, fh + 10.0) + 6.0
            weight = max(1.0, total_chars / 35.0 + len(bullets) * 0.30 + len(sections) * 0.55 + (0.7 if kpi else 0.0))
            return {"min_w": min_w, "min_h": max(64.0, h), "weight": weight}

        if ntype == "Matrix":
            cols = node.get("cols", []) or []
            rows = node.get("rows", []) or []
            n_cols = max(1, len(cols))
            is_eval = node.get("variant") == "eval_mark"
            col_gap = float(node.get("cell_gap_px", MATRIX_COL_GAP_PX))
            row_gap = float(node.get("cell_gap_px", MATRIX_ROW_GAP_PX))
            hdr_gap = float(node.get("header_gap_px", MATRIX_HEADER_GAP_PX))
            placed, n_rows = _build_matrix_grid_map(rows, n_cols)
            col_min_ws = [40.0 if is_eval else 48.0 for _ in range(n_cols)]
            for ci, c_title in enumerate(cols):
                col_min_ws[ci] = max(col_min_ws[ci], min(130.0, max(38.0, len(str(c_title)) * 5.2 + 12.0)))
            row_min_hs = [26.0 for _ in range(n_rows)]
            total_chars = 0
            for p in placed:
                raw = p["raw"]
                cs, rs = p["colspan"], p["rowspan"]
                sub_ast = extract_cell_child_ast(raw)
                if sub_ast is not None:
                    cm = self.measure_min(sub_ast)
                    per_c = (cm["min_w"] + 2.0 * MATRIX_CELL_PAD_NEST_PX) / cs
                    per_r = (cm["min_h"] + 2.0 * MATRIX_CELL_PAD_NEST_PX) / rs
                    for ci in range(p["c0"], p["c0"] + cs):
                        col_min_ws[ci] = max(col_min_ws[ci], per_c)
                    for ri in range(p["r0"], p["r0"] + rs):
                        row_min_hs[ri] = max(row_min_hs[ri], per_r)
                    total_chars += 24
                else:
                    txt, mark, _, _ = _matrix_cell_text(raw)
                    ml = len(txt) + (len(mark) if mark else 0)
                    total_chars += ml
                    if cs == 1:
                        est_w = 38.0 if (is_eval and ml <= 3) else min(124.0, max(48.0, ml * 4.6 + 10.0))
                        col_min_ws[p["c0"]] = max(col_min_ws[p["c0"]], est_w)
            min_w = sum(col_min_ws) + col_gap * max(0, n_cols - 1) + 4.0
            title_h = 22.0 if node.get("title") else 0.0
            footer_h = 18.0 if node.get("footer_note") else 0.0
            min_h = title_h + 24.0 + hdr_gap + sum(row_min_hs) + row_gap * max(0, n_rows - 1) + footer_h + 4.0
            return {"min_w": min_w, "min_h": min_h, "weight": max(1.6, n_cols * 0.7 + total_chars / 38.0)}

        if ntype == "Cycle":
            n = max(2, len(node.get("nodes", [])))
            return {"min_w": 175.0 + max(0, n - 3) * 14.0, "min_h": 175.0 + max(0, n - 3) * 14.0, "weight": max(1.3, 0.9 + n * 0.25)}

        if ntype == "Hierarchy":
            levels = node.get("levels", []) or []
            variant = node.get("variant", "pyramid")
            n_lv = max(1, len(levels))
            child_min_w, child_min_h, w_sum = 0.0, 0.0, 0.0
            for idx, lv in enumerate(levels):
                if is_ast_node(lv.get("body")):
                    cm = self.measure_min(lv["body"])
                    if variant in ("pyramid", "iceberg"):
                        top_f = 0.24 if idx == 0 else (idx + 0.45) / (n_lv + 0.45)
                        bot_f = (idx + 1.45) / (n_lv + 0.45)
                        frac_eff = top_f * 0.85 + bot_f * 0.15
                        child_min_w = max(child_min_w, (cm["min_w"] + 28.0) / max(0.28, frac_eff))
                    else:
                        child_min_w = max(child_min_w, cm["min_w"] + 24.0)
                    child_min_h += cm["min_h"] + 28.0
                    w_sum += cm["weight"]
                else:
                    child_min_h += 38.0
                    w_sum += 0.45
            return {"min_w": max(180.0, child_min_w), "min_h": max(140.0, child_min_h + 22.0), "weight": max(1.5, w_sum)}

        if ntype == "Sequence":
            slots = node.get("slots", []) or []
            gap = 10.0
            slot_ms = [self.measure_min(s["body"]) if is_ast_node(s.get("body")) else {"min_w": 140.0, "min_h": 110.0, "weight": 1.0} for s in slots]
            return {
                "min_w": sum(m["min_w"] for m in slot_ms) + gap * max(0, len(slots) - 1),
                "min_h": 44.0 + 8.0 + max((m["min_h"] for m in slot_ms), default=110.0) + 6.0,
                "weight": max(1.0, sum(m["weight"] for m in slot_ms)),
            }

        if ntype == "TimelineGrid":
            periods = node.get("periods", []) or []
            lanes = node.get("lanes", []) or []
            n_p = max(1, len(periods))
            min_w = 110.0 + n_p * 56.0
            lane_h_sum = 0.0
            for lane in lanes:
                _, tracks = _assign_timeline_tracks(lane.get("bars", []) or [])
                lane_h_sum += max(42.0, tracks * 26.0 + 18.0)
            title_h = 22.0 if node.get("title") else 0.0
            min_h = title_h + 28.0 + lane_h_sum + MATRIX_ROW_GAP_PX * max(0, len(lanes))
            return {"min_w": min_w, "min_h": max(120.0, min_h), "weight": max(2.0, n_p * 0.45 + len(lanes) * 0.8)}

        if ntype == "Tree":
            root = node.get("root") or {}
            orient = node.get("orientation", "top_down")
            total_n = max(1, count_tree_nodes(root))
            if orient == "left_right":
                return {"min_w": 360.0, "min_h": max(140.0, min(520.0, total_n * 42.0)), "weight": max(1.8, total_n * 0.45)}
            return {"min_w": max(260.0, min(900.0, total_n * 72.0)), "min_h": 170.0, "weight": max(1.8, total_n * 0.45)}

        if ntype == "Chart":
            return {"min_w": 220.0, "min_h": 150.0, "weight": 2.2}

        if ntype == "AssetSlot":
            return {"min_w": 160.0, "min_h": 120.0, "weight": 1.6}

        if ntype == "Split":
            direction = node.get("direction", "horizontal")
            children = node.get("children", []) or []
            conn = node.get("connector", "none")
            gap = 28.0 if conn in ("triangle", "arrow") else 12.0
            cms = [self.measure_min(c) for c in children if isinstance(c, dict)]
            if not cms:
                return {"min_w": 120.0, "min_h": 80.0, "weight": 1.0}
            if direction == "horizontal":
                return {
                    "min_w": sum(m["min_w"] for m in cms) + gap * max(0, len(cms) - 1),
                    "min_h": max(m["min_h"] for m in cms),
                    "weight": sum(m["weight"] for m in cms),
                }
            return {
                "min_w": max(m["min_w"] for m in cms),
                "min_h": sum(m["min_h"] for m in cms) + gap * max(0, len(cms) - 1),
                "weight": sum(m["weight"] for m in cms),
            }

        return {"min_w": 140.0, "min_h": 80.0, "weight": 1.0}

    @staticmethod
    def allocate_1d(
        total: float,
        mins: list[float],
        weights: list[float],
        fixed_ratios: list[float] | None = None,
    ) -> tuple[list[float], bool]:
        n = len(mins)
        if n == 0:
            return [], False
        if fixed_ratios and len(fixed_ratios) == n:
            s = sum(float(r) for r in fixed_ratios) or 1.0
            alloc = [total * (float(r) / s) for r in fixed_ratios]
            return alloc, any(a + 0.5 < m for a, m in zip(alloc, mins))
        sum_min = sum(mins)
        if sum_min > total + 0.5:
            scale = total / max(sum_min, 1e-6)
            return [m * scale for m in mins], True
        extra = total - sum_min
        w_sum = sum(weights) or 1.0
        return [m + extra * (w / w_sum) for m, w in zip(mins, weights)], False

    # -----------------------------------------------------------------------
    # Pass 2: Top-down allocation & IR generation
    # -----------------------------------------------------------------------
    def solve(self) -> dict[str, Any]:
        overlays = self.slide.get("overlays", []) or []
        has_return_arrow = any(ov.get("type") == "return_arrow" for ov in overlays)
        left_gutter = 38.0 if any(ov.get("type") == "side_arrow" and ov.get("side") == "left" for ov in overlays) else 0.0
        right_gutter = 38.0 if any(ov.get("type") == "side_arrow" and ov.get("side") == "right" for ov in overlays) else 0.0
        bottom_gutter = 34.0 if has_return_arrow else 0.0
        top_gutter = 14.0 if any(ov.get("type") == "focus_frame" for ov in overlays) else 0.0
        body_rect = clamp_rect({
            "x": BODY_X + left_gutter,
            "y": BODY_Y + top_gutter,
            "w": BODY_W - left_gutter - right_gutter,
            "h": BODY_H - bottom_gutter - top_gutter,
        })
        root_ir = self._layout_node(self.slide["body"], body_rect)
        resolved_overlays = self._layout_overlays(overlays, body_rect)

        for ov in resolved_overlays:
            if ov["type"] == "callout" and ov.get("box"):
                for tb in self.text_boxes:
                    if tb.get("owner_id") == ov.get("id"):
                        continue
                    inter = rect_intersection_area(ov["box"], tb["box"])
                    tb_area = max(1.0, tb["box"]["w"] * tb["box"]["h"])
                    if inter / tb_area > 0.12:
                        self.spatial_issues.append({
                            "code": "L3_OVERLAY_OCCLUSION",
                            "severity": "error",
                            "target": ov.get("id"),
                            "message": f"注釈枠 ({ov.get('id')}) が下層テキストを {inter / tb_area * 100:.0f}% 隠しています。",
                        })

        max_depth = max((d for _, d in walk_ast(self.slide["body"])), default=0)
        leaf_occs = [x["occupancy"] for x in self.leaf_occupancies]
        avg_occ = round(sum(leaf_occs) / len(leaf_occs), 4) if leaf_occs else 1.0
        min_occ = round(min(leaf_occs), 4) if leaf_occs else 1.0
        total_used = sum(x["used_area"] for x in self.leaf_occupancies) + getattr(self, "hierarchy_non_body_used", 0.0)
        overall_occ = round(min(1.0, total_used / max(1.0, body_rect["w"] * body_rect["h"])), 4)
        min_fpx = round(min(self.body_fonts_used), 2) if self.body_fonts_used else TYPO["body_default_px"]
        max_fpx = round(max(self.body_fonts_used), 2) if self.body_fonts_used else TYPO["body_default_px"]

        title_lines = wrap_text_lines(self.slide.get("title", ""), BODY_W - 10.0, TYPO["title_px"])
        lead_lines = wrap_text_lines(self.slide.get("lead_message", ""), BODY_W - 24.0, TYPO["lead_px"])

        return {
            "slide_id": self.slide.get("id", "slide"),
            "canvas": {"w": CANVAS_W, "h": CANVAS_H},
            "theme": dict(self.theme),
            "header": {
                "title": self.slide.get("title", ""),
                "title_box": {"x": BODY_X, "y": HEADER_Y, "w": BODY_W, "h": TITLE_H},
                "title_lines": title_lines[:1] if title_lines else [],
                "lead": self.slide.get("lead_message", ""),
                "lead_box": {"x": BODY_X, "y": LEAD_Y, "w": BODY_W, "h": LEAD_H},
                "lead_lines": lead_lines[:2],
            },
            "body_rect": body_rect,
            "root": root_ir,
            "overlays": resolved_overlays,
            "node_boxes": self.node_boxes,
            "spatial_issues": self.spatial_issues,
            "text_box_count": len(self.text_boxes),
            "metrics": {
                "min_body_font_px": min_fpx,
                "max_body_font_px": max_fpx,
                "avg_occupancy": avg_occ,
                "min_occupancy": min_occ,
                "overall_occupancy": overall_occ,
                "nesting_depth": max_depth,
                "leaf_occupancies": self.leaf_occupancies,
            },
        }

    def _register_box(self, nid: str | None, box: dict[str, float]) -> None:
        if nid:
            self.node_boxes[nid] = dict(box)

    def _register_text(self, owner_id: str, box: dict[str, float]) -> None:
        self.text_boxes.append({"owner_id": owner_id, "box": dict(box)})

    def _layout_node(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        rect = clamp_rect(rect)
        nid = str(node.get("id", "anon"))
        ntype = node.get("type", "Card")
        self._register_box(nid, rect)
        method = getattr(self, f"_layout_{ntype.lower()}", None)
        if method is None:
            return self._layout_card({"id": nid, "type": "Card", "title": str(ntype), "bullets": ["未対応ノード"]}, rect)
        return method(node, rect)

    # --- 1. Card (with sections[] and footer_bar) ---
    def _layout_card(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "card"))
        pad_x, pad_y = 10.0, 8.0
        inner_w = max(40.0, rect["w"] - 2.0 * pad_x)
        inner_h = max(30.0, rect["h"] - 2.0 * pad_y)
        req_font = clamp_body_font_px(float(node.get("font_px", TYPO["body_default_px"])))
        footer_bar = node.get("footer_bar") if isinstance(node.get("footer_bar"), dict) else None

        chosen_font = TYPO["body_min_px"]
        best_packed: dict[str, Any] | None = None
        overflow = True
        candidates = [f for f in [req_font, 11.2, 10.6, 10.2, 9.8, 9.4, 9.0, TYPO["body_min_px"]] if f <= req_font + 0.01]
        if not candidates:
            candidates = [TYPO["body_min_px"]]

        for fpx in candidates:
            cur_y = 0.0
            title_lines: list[str] = []
            title_font = clamp_body_font_px(fpx + 0.8)
            title_h = 0.0
            if node.get("title"):
                badge_w = (text_width_px(str(node["badge"]), 9.0) + 18.0) if node.get("badge") else 0.0
                t_avail = max(56.0, inner_w - badge_w)
                title_h, title_lines = estimate_text_block_h(str(node["title"]), t_avail, title_font, 1.28)
                cur_y += title_h + 6.0

            kpi_block = None
            if node.get("kpi"):
                kpi_block = {"y_off": cur_y, "h": 32.0, "kpi": str(node["kpi"]), "font_px": clamp_body_font_px(12.0)}
                cur_y += 37.0

            lead_lines: list[str] = []
            lead_y = cur_y
            lead_font = clamp_body_font_px(fpx + 0.3)
            if node.get("lead"):
                lh, lead_lines = estimate_text_block_h(str(node["lead"]), inner_w, lead_font, 1.32)
                cur_y += lh + 6.0

            section_blocks: list[dict[str, Any]] = []
            for sec in node.get("sections", []) or []:
                if not isinstance(sec, dict):
                    continue
                heading = str(sec.get("heading", ""))
                detail = str(sec.get("detail", ""))
                metric = str(sec.get("metric", "")) if sec.get("metric") is not None and str(sec.get("metric", "")) else None
                s_emph = str(sec.get("emphasis", "none"))
                sh_font = clamp_body_font_px(fpx + 0.2)
                sd_font = clamp_body_font_px(max(TYPO["body_min_px"], fpx - 0.3))
                sec_pad = 6.0
                s_inner_w = max(36.0, inner_w - 2.0 * sec_pad - 4.0)
                metric_w = (text_width_px(metric, clamp_body_font_px(9.0)) + 14.0) if metric else 0.0
                h_lines = wrap_text_lines(heading, max(36.0, s_inner_w - metric_w), sh_font) if heading else []
                hh = len(h_lines) * sh_font * 1.26 if h_lines else (14.0 if metric else 0.0)
                dh, d_lines = estimate_text_block_h(detail, s_inner_w, sd_font, 1.30) if detail else (0.0, [])
                blk_h = sec_pad * 2.0 + hh + (3.0 if (hh and dh) else 0.0) + dh
                section_blocks.append({
                    "y_off": cur_y,
                    "h": blk_h,
                    "heading_lines": h_lines,
                    "heading_h": hh,
                    "heading_font_px": sh_font,
                    "detail_lines": d_lines,
                    "detail_font_px": sd_font,
                    "metric": metric,
                    "emphasis": s_emph,
                    "pad": sec_pad,
                })
                cur_y += blk_h + 6.0

            bullet_blocks: list[dict[str, Any]] = []
            for b in node.get("bullets", []) or []:
                bh, bl = estimate_text_block_h("・" + str(b), inner_w, fpx, TYPO["line_height"])
                bullet_blocks.append({"y_off": cur_y, "h": bh, "lines": bl})
                cur_y += bh + 4.0

            note_lines: list[str] = []
            note_y = cur_y
            note_font = clamp_body_font_px(max(TYPO["body_min_px"], fpx - 0.8))
            if node.get("note"):
                nh, note_lines = estimate_text_block_h(str(node["note"]), inner_w, note_font, 1.28)
                cur_y += nh + 4.0

            footer_block = None
            footer_reserve = 0.0
            if footer_bar:
                lbl = str(footer_bar.get("label", ""))
                ftxt = str(footer_bar.get("text", ""))
                ffont = clamp_body_font_px(max(TYPO["body_min_px"], fpx - 0.3))
                lbl_w = (text_width_px(lbl, ffont) + 16.0) if lbl else 0.0
                fh, f_lines = estimate_text_block_h(ftxt, max(36.0, inner_w - lbl_w - 14.0), ffont, 1.28)
                f_h = max(24.0, fh + 10.0)
                footer_reserve = f_h + 6.0
                footer_block = {
                    "h": f_h,
                    "y_off": max(cur_y + 4.0, inner_h - f_h),
                    "label": lbl,
                    "label_w": lbl_w,
                    "lines": f_lines,
                    "font_px": ffont,
                    "emphasis": str(footer_bar.get("emphasis", node.get("emphasis", "primary"))),
                }

            total_needed = cur_y + footer_reserve
            best_packed = {
                "font_px": fpx,
                "title_font_px": title_font,
                "title_h": title_h,
                "lead_font_px": lead_font,
                "lead_y": lead_y,
                "note_font_px": note_font,
                "used_h": total_needed,
                "content_h": cur_y,
                "title_lines": title_lines,
                "kpi_block": kpi_block,
                "lead_lines": lead_lines,
                "section_blocks": section_blocks,
                "bullet_blocks": bullet_blocks,
                "note_lines": note_lines,
                "note_y": note_y,
                "footer_block": footer_block,
            }
            chosen_font = fpx
            if total_needed <= inner_h + 1.0:
                overflow = False
                break

        assert best_packed is not None
        self._record_font(best_packed["font_px"])
        if best_packed["title_lines"]:
            self._record_font(best_packed["title_font_px"])
        if best_packed["kpi_block"]:
            self._record_font(best_packed["kpi_block"]["font_px"])
        if best_packed["lead_lines"]:
            self._record_font(best_packed["lead_font_px"])
        for sb in best_packed["section_blocks"]:
            self._record_font(sb["heading_font_px"])
            self._record_font(sb["detail_font_px"])
        if best_packed["note_lines"]:
            self._record_font(best_packed["note_font_px"])
        if best_packed["footer_block"]:
            self._record_font(best_packed["footer_block"]["font_px"])

        if overflow:
            self.spatial_issues.append({
                "code": "L3_CARD_HEIGHT_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"カード ({nid}) が最小フォント {chosen_font:.1f}px でも高さ不足です。",
            })

        # Compute realistic content occupancy inside card
        used_h = min(inner_h, best_packed["used_h"])
        used_area = (inner_w + 8.0) * (used_h + 6.0)
        # If card has structured sections or footer_bar spanning full width, count their painted area generously
        if best_packed["section_blocks"] or best_packed["footer_block"]:
            fill_factor = 1.0
        elif best_packed["kpi_block"]:
            fill_factor = 0.92
        else:
            fill_factor = 0.85
        occ = self._record_occupancy(nid, "Card", rect, used_area * fill_factor)

        self._register_text(nid, {"x": rect["x"] + pad_x, "y": rect["y"] + pad_y, "w": inner_w, "h": used_h})
        return {
            "id": nid,
            "type": "Card",
            "box": rect,
            "emphasis": node.get("emphasis", "none"),
            "badge": node.get("badge"),
            "packed": best_packed,
            "pad_x": pad_x,
            "pad_y": pad_y,
            "occupancy": occ,
        }

    # --- 2. Matrix (Tile Rectangle Grid + Shrink-to-Fit + colspan/rowspan + Nested Cell AST) ---
    def _layout_matrix(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "matrix"))
        cols = list(node.get("cols", []) or [])
        rows = list(node.get("rows", []) or [])
        n_cols = max(1, len(cols))
        is_eval = node.get("variant") == "eval_mark"
        col_gap = float(node.get("cell_gap_px", MATRIX_COL_GAP_PX))
        row_gap = float(node.get("cell_gap_px", MATRIX_ROW_GAP_PX))
        hdr_gap = float(node.get("header_gap_px", MATRIX_HEADER_GAP_PX))
        max_row_h_cfg = float(node.get("max_row_h_px", MATRIX_MAX_ROW_H_PX))

        title = node.get("title")
        title_h = 22.0 if title else 0.0
        footer_note = node.get("footer_note")
        footer_note_h = 18.0 if footer_note else 0.0

        tbl_x = rect["x"]
        tbl_y = rect["y"] + title_h
        tbl_w = rect["w"]
        avail_tbl_h = max(40.0, rect["h"] - title_h - footer_note_h)

        placed, n_rows = _build_matrix_grid_map(rows, n_cols)

        # Compute column minimums and weights (accounting for nested child ASTs)
        col_mins = [36.0 if is_eval else 46.0 for _ in range(n_cols)]
        col_weights = [0.35 if is_eval else 0.85 for _ in range(n_cols)]
        for ci in range(n_cols):
            clen = len(str(cols[ci])) if ci < len(cols) else 2
            col_mins[ci] = max(col_mins[ci], min(100.0, max(36.0, clen * 4.8 + 10.0)))
            col_weights[ci] = max(col_weights[ci], clen / 8.0)

        for p in placed:
            raw = p["raw"]
            cs = p["colspan"]
            sub_ast = extract_cell_child_ast(raw)
            if sub_ast is not None:
                cm = self.measure_min(sub_ast)
                per_c = (cm["min_w"] + 2.0 * MATRIX_CELL_PAD_NEST_PX) / cs
                for ci in range(p["c0"], p["c0"] + cs):
                    col_mins[ci] = max(col_mins[ci], per_c)
                    col_weights[ci] = max(col_weights[ci], cm["weight"] / cs)
            else:
                txt, mark, _, _ = _matrix_cell_text(raw)
                ml = len(txt) + (len(mark) if mark else 0)
                if cs == 1:
                    ci = p["c0"]
                    if not (is_eval and ml <= 3):
                        col_mins[ci] = max(col_mins[ci], min(104.0, max(44.0, ml * 4.2 + 10.0)))
                        col_weights[ci] = max(col_weights[ci], max(0.8, ml / 10.0))

        avail_col_w = max(20.0, tbl_w - col_gap * max(0, n_cols - 1))
        fixed_r = node.get("col_ratios") if isinstance(node.get("col_ratios"), list) else None
        col_ws, col_under = self.allocate_1d(avail_col_w, col_mins, col_weights, fixed_ratios=fixed_r)
        if col_under:
            self.spatial_issues.append({
                "code": "L3_MATRIX_WIDTH_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"マトリクス ({nid}: {n_cols}列) の幅が不足しています。",
            })

        # Compute column x offsets (with gutters)
        col_xs: list[float] = []
        cx = tbl_x
        for cw in col_ws:
            col_xs.append(cx)
            cx += cw + col_gap

        def span_w(c0: int, cs: int) -> float:
            return sum(col_ws[c0 : c0 + cs]) + col_gap * max(0, cs - 1)

        req_font = clamp_body_font_px(float(node.get("font_px", TYPO["table_default_px"])))
        hdr_font = clamp_body_font_px(min(11.0, req_font + 0.3))
        hdr_h = 26.0
        for ci, c_title in enumerate(cols):
            ch, _ = estimate_text_block_h(str(c_title), max(24.0, col_ws[ci] - 10.0), hdr_font, 1.24)
            hdr_h = max(hdr_h, ch + 8.0)

        avail_rows_h = max(20.0, avail_tbl_h - hdr_h - hdr_gap - row_gap * max(0, n_rows - 1))

        font_cands = [f for f in [req_font, 10.0, 9.5, 9.0, TYPO["table_min_px"]] if f <= req_font + 0.01] or [TYPO["table_min_px"]]
        chosen_font = TYPO["table_min_px"]
        overflow_h = True
        best_row_hs: list[float] = [30.0] * n_rows
        best_parsed_cells: list[dict[str, Any]] = []

        for fpx in font_cands:
            row_reqs = [26.0 for _ in range(n_rows)]
            row_has_nest = [False for _ in range(n_rows)]
            row_nest_min_h = [0.0 for _ in range(n_rows)]
            parsed_cells: list[dict[str, Any]] = []

            for p in placed:
                raw = p["raw"]
                r0, c0, rs, cs = p["r0"], p["c0"], p["rowspan"], p["colspan"]
                sw = span_w(c0, cs)
                sub_ast = extract_cell_child_ast(raw)
                if sub_ast is not None:
                    cm = self.measure_min(sub_ast)
                    need_h = cm["min_h"] + 2.0 * MATRIX_CELL_PAD_NEST_PX
                    per_r = (need_h - row_gap * max(0, rs - 1)) / rs
                    for ri in range(r0, r0 + rs):
                        row_reqs[ri] = max(row_reqs[ri], per_r)
                        row_has_nest[ri] = True
                        row_nest_min_h[ri] = max(row_nest_min_h[ri], per_r)
                    parsed_cells.append({
                        **p,
                        "is_nested": True,
                        "child_ast": sub_ast,
                        "text": "",
                        "mark": None,
                        "emphasis": str(raw.get("emphasis", "none")) if isinstance(raw, dict) else "none",
                        "badge": raw.get("badge") if isinstance(raw, dict) else None,
                        "lines": [],
                    })
                else:
                    txt, mark, emph, badge = _matrix_cell_text(raw)
                    cw_inner = max(20.0, sw - 12.0)
                    if mark and not txt:
                        lines, ch = [mark], 22.0
                    else:
                        display = (f"{mark} " if mark else "") + txt
                        ch, lines = estimate_text_block_h(display, cw_inner, fpx, 1.28)
                        ch += 10.0
                    per_r = (ch - row_gap * max(0, rs - 1)) / rs
                    for ri in range(r0, r0 + rs):
                        row_reqs[ri] = max(row_reqs[ri], per_r)
                    parsed_cells.append({
                        **p,
                        "is_nested": False,
                        "child_ast": None,
                        "text": txt,
                        "mark": mark,
                        "emphasis": emph,
                        "badge": badge,
                        "lines": lines,
                    })

            total_req_h = sum(row_reqs)
            chosen_font = fpx
            if total_req_h <= avail_rows_h + 1.0:
                # Shrink-to-Fit row height cap (forbid full vertical stretch)
                extra_per_row = (avail_rows_h - total_req_h) / max(1, n_rows)
                row_hs = []
                for ri, req_h in enumerate(row_reqs):
                    if row_has_nest[ri]:
                        cap_h = max(req_h * MATRIX_SHRINK_RATIO_CAP, row_nest_min_h[ri] + 16.0)
                    else:
                        cap_h = min(max(req_h * MATRIX_SHRINK_RATIO_CAP, MATRIX_MIN_ROW_CAP_PX), max_row_h_cfg)
                    row_hs.append(min(req_h + extra_per_row, cap_h))
                overflow_h = False
            else:
                scale = avail_rows_h / max(1.0, total_req_h)
                row_hs = [rh * scale for rh in row_reqs]
                overflow_h = True

            best_row_hs = row_hs
            best_parsed_cells = parsed_cells
            if not overflow_h:
                break

        self._record_font(chosen_font)
        self._record_font(hdr_font)
        if overflow_h:
            self.spatial_issues.append({
                "code": "L3_MATRIX_HEIGHT_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"マトリクス ({nid}) が縦に収まりません。",
            })

        # Compute row y offsets (with gutters)
        row_ys: list[float] = []
        ry = tbl_y + hdr_h + hdr_gap
        for rh in best_row_hs:
            row_ys.append(ry)
            ry += rh + row_gap
        actual_tbl_h = (ry - row_gap - tbl_y) if best_row_hs else hdr_h

        def span_h(r0: int, rs: int) -> float:
            return sum(best_row_hs[r0 : r0 + rs]) + row_gap * max(0, rs - 1)

        # Register column & row bounding boxes
        col_emphasis = list(node.get("col_emphasis", ["none"] * n_cols))
        while len(col_emphasis) < n_cols:
            col_emphasis.append("none")
        headers_ir: list[dict[str, Any]] = []
        for ci in range(n_cols):
            hbox = {"x": col_xs[ci], "y": tbl_y, "w": col_ws[ci], "h": hdr_h}
            self._register_box(f"{nid}.c{ci}", hbox)
            headers_ir.append({
                "id": f"{nid}.c{ci}",
                "text": str(cols[ci]) if ci < len(cols) else "",
                "lines": wrap_text_lines(str(cols[ci]) if ci < len(cols) else "", max(20.0, col_ws[ci] - 10.0), hdr_font),
                "box": hbox,
                "col_idx": ci,
                "emphasis": col_emphasis[ci],
            })

        for ri in range(n_rows):
            rbox = {"x": tbl_x, "y": row_ys[ri], "w": tbl_w, "h": best_row_hs[ri]}
            self._register_box(f"{nid}.r{ri}", rbox)

        # Build tile cells (including nested AST layout!)
        cells_ir: list[dict[str, Any]] = []
        rows_grouped: list[list[dict[str, Any]]] = [[] for _ in range(n_rows)]
        for pc in best_parsed_cells:
            r0, c0, rs, cs = pc["r0"], pc["c0"], pc["rowspan"], pc["colspan"]
            cbox = {"x": col_xs[c0], "y": row_ys[r0], "w": span_w(c0, cs), "h": span_h(r0, rs)}
            cid = f"{nid}.r{r0}.c{c0}"
            self._register_box(cid, cbox)
            child_ir = None
            if pc["is_nested"] and pc["child_ast"] is not None:
                pad = MATRIX_CELL_PAD_NEST_PX
                inner_rect = {
                    "x": cbox["x"] + pad,
                    "y": cbox["y"] + pad,
                    "w": max(20.0, cbox["w"] - 2.0 * pad),
                    "h": max(20.0, cbox["h"] - 2.0 * pad),
                }
                child_ir = self._layout_node(pc["child_ast"], inner_rect)
            cell_ir = {
                "id": cid,
                "r0": r0,
                "c0": c0,
                "rowspan": rs,
                "colspan": cs,
                "text": pc["text"],
                "mark": pc["mark"],
                "badge": pc["badge"],
                "emphasis": pc["emphasis"] if pc["emphasis"] != "none" else col_emphasis[c0],
                "col_emphasis": col_emphasis[c0],
                "lines": pc["lines"],
                "box": cbox,
                "child_ir": child_ir,
            }
            cells_ir.append(cell_ir)
            rows_grouped[r0].append(cell_ir)

        rows_ir = [
            {"id": f"{nid}.r{ri}", "box": self.node_boxes[f"{nid}.r{ri}"], "cells": rows_grouped[ri]}
            for ri in range(n_rows)
        ]

        footer_note_ir = None
        if footer_note:
            fn_font = clamp_body_font_px(TYPO["note_px"])
            self._record_font(fn_font)
            footer_note_ir = {
                "text": str(footer_note),
                "font_px": fn_font,
                "box": {"x": tbl_x, "y": tbl_y + actual_tbl_h + 6.0, "w": tbl_w, "h": footer_note_h},
            }

        used_area = tbl_w * (title_h + actual_tbl_h + footer_note_h)
        occ = self._record_occupancy(nid, "Matrix", rect, used_area)
        self._register_text(nid, {"x": tbl_x, "y": tbl_y, "w": tbl_w, "h": actual_tbl_h})

        return {
            "id": nid,
            "type": "Matrix",
            "variant": node.get("variant", "text_table"),
            "title": title,
            "box": rect,
            "table_box": {"x": tbl_x, "y": tbl_y, "w": tbl_w, "h": actual_tbl_h},
            "cols": cols,
            "col_xs": col_xs,
            "col_ws": col_ws,
            "col_emphasis": col_emphasis,
            "col_gap_px": col_gap,
            "row_gap_px": row_gap,
            "header_gap_px": hdr_gap,
            "header_h": hdr_h,
            "header_font_px": hdr_font,
            "headers": headers_ir,
            "row_ys": row_ys,
            "row_hs": best_row_hs,
            "font_px": chosen_font,
            "cells": cells_ir,
            "rows": rows_ir,
            "footer_note": footer_note_ir,
            "emphasis": node.get("emphasis", "none"),
            "occupancy": occ,
        }

    # --- 3. Cycle ---
    def _layout_cycle(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "cycle"))
        nodes = node.get("nodes", []) or []
        n = max(2, len(nodes))
        cx = rect["x"] + rect["w"] / 2.0
        cy = rect["y"] + rect["h"] / 2.0
        node_w = min(116.0, max(66.0, rect["w"] * 0.35))
        node_h = min(46.0, max(32.0, rect["h"] * 0.16))
        rx = max(36.0, (rect["w"] - node_w) / 2.0 - 10.0)
        ry = min(max(36.0, (rect["h"] - node_h) / 2.0 - 20.0), max(rx * 1.35, 85.0))
        if rect["w"] < 155.0 or rect["h"] < 150.0:
            self.spatial_issues.append({
                "code": "L3_CYCLE_TOO_SMALL",
                "severity": "error",
                "target": nid,
                "message": f"循環図 ({nid}) が最小可読サイズ未満です。",
            })
        fpx = self._record_font(min(10.5, max(TYPO["body_min_px"], node_w / 9.4)))
        placed = []
        for i, item in enumerate(nodes):
            ang = -math.pi / 2.0 + (2.0 * math.pi * i) / n
            nbox = {
                "x": cx + rx * math.cos(ang) - node_w / 2.0,
                "y": cy + ry * math.sin(ang) - node_h / 2.0,
                "w": node_w,
                "h": node_h,
            }
            lbl = item["label"] if isinstance(item, dict) else str(item)
            sub_id = str(item.get("id", f"{nid}.n{i}")) if isinstance(item, dict) else f"{nid}.n{i}"
            self._register_box(sub_id, nbox)
            self._register_text(sub_id, nbox)
            placed.append({
                "id": sub_id,
                "idx": i,
                "label": lbl,
                "sub": str(item.get("sub", "")) if isinstance(item, dict) else "",
                "emphasis": str(item.get("emphasis", "none")) if isinstance(item, dict) else "none",
                "angle": ang,
                "box": nbox,
                "lines": wrap_text_lines(f"{i+1}. {lbl}", node_w - 8.0, fpx),
                "font_px": fpx,
            })
        # Visual bounding ellipse + nodes area
        ellipse_area = math.pi * (rx + node_w / 2.0) * (ry + node_h / 2.0)
        occ = self._record_occupancy(nid, "Cycle", rect, ellipse_area * 0.72)
        return {
            "id": nid,
            "type": "Cycle",
            "box": rect,
            "center": {"x": cx, "y": cy},
            "rx": rx,
            "ry": ry,
            "directed": node.get("directed", True),
            "center_label": str(node.get("center_label", "")),
            "nodes": placed,
            "emphasis": node.get("emphasis", "none"),
            "occupancy": occ,
        }

    # --- 4. Hierarchy ---
    def _layout_hierarchy(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "hierarchy"))
        variant = str(node.get("variant", "pyramid"))
        levels = node.get("levels", []) or []
        n_lv = max(1, len(levels))
        title = node.get("title")
        title_h = 22.0 if title else 0.0
        gap = 6.0
        area_y = rect["y"] + title_h
        area_h = max(60.0, rect["h"] - title_h - gap * max(0, n_lv - 1))

        lv_mins, lv_weights = [], []
        for lv in levels:
            if is_ast_node(lv.get("body")):
                cm = self.measure_min(lv["body"])
                lv_mins.append(max(64.0, cm["min_h"] + 26.0))
                lv_weights.append(max(2.0, cm["weight"] * 1.4))
            else:
                lv_mins.append(36.0)
                lv_weights.append(0.75)
        lv_hs, h_under = self.allocate_1d(area_h, lv_mins, lv_weights)
        if h_under:
            self.spatial_issues.append({
                "code": "L3_HIERARCHY_HEIGHT_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"階層図 ({nid}) の縦空間が不足しています。",
            })

        lbl_font = self._record_font(10.5)
        sub_font = self._record_font(9.2)
        levels_ir, cur_y = [], area_y
        for idx, (lv, lh) in enumerate(zip(levels, lv_hs)):
            lv_id = str(lv.get("id", f"{nid}.l{idx}"))
            if variant in ("pyramid", "iceberg"):
                top_f = 0.24 if idx == 0 else (idx + 0.45) / (n_lv + 0.45)
                bot_f = (idx + 1.45) / (n_lv + 0.45)
                w_top = rect["w"] * top_f
                w_bot = rect["w"] * bot_f
                cx = rect["x"] + rect["w"] / 2.0
                poly = [
                    (cx - w_top / 2.0, cur_y),
                    (cx + w_top / 2.0, cur_y),
                    (cx + w_bot / 2.0, cur_y + lh),
                    (cx - w_bot / 2.0, cur_y + lh),
                ]
                t_at_body = min(0.85, 22.0 / max(24.0, lh)) if is_ast_node(lv.get("body")) else 0.5
                inner_w = max(50.0, (w_top + (w_bot - w_top) * t_at_body) - 18.0)
                lv_box = {"x": cx - inner_w / 2.0, "y": cur_y, "w": inner_w, "h": lh}
                top_ratio = top_f / max(1e-6, bot_f)
                outer_box = {"x": cx - w_bot / 2.0, "y": cur_y, "w": w_bot, "h": lh}
            else:
                poly = None
                top_ratio = 1.0
                lv_box = {"x": rect["x"], "y": cur_y, "w": rect["w"], "h": lh}
                outer_box = dict(lv_box)
            self._register_box(lv_id, outer_box if variant in ("pyramid", "iceberg") else lv_box)
            child_ir = None
            lbl_lines = wrap_text_lines(str(lv.get("label", "")), max(44.0, lv_box["w"] - 12.0), lbl_font)
            sub_lines = wrap_text_lines(str(lv.get("sublabel", "")), max(44.0, lv_box["w"] - 12.0), sub_font) if lv.get("sublabel") else []
            self._register_text(lv_id, {"x": lv_box["x"] + 4.0, "y": lv_box["y"] + 2.0, "w": lv_box["w"] - 8.0, "h": min(lh, 20.0 if is_ast_node(lv.get("body")) else lh)})
            if is_ast_node(lv.get("body")):
                cm = self.measure_min(lv["body"])
                body_w_avail = lv_box["w"] - 8.0
                if variant in ("pyramid", "iceberg") and cm["min_w"] > body_w_avail + 2.0:
                    self.spatial_issues.append({
                        "code": "L3_PYRAMID_NEST_OVERFLOW",
                        "severity": "error",
                        "target": lv_id,
                        "message": f"ピラミッド第{idx+1}段 ({lv_id}) に子図が収まりません（必要幅 {cm['min_w']:.0f}px > 有効幅 {body_w_avail:.0f}px）。",
                    })
                child_ir = self._layout_node(lv["body"], {
                    "x": lv_box["x"] + 4.0,
                    "y": lv_box["y"] + 22.0,
                    "w": max(40.0, body_w_avail),
                    "h": max(30.0, lh - 28.0),
                })
            levels_ir.append({
                "id": lv_id,
                "idx": idx,
                "label": str(lv.get("label", "")),
                "sublabel": str(lv.get("sublabel", "")),
                "lbl_lines": lbl_lines,
                "sub_lines": sub_lines,
                "lbl_font_px": lbl_font,
                "sub_font_px": sub_font,
                "emphasis": str(lv.get("emphasis", "none")),
                "box": lv_box,
                "outer_box": outer_box,
                "poly": poly,
                "top_ratio": round(top_ratio, 4),
                "body": child_ir,
            })
            cur_y += lh + gap

        w_after = node.get("waterline_after")
        waterline_y = (
            levels_ir[w_after]["outer_box"]["y"] + levels_ir[w_after]["outer_box"]["h"] + gap / 2.0
            if (w_after is not None and 0 <= w_after < len(levels_ir) - 1)
            else None
        )
        # Record overall Hierarchy occupancy (levels area including non-body levels)
        hier_used = 0.0
        for lv_ir in levels_ir:
            if lv_ir.get("poly"):
                # Trapezoid area approximation
                ob = lv_ir["outer_box"]
                tr = float(lv_ir.get("top_ratio", 0.6))
                hier_used += ob["w"] * (tr + 1.0) * 0.5 * ob["h"]
            else:
                hier_used += lv_ir["outer_box"]["w"] * lv_ir["outer_box"]["h"]
        # Use leaf_occupancies for Matrix inside levels, add non-body levels explicitly as painted area
        non_body_area = sum(
            (lv_ir["outer_box"]["w"] * (float(lv_ir.get("top_ratio", 1.0)) + 1.0) * 0.5 * lv_ir["outer_box"]["h"])
            if lv_ir.get("poly")
            else (lv_ir["outer_box"]["w"] * lv_ir["outer_box"]["h"])
            for lv_ir in levels_ir
            if not lv_ir.get("body")
        )
        # Register non-body bands as contributing to body-level occupancy via a lightweight field
        self.hierarchy_non_body_used = getattr(self, "hierarchy_non_body_used", 0.0) + non_body_area + len(levels_ir) * rect["w"] * 18.0
        return {
            "id": nid,
            "type": "Hierarchy",
            "variant": variant,
            "title": title,
            "box": rect,
            "levels": levels_ir,
            "waterline_y": waterline_y,
            "waterline_label": str(node.get("waterline_label", "")),
            "emphasis": str(node.get("emphasis", "none")),
        }

    # --- 5. Sequence ---
    def _layout_sequence(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "sequence"))
        slots = node.get("slots", []) or []
        n = max(1, len(slots))
        gap, chev_h, body_gap = 10.0, 44.0, 8.0
        slot_ms = [self.measure_min(s["body"]) if is_ast_node(s.get("body")) else {"min_w": 140.0, "min_h": 110.0, "weight": 1.0} for s in slots]
        avail_w = rect["w"] - gap * max(0, n - 1)
        fixed_r = node.get("ratios") if isinstance(node.get("ratios"), list) else None
        slot_ws, under_w = self.allocate_1d(avail_w, [m["min_w"] for m in slot_ms], [m["weight"] for m in slot_ms], fixed_ratios=fixed_r)
        if under_w:
            self.spatial_issues.append({
                "code": "L3_SEQUENCE_WIDTH_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"工程 ({nid}) で幅不足スロットがあります。",
            })
        hdr_font = self._record_font(11.5)
        slots_ir, cur_x = [], rect["x"]
        for i, (sl, sw) in enumerate(zip(slots, slot_ws)):
            sid = str(sl.get("id", f"{nid}.s{i}"))
            full_sbox = {"x": cur_x, "y": rect["y"], "w": sw, "h": rect["h"]}
            hdr_box = {"x": cur_x, "y": rect["y"], "w": sw, "h": chev_h}
            body_box = {"x": cur_x, "y": rect["y"] + chev_h + body_gap, "w": sw, "h": max(40.0, rect["h"] - chev_h - body_gap)}
            self._register_box(sid, full_sbox)
            self._register_text(f"{sid}_hdr", hdr_box)
            child_ir = self._layout_node(sl["body"], body_box) if is_ast_node(sl.get("body")) else None
            slots_ir.append({
                "id": sid,
                "idx": i,
                "title": str(sl.get("title", "")),
                "subtitle": str(sl.get("subtitle", "")),
                "title_lines": wrap_text_lines(str(sl.get("title", "")), max(40.0, sw - 26.0), hdr_font),
                "title_font_px": hdr_font,
                "emphasis": str(sl.get("emphasis", "none")),
                "box": full_sbox,
                "header_box": hdr_box,
                "body_box": body_box,
                "body": child_ir,
            })
            cur_x += sw + gap
        return {
            "id": nid,
            "type": "Sequence",
            "variant": str(node.get("variant", "chevron")),
            "box": rect,
            "slots": slots_ir,
            "emphasis": str(node.get("emphasis", "none")),
        }

    # --- 6. TimelineGrid (All rectangles: periods, lanes, bg grid, Gantt bars, milestones) ---
    def _layout_timelinegrid(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "timeline"))
        periods = [str(p) for p in (node.get("periods", []) or [])]
        lanes = node.get("lanes", []) or []
        n_p = max(1, len(periods))
        n_l = max(1, len(lanes))
        col_gap = float(node.get("cell_gap_px", MATRIX_COL_GAP_PX))
        row_gap = float(node.get("cell_gap_px", MATRIX_ROW_GAP_PX))
        hdr_gap = float(node.get("header_gap_px", MATRIX_HEADER_GAP_PX))
        title = node.get("title")
        title_h = 22.0 if title else 0.0

        label_w = min(160.0, max(108.0, rect["w"] * 0.16))
        grid_x = rect["x"] + label_w + col_gap
        grid_w = max(60.0, rect["w"] - label_w - col_gap)
        col_w = (grid_w - col_gap * max(0, n_p - 1)) / n_p
        hdr_y = rect["y"] + title_h
        hdr_h = 28.0
        avail_lanes_h = max(40.0, rect["h"] - title_h - hdr_h - hdr_gap - row_gap * max(0, n_l - 1))

        lane_tracks = [_assign_timeline_tracks(l.get("bars", []) or []) for l in lanes]
        lane_reqs = [max(44.0, tracks * 26.0 + 18.0) for _, tracks in lane_tracks]
        total_req = sum(lane_reqs)
        if total_req <= avail_lanes_h + 1.0:
            extra = (avail_lanes_h - total_req) / n_l
            lane_hs = [min(req + extra, max(req * 1.45, 52.0), 110.0) for req in lane_reqs]
        else:
            sc = avail_lanes_h / max(1.0, total_req)
            lane_hs = [req * sc for req in lane_reqs]
            self.spatial_issues.append({
                "code": "L3_MATRIX_HEIGHT_OVERFLOW",
                "severity": "error",
                "target": nid,
                "message": f"TimelineGrid ({nid}) の縦空間が不足しています。",
            })

        hdr_font = self._record_font(10.0)
        bar_font = self._record_font(9.5)
        period_boxes = []
        for pi, plbl in enumerate(periods):
            px = grid_x + pi * (col_w + col_gap)
            pbox = {"x": px, "y": hdr_y, "w": col_w, "h": hdr_h}
            self._register_box(f"{nid}.p{pi}", pbox)
            period_boxes.append({"idx": pi, "label": plbl, "box": pbox, "font_px": hdr_font})

        corner_box = {"x": rect["x"], "y": hdr_y, "w": label_w, "h": hdr_h}
        lanes_ir = []
        cur_y = hdr_y + hdr_h + hdr_gap
        for li, (lane, (assigned_bars, n_tracks), lh) in enumerate(zip(lanes, lane_tracks, lane_hs)):
            lid = str(lane.get("id", f"{nid}.lane{li}"))
            lbox = {"x": rect["x"], "y": cur_y, "w": label_w, "h": lh}
            self._register_box(lid, lbox)
            grid_cells = []
            for pi in range(n_p):
                px = grid_x + pi * (col_w + col_gap)
                grid_cells.append({"x": px, "y": cur_y, "w": col_w, "h": lh})

            bar_area_h = max(20.0, lh - 12.0)
            track_h = min(28.0, (bar_area_h - 4.0 * max(0, n_tracks - 1)) / n_tracks)
            total_tracks_h = track_h * n_tracks + 4.0 * max(0, n_tracks - 1)
            track_y0 = cur_y + (lh - total_tracks_h) / 2.0
            bars_ir = []
            for b in assigned_bars:
                sc = min(n_p - 1, b["start_col"])
                ec = min(n_p - 1, max(sc, b["end_col"]))
                bx = grid_x + sc * (col_w + col_gap) + 2.0
                bw = (ec - sc + 1) * col_w + (ec - sc) * col_gap - 4.0
                by = track_y0 + b["track"] * (track_h + 4.0)
                bbox = {"x": bx, "y": by, "w": max(16.0, bw), "h": max(16.0, track_h)}
                bid = f"{lid}.b{b['orig_idx']}"
                self._register_box(bid, bbox)
                self._register_text(bid, bbox)
                bars_ir.append({
                    "id": bid,
                    "text": b["text"],
                    "lines": wrap_text_lines(b["text"], max(14.0, bbox["w"] - 10.0), bar_font)[:1],
                    "emphasis": b["emphasis"],
                    "box": bbox,
                    "font_px": bar_font,
                })

            milestones_ir = []
            for mi, ms in enumerate(lane.get("milestones", []) or []):
                if not isinstance(ms, dict):
                    continue
                mc = min(n_p - 1, max(0, int(ms.get("col", 0))))
                mx = grid_x + mc * (col_w + col_gap) + col_w - 8.0
                my = cur_y + 10.0
                milestones_ir.append({
                    "id": f"{lid}.m{mi}",
                    "label": str(ms.get("label", "")),
                    "x": mx,
                    "y": my,
                    "font_px": self._record_font(TYPO["body_min_px"]),
                })

            lanes_ir.append({
                "id": lid,
                "label": str(lane.get("label", "")),
                "label_lines": wrap_text_lines(str(lane.get("label", "")), max(30.0, label_w - 10.0), hdr_font),
                "label_box": lbox,
                "grid_cells": grid_cells,
                "bars": bars_ir,
                "milestones": milestones_ir,
                "font_px": hdr_font,
            })
            cur_y += lh + row_gap

        actual_h = (cur_y - row_gap - rect["y"]) if lanes_ir else hdr_h + title_h
        occ = self._record_occupancy(nid, "TimelineGrid", rect, rect["w"] * actual_h)
        return {
            "id": nid,
            "type": "TimelineGrid",
            "title": title,
            "box": rect,
            "corner_box": corner_box,
            "periods": period_boxes,
            "lanes": lanes_ir,
            "actual_h": actual_h,
            "emphasis": str(node.get("emphasis", "none")),
            "occupancy": occ,
        }

    # --- 7. Tree (top_down / left_right with orthogonal connectors) ---
    def _layout_tree(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "tree"))
        orient = str(node.get("orientation", "top_down"))
        root = node.get("root") or {}
        title = node.get("title")
        title_h = 22.0 if title else 0.0
        area = {"x": rect["x"], "y": rect["y"] + title_h, "w": rect["w"], "h": max(60.0, rect["h"] - title_h)}

        # Compute leaf counts & max depth
        def tree_stats(tn: dict[str, Any]) -> tuple[int, int]:
            chs = [c for c in (tn.get("children") or []) if isinstance(c, dict)]
            if not chs:
                return 1, 1
            sub = [tree_stats(c) for c in chs]
            return sum(s[0] for s in sub), 1 + max(s[1] for s in sub)

        n_leaves, max_d = tree_stats(root)
        nodes_ir: list[dict[str, Any]] = []
        edges_ir: list[dict[str, Any]] = []
        fpx = self._record_font(10.0)
        sub_fpx = self._record_font(TYPO["body_min_px"])

        if orient == "left_right":
            col_gap = 28.0
            row_gap = 10.0
            nw = max(72.0, (area["w"] - col_gap * max(0, max_d - 1)) / max(1, max_d))
            nh_max = 58.0
            nh = min(nh_max, max(34.0, (area["h"] - row_gap * max(0, n_leaves - 1)) / max(1, n_leaves)))
            total_used_h = nh * n_leaves + row_gap * max(0, n_leaves - 1)
            y_offset = area["y"] + max(0.0, (area["h"] - total_used_h) / 2.0)

            leaf_cursor = [0]

            def place_lr(tn: dict[str, Any], depth: int) -> dict[str, float]:
                chs = [c for c in (tn.get("children") or []) if isinstance(c, dict)]
                nx = area["x"] + depth * (nw + col_gap)
                if not chs:
                    ny = y_offset + leaf_cursor[0] * (nh + row_gap)
                    leaf_cursor[0] += 1
                else:
                    cboxes = [place_lr(c, depth + 1) for c in chs]
                    ny = (cboxes[0]["y"] + cboxes[-1]["y"]) / 2.0
                nbox = {"x": nx, "y": ny, "w": nw, "h": nh}
                tid = str(tn.get("id", f"{nid}.n{len(nodes_ir)}"))
                self._register_box(tid, nbox)
                self._register_text(tid, nbox)
                nodes_ir.append({
                    "id": tid,
                    "label": str(tn.get("label", "")),
                    "sublabel": str(tn.get("sublabel", "")),
                    "metric": str(tn["metric"]) if tn.get("metric") is not None else None,
                    "emphasis": str(tn.get("emphasis", "none")),
                    "box": nbox,
                    "label_lines": wrap_text_lines(str(tn.get("label", "")), max(30.0, nw - 12.0), fpx)[:2],
                    "sub_lines": wrap_text_lines(str(tn.get("sublabel", "")), max(30.0, nw - 12.0), sub_fpx)[:1] if tn.get("sublabel") else [],
                    "font_px": fpx,
                    "sub_font_px": sub_fpx,
                })
                if chs:
                    for cb in cboxes:
                        mid_x = nbox["x"] + nbox["w"] + col_gap / 2.0
                        edges_ir.append({
                            "points": [
                                (nbox["x"] + nbox["w"], nbox["y"] + nbox["h"] / 2.0),
                                (mid_x, nbox["y"] + nbox["h"] / 2.0),
                                (mid_x, cb["y"] + cb["h"] / 2.0),
                                (cb["x"], cb["y"] + cb["h"] / 2.0),
                            ]
                        })
                return nbox

            if root:
                place_lr(root, 0)
        else:
            # top_down
            h_gap = 20.0
            v_gap = 46.0
            nw = min(280.0, max(108.0, (area["w"] - h_gap * max(0, n_leaves - 1)) / max(1, n_leaves)))
            nh = min(110.0, max(58.0, (area["h"] - v_gap * max(0, max_d - 1)) / max(1, max_d)))
            total_used_w = nw * n_leaves + h_gap * max(0, n_leaves - 1)
            x_offset = area["x"] + max(0.0, (area["w"] - total_used_w) / 2.0)

            leaf_cursor = [0]

            def place_td(tn: dict[str, Any], depth: int) -> dict[str, float]:
                chs = [c for c in (tn.get("children") or []) if isinstance(c, dict)]
                ny = area["y"] + depth * (nh + v_gap)
                if not chs:
                    nx = x_offset + leaf_cursor[0] * (nw + h_gap)
                    leaf_cursor[0] += 1
                else:
                    cboxes = [place_td(c, depth + 1) for c in chs]
                    nx = (cboxes[0]["x"] + cboxes[-1]["x"]) / 2.0
                nbox = {"x": nx, "y": ny, "w": nw, "h": nh}
                tid = str(tn.get("id", f"{nid}.n{len(nodes_ir)}"))
                self._register_box(tid, nbox)
                self._register_text(tid, nbox)
                nodes_ir.append({
                    "id": tid,
                    "label": str(tn.get("label", "")),
                    "sublabel": str(tn.get("sublabel", "")),
                    "metric": str(tn["metric"]) if tn.get("metric") is not None else None,
                    "emphasis": str(tn.get("emphasis", "none")),
                    "box": nbox,
                    "label_lines": wrap_text_lines(str(tn.get("label", "")), max(30.0, nw - 12.0), fpx)[:2],
                    "sub_lines": wrap_text_lines(str(tn.get("sublabel", "")), max(30.0, nw - 12.0), sub_fpx)[:1] if tn.get("sublabel") else [],
                    "font_px": fpx,
                    "sub_font_px": sub_fpx,
                })
                if chs:
                    for cb in cboxes:
                        mid_y = nbox["y"] + nbox["h"] + v_gap / 2.0
                        edges_ir.append({
                            "points": [
                                (nbox["x"] + nbox["w"] / 2.0, nbox["y"] + nbox["h"]),
                                (nbox["x"] + nbox["w"] / 2.0, mid_y),
                                (cb["x"] + cb["w"] / 2.0, mid_y),
                                (cb["x"] + cb["w"] / 2.0, cb["y"]),
                            ]
                        })
                return nbox

            if root:
                place_td(root, 0)

        if nodes_ir:
            x1 = min(nd["box"]["x"] for nd in nodes_ir)
            y1 = min(nd["box"]["y"] for nd in nodes_ir)
            x2 = max(nd["box"]["x"] + nd["box"]["w"] for nd in nodes_ir)
            y2 = max(nd["box"]["y"] + nd["box"]["h"] for nd in nodes_ir)
            span_area = (x2 - x1) * (y2 - y1)
        else:
            span_area = 0.0
        occ = self._record_occupancy(nid, "Tree", rect, span_area * 0.85)
        return {
            "id": nid,
            "type": "Tree",
            "orientation": orient,
            "title": title,
            "box": rect,
            "nodes": nodes_ir,
            "edges": edges_ir,
            "emphasis": str(node.get("emphasis", "none")),
            "occupancy": occ,
        }

    # --- 8. Chart (bar / stacked_bar / line / scatter_2x2) ---
    def _layout_chart(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "chart"))
        variant = str(node.get("variant", "bar"))
        title = node.get("title")
        unit = str(node.get("unit", ""))
        series = list(node.get("series", []) or [])
        categories = [str(c) for c in (node.get("categories") or [])]

        pad_l = 48.0
        pad_r = 16.0
        pad_t = 34.0 if title else 16.0
        pad_b = 34.0
        legend_h = 18.0 if len(series) >= 2 else 0.0
        plot_box = {
            "x": rect["x"] + pad_l,
            "y": rect["y"] + pad_t + legend_h,
            "w": max(40.0, rect["w"] - pad_l - pad_r),
            "h": max(40.0, rect["h"] - pad_t - legend_h - pad_b),
        }

        lbl_font = self._record_font(9.2)
        val_font = self._record_font(9.0)
        series_colors = [
            self.theme["chart_series_1"],
            self.theme["chart_series_2"],
            self.theme["chart_series_3"],
            self.theme["chart_series_4"],
        ]

        if variant == "scatter_2x2":
            pts_raw = []
            for si, s in enumerate(series):
                for pt in (s.get("points") or s.get("values") or []):
                    if isinstance(pt, dict):
                        pts_raw.append((float(pt.get("x", 0.0)), float(pt.get("y", 0.0)), str(pt.get("label", "")), str(pt.get("emphasis", "none")), si))
            xs = [p[0] for p in pts_raw] or [0.0, 1.0]
            ys = [p[1] for p in pts_raw] or [0.0, 1.0]
            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)
            x_span = max(1e-6, x_max - x_min)
            y_span = max(1e-6, y_max - y_min)
            x_min -= x_span * 0.12
            x_max += x_span * 0.12
            y_min -= y_span * 0.12
            y_max += y_span * 0.12
            points_ir = []
            for x, y, lbl, emph, si in pts_raw:
                px = plot_box["x"] + ((x - x_min) / max(1e-6, x_max - x_min)) * plot_box["w"]
                py = plot_box["y"] + plot_box["h"] - ((y - y_min) / max(1e-6, y_max - y_min)) * plot_box["h"]
                points_ir.append({
                    "x": px,
                    "y": py,
                    "r": 7.0 if emph != "none" else 5.0,
                    "label": lbl,
                    "color": self.theme["recommendation"] if emph == "recommendation" else series_colors[si % len(series_colors)],
                    "emphasis": emph,
                })
            chart_geom: dict[str, Any] = {"points": points_ir, "bars": [], "lines": [], "y_ticks": [], "x_labels": []}
        else:
            n_cats = max(len(categories), max((len(s.get("values", [])) for s in series if isinstance(s, dict)), default=1))
            if not categories:
                categories = [f"#{i+1}" for i in range(n_cats)]
            if node.get("shared_y_max") is not None:
                y_max = float(node["shared_y_max"])
            elif node.get("y_max") is not None:
                y_max = float(node["y_max"])
            elif variant == "stacked_bar":
                totals = [sum(float(s.get("values", [0] * n_cats)[i]) for s in series if isinstance(s, dict) and i < len(s.get("values", []))) for i in range(n_cats)]
                y_max = max(totals) * 1.15 if totals else 100.0
            else:
                all_v = [float(v) for s in series if isinstance(s, dict) for v in s.get("values", []) if isinstance(v, (int, float))]
                y_max = max(all_v) * 1.15 if all_v else 100.0
            y_max = max(1.0, y_max)

            y_ticks = []
            for ti in range(5):
                val = y_max * (ti / 4.0)
                ty = plot_box["y"] + plot_box["h"] * (1.0 - ti / 4.0)
                y_ticks.append({"y": ty, "label": f"{val:.0f}"})

            slot_w = plot_box["w"] / max(1, n_cats)
            x_labels = [{"x": plot_box["x"] + (i + 0.5) * slot_w, "label": categories[i]} for i in range(n_cats)]
            bars_ir = []
            lines_ir = []
            n_ser = max(1, len(series))

            if variant == "bar":
                grp_w = slot_w * 0.68
                bw = grp_w / n_ser
                for si, s in enumerate(series):
                    col = series_colors[si % len(series_colors)]
                    for ci, val in enumerate(s.get("values", [])):
                        fv = max(0.0, float(val))
                        bh = (fv / y_max) * plot_box["h"]
                        bx = plot_box["x"] + (ci + 0.5) * slot_w - grp_w / 2.0 + si * bw
                        by = plot_box["y"] + plot_box["h"] - bh
                        bars_ir.append({
                            "x": bx,
                            "y": by,
                            "w": max(4.0, bw - 2.0),
                            "h": max(1.0, bh),
                            "color": col,
                            "value": fv,
                            "label": f"{fv:.0f}",
                            "series_idx": si,
                            "cat_idx": ci,
                        })
            elif variant == "stacked_bar":
                bw = slot_w * 0.58
                cum = [0.0] * n_cats
                for si, s in enumerate(series):
                    col = series_colors[si % len(series_colors)]
                    for ci, val in enumerate(s.get("values", [])):
                        fv = max(0.0, float(val))
                        bh = (fv / y_max) * plot_box["h"]
                        bx = plot_box["x"] + (ci + 0.5) * slot_w - bw / 2.0
                        by = plot_box["y"] + plot_box["h"] - ((cum[ci] + fv) / y_max) * plot_box["h"]
                        cum[ci] += fv
                        bars_ir.append({
                            "x": bx,
                            "y": by,
                            "w": max(6.0, bw),
                            "h": max(1.0, bh),
                            "color": col,
                            "value": fv,
                            "label": f"{fv:.0f}" if bh > 14.0 else "",
                            "series_idx": si,
                            "cat_idx": ci,
                        })
            elif variant == "line":
                for si, s in enumerate(series):
                    col = series_colors[si % len(series_colors)]
                    pts = []
                    for ci, val in enumerate(s.get("values", [])):
                        fv = float(val)
                        px = plot_box["x"] + (ci + 0.5) * slot_w
                        py = plot_box["y"] + plot_box["h"] - (max(0.0, fv) / y_max) * plot_box["h"]
                        pts.append({"x": px, "y": py, "value": fv, "label": f"{fv:.0f}"})
                    lines_ir.append({"color": col, "points": pts, "name": str(s.get("name", f"S{si+1}"))})

            callout_ir = None
            cp = node.get("callout_point")
            if isinstance(cp, dict):
                si = int(cp.get("series_idx", 0))
                ci = int(cp.get("index", 0))
                lbl = str(cp.get("label", ""))
                anchor = next((b for b in bars_ir if b["series_idx"] == si and b["cat_idx"] == ci), None)
                if anchor:
                    callout_ir = {"x": anchor["x"] + anchor["w"] / 2.0, "y": max(plot_box["y"] + 12.0, anchor["y"] - 8.0), "label": lbl}
                elif si < len(lines_ir) and ci < len(lines_ir[si]["points"]):
                    pt = lines_ir[si]["points"][ci]
                    callout_ir = {"x": pt["x"], "y": max(plot_box["y"] + 12.0, pt["y"] - 10.0), "label": lbl}

            chart_geom = {
                "points": [],
                "bars": bars_ir,
                "lines": lines_ir,
                "y_ticks": y_ticks,
                "x_labels": x_labels,
                "y_max": y_max,
                "callout": callout_ir,
            }

        legend = [{"name": str(s.get("name", f"S{i+1}")), "color": series_colors[i % len(series_colors)]} for i, s in enumerate(series)]
        occ = self._record_occupancy(nid, "Chart", rect, plot_box["w"] * plot_box["h"] + (rect["w"] * 48.0))
        return {
            "id": nid,
            "type": "Chart",
            "variant": variant,
            "title": title,
            "unit": unit,
            "box": rect,
            "plot_box": plot_box,
            "legend": legend,
            "lbl_font_px": lbl_font,
            "val_font_px": val_font,
            "emphasis": str(node.get("emphasis", "none")),
            "occupancy": occ,
            **chart_geom,
        }

    # --- 9. AssetSlot ---
    def _layout_assetslot(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "asset"))
        title = node.get("title")
        title_h = 22.0 if title else 0.0
        caption = str(node.get("caption", ""))
        cap_font = self._record_font(TYPO["note_px"])
        cap_h, cap_lines = estimate_text_block_h(caption, max(40.0, rect["w"] - 12.0), cap_font, 1.28) if caption else (0.0, [])
        cap_reserve = (cap_h + 8.0) if caption else 0.0
        avail_w = max(40.0, rect["w"] - 12.0)
        avail_h = max(40.0, rect["h"] - title_h - cap_reserve - 12.0)
        ar = parse_aspect_ratio(node.get("aspect_ratio", "16:9"))
        if avail_w / avail_h > ar:
            mw = avail_h * ar
            mh = avail_h
        else:
            mw = avail_w
            mh = avail_w / ar
        mx = rect["x"] + (rect["w"] - mw) / 2.0
        my = rect["y"] + title_h + 6.0 + (avail_h - mh) / 2.0
        media_box = {"x": mx, "y": my, "w": mw, "h": mh}
        cap_box = {"x": rect["x"] + 6.0, "y": media_box["y"] + media_box["h"] + 4.0, "w": rect["w"] - 12.0, "h": max(14.0, cap_h)}
        occ = self._record_occupancy(nid, "AssetSlot", rect, (mw * mh) + (cap_box["w"] * cap_h) + rect["w"] * title_h)
        return {
            "id": nid,
            "type": "AssetSlot",
            "asset_kind": str(node.get("asset_kind", "wireframe")),
            "aspect_ratio": str(node.get("aspect_ratio", "16:9")),
            "image_path": node.get("image_path"),
            "title": title,
            "caption": caption,
            "cap_lines": cap_lines,
            "cap_font_px": cap_font,
            "box": rect,
            "media_box": media_box,
            "cap_box": cap_box,
            "emphasis": str(node.get("emphasis", "none")),
            "occupancy": occ,
        }

    # --- 10. Split ---
    def _layout_split(self, node: dict[str, Any], rect: dict[str, float]) -> dict[str, Any]:
        nid = str(node.get("id", "split"))
        direction = str(node.get("direction", "horizontal"))
        children = [c for c in (node.get("children", []) or []) if isinstance(c, dict)]
        conn = str(node.get("connector", "none"))
        gap = 28.0 if conn in ("triangle", "arrow") else 12.0
        n = max(1, len(children))
        cms = [self.measure_min(c) for c in children]
        fixed_r = node.get("ratios") if isinstance(node.get("ratios"), list) else None
        children_ir, connectors_ir = [], []

        if direction == "horizontal":
            sizes, under = self.allocate_1d(rect["w"] - gap * max(0, n - 1), [m["min_w"] for m in cms], [m["weight"] for m in cms], fixed_ratios=fixed_r)
            if under:
                self.spatial_issues.append({
                    "code": "L3_SPLIT_WIDTH_OVERFLOW",
                    "severity": "error",
                    "target": nid,
                    "message": f"水平分割 ({nid}) の幅配分が最小可読幅を下回っています。",
                })
            cur_x = rect["x"]
            for i, (ch, sz) in enumerate(zip(children, sizes)):
                children_ir.append(self._layout_node(ch, {"x": cur_x, "y": rect["y"], "w": sz, "h": rect["h"]}))
                if i < n - 1 and conn in ("triangle", "arrow"):
                    connectors_ir.append({"kind": conn, "x": cur_x + sz + gap / 2.0, "y": rect["y"] + rect["h"] / 2.0, "direction": "right"})
                cur_x += sz + gap
        else:
            sizes, under = self.allocate_1d(rect["h"] - gap * max(0, n - 1), [m["min_h"] for m in cms], [m["weight"] for m in cms], fixed_ratios=fixed_r)
            if under:
                self.spatial_issues.append({
                    "code": "L3_SPLIT_HEIGHT_OVERFLOW",
                    "severity": "error",
                    "target": nid,
                    "message": f"垂直分割 ({nid}) の高さ配分が最小可読高さを下回っています。",
                })
            cur_y = rect["y"]
            for i, (ch, sz) in enumerate(zip(children, sizes)):
                children_ir.append(self._layout_node(ch, {"x": rect["x"], "y": cur_y, "w": rect["w"], "h": sz}))
                if i < n - 1 and conn in ("triangle", "arrow"):
                    connectors_ir.append({"kind": conn, "x": rect["x"] + rect["w"] / 2.0, "y": cur_y + sz + gap / 2.0, "direction": "down"})
                cur_y += sz + gap

        return {
            "id": nid,
            "type": "Split",
            "direction": direction,
            "connector": conn,
            "box": rect,
            "children": children_ir,
            "connectors": connectors_ir,
            "emphasis": str(node.get("emphasis", "none")),
        }

    # --- 5 Overlays ---
    def _layout_overlays(self, overlays: list[dict[str, Any]], body_rect: dict[str, float]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx, ov in enumerate(overlays):
            otype = ov.get("type")
            oid = str(ov.get("id", f"ov_{idx}"))
            if otype == "focus_frame":
                boxes = [self.node_boxes[t] for t in (ov.get("target_ids") or []) if t in self.node_boxes]
                if boxes:
                    x1 = min(b["x"] for b in boxes) - 4.0
                    y1 = min(b["y"] for b in boxes) - 4.0
                    x2 = max(b["x"] + b["w"] for b in boxes) + 4.0
                    y2 = max(b["y"] + b["h"] for b in boxes) + 4.0
                    out.append({
                        "id": oid,
                        "type": "focus_frame",
                        "label": str(ov.get("label", "")),
                        "semantic_role": str(ov.get("semantic_role", "scope")),
                        "box": clamp_rect({"x": x1, "y": y1, "w": x2 - x1, "h": y2 - y1}),
                        "font_px": self._record_font(TYPO["body_min_px"]),
                    })
            elif otype == "return_arrow":
                fb = self.node_boxes.get(str(ov.get("from", "")))
                tb = self.node_boxes.get(str(ov.get("to", "")))
                if fb and tb:
                    fx, fy = fb["x"] + fb["w"] / 2.0, min(CANVAS_H - 28.0, fb["y"] + fb["h"] + 4.0)
                    tx, ty = tb["x"] + tb["w"] / 2.0, min(CANVAS_H - 28.0, tb["y"] + tb["h"] + 4.0)
                    by = min(CANVAS_H - 12.0, body_rect["y"] + body_rect["h"] + 20.0)
                    out.append({
                        "id": oid,
                        "type": "return_arrow",
                        "label": str(ov.get("label", "")),
                        "semantic_role": str(ov.get("semantic_role", "primary")),
                        "points": [(fx, fy), (fx, by), (tx, by), (tx, ty)],
                        "font_px": self._record_font(TYPO["body_min_px"]),
                    })
            elif otype == "side_arrow":
                side = str(ov.get("side", "left"))
                direction = str(ov.get("direction", "down"))
                tb = self.node_boxes.get(str(ov.get("target_id", ""))) or body_rect
                ax = max(14.0, tb["x"] - 20.0) if side == "left" else min(CANVAS_W - 14.0, tb["x"] + tb["w"] + 20.0)
                out.append({
                    "id": oid,
                    "type": "side_arrow",
                    "side": side,
                    "direction": direction,
                    "label": str(ov.get("label", "")),
                    "semantic_role": str(ov.get("semantic_role", "primary")),
                    "x": ax,
                    "y1": max(BODY_Y, tb["y"] + 8.0),
                    "y2": min(CANVAS_H - 12.0, tb["y"] + tb["h"] - 8.0),
                    "font_px": self._record_font(TYPO["body_min_px"]),
                })
            elif otype == "callout":
                if ov.get("box"):
                    cbox = clamp_rect(ov["box"])
                else:
                    tb = self.node_boxes.get(str(ov.get("target_id", ""))) or body_rect
                    cbox = clamp_rect({"x": tb["x"] + 10.0, "y": tb["y"] + 10.0, "w": 180.0, "h": 40.0})
                cfont = self._record_font(9.2)
                out.append({
                    "id": oid,
                    "type": "callout",
                    "text": str(ov.get("text", "")),
                    "lines": wrap_text_lines(str(ov.get("text", "")), max(40.0, cbox["w"] - 14.0), cfont)[:2],
                    "semantic_role": str(ov.get("semantic_role", "risk")),
                    "box": cbox,
                    "font_px": cfont,
                })
            elif otype == "index_badge":
                tb = self.node_boxes.get(str(ov.get("target_id", "")))
                if tb:
                    num = int(ov.get("index", idx + 1))
                    r = 10.0
                    cx = min(CANVAS_W - r - 2.0, tb["x"] + tb["w"] - 4.0)
                    cy = max(r + 2.0, tb["y"] - 4.0)
                    out.append({
                        "id": oid,
                        "type": "index_badge",
                        "index": num,
                        "label": str(ov.get("label") or circled_num(num)),
                        "semantic_role": str(ov.get("semantic_role", "primary")),
                        "cx": cx,
                        "cy": cy,
                        "r": r,
                        "box": clamp_rect({"x": cx - r, "y": cy - r, "w": 2.0 * r, "h": 2.0 * r}),
                        "font_px": self._record_font(9.0),
                    })
        return out


# ===========================================================================
# Public Solver API & 4 Auto-Repair Strategies
# ===========================================================================
def lint_and_solve_slide(
    slide_ast: dict[str, Any],
    theme: dict[str, str] | None = None,
    theme_path: str | None = None,
) -> dict[str, Any]:
    resolved_theme = resolve_theme(theme=theme, theme_path=theme_path)
    sem_issues = lint_semantic_visual(slide_ast)
    layout_ir = SpatialBudgetSolver(slide_ast, theme=resolved_theme).solve()
    post_issues = lint_post_solve(slide_ast, layout_ir)
    all_issues = sem_issues + layout_ir["spatial_issues"] + post_issues
    err_cnt = sum(1 for i in all_issues if i["severity"] == "error")
    warn_cnt = sum(1 for i in all_issues if i["severity"] == "warning")
    verdict = "FAIL" if err_cnt > 0 else ("WARN" if warn_cnt > 0 else "PASS")
    return {
        "verdict": verdict,
        "error_count": err_cnt,
        "warning_count": warn_cnt,
        "issues": all_issues,
        "metrics": layout_ir["metrics"],
        "layout_ir": layout_ir,
    }


def _repair_rebalance_ratios(slide_ast: dict[str, Any]) -> list[dict[str, Any]] | None:
    fixed = copy.deepcopy(slide_ast)
    changed = False
    for nd, _ in walk_ast(fixed["body"]):
        if nd.get("type") in ("Split", "Sequence") and isinstance(nd.get("ratios"), list):
            nd["ratios"] = "auto"
            changed = True
        if nd.get("type") == "Matrix" and isinstance(nd.get("col_ratios"), list):
            nd.pop("col_ratios", None)
            changed = True
    if not changed:
        return None
    return [fixed]


def _repair_cross_slide_zoom_extract(slide_ast: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Extract an overflowing nested Hierarchy level body into a zoomed detail page (1/2 overview + 2/2 detail)."""
    body = slide_ast.get("body", {})
    target_hier: dict[str, Any] | None = None
    target_idx: int = -1
    for nd, _ in walk_ast(body):
        if nd.get("type") == "Hierarchy":
            for i, lv in enumerate(nd.get("levels", [])):
                if is_ast_node(lv.get("body")):
                    target_hier = nd
                    target_idx = i
                    break
            if target_hier is not None:
                break
    if target_hier is None or target_idx < 0:
        return None

    res = lint_and_solve_slide(slide_ast)
    # Prefer the level flagged with L3_PYRAMID_NEST_OVERFLOW if present
    ov_targets = {iss.get("target") for iss in res["issues"] if iss["code"] == "L3_PYRAMID_NEST_OVERFLOW"}
    for i, lv in enumerate(target_hier.get("levels", [])):
        if lv.get("id") in ov_targets and is_ast_node(lv.get("body")):
            target_idx = i
            break

    s1 = copy.deepcopy(slide_ast)
    s2 = copy.deepcopy(slide_ast)
    h1 = next((nd for nd, _ in walk_ast(s1["body"]) if nd.get("id") == target_hier.get("id")), None)
    if h1 is None:
        return None
    extracted_lv = copy.deepcopy(h1["levels"][target_idx])
    extracted_body = extracted_lv.pop("body")
    lv_id = extracted_lv.get("id", f"lv_{target_idx}")
    lv_label = extracted_lv.get("label", f"第{target_idx+1}段")

    h1["levels"][target_idx]["body"] = None
    h1["levels"][target_idx]["sublabel"] = f"→ 次頁（2/2）で詳細展開"
    h1["levels"][target_idx]["emphasis"] = "scope"
    s1["id"] = f"{slide_ast.get('id', 'slide')}_p1"
    s1["title"] = f"{slide_ast.get('title', '')} (1/2 全体構造)"
    s1.setdefault("overlays", []).append({
        "id": "ov_zoom_focus",
        "type": "focus_frame",
        "target_ids": [lv_id],
        "label": "次頁で拡大詳細",
        "semantic_role": "scope",
    })

    # Page 2: left minimap anchor + right full zoomed body
    mini_levels = [
        {"id": f"mini_l{i}", "label": lv.get("label", f"L{i+1}"), "emphasis": "scope" if i == target_idx else "dim"}
        for i, lv in enumerate(h1["levels"])
    ]
    s2["id"] = f"{slide_ast.get('id', 'slide')}_p2"
    s2["title"] = f"{lv_label} 詳細 (2/2 拡大)"
    s2["lead_message"] = f"全体構造（1/2）のうち「{lv_label}」を拡大し、詳細な構造・要素を可視化する。"
    s2["body"] = {
        "id": f"{s2['id']}_split",
        "type": "Split",
        "direction": "horizontal",
        "ratios": [0.24, 0.76],
        "connector": "triangle",
        "children": [
            {
                "id": f"{s2['id']}_minimap",
                "type": "Hierarchy",
                "variant": target_hier.get("variant", "pyramid"),
                "title": "現在地",
                "levels": mini_levels,
            },
            extracted_body,
        ],
    }
    s2["overlays"] = []
    return [s1, s2]


def _repair_cross_slide_focus_step(slide_ast: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Split a >= 4 slot Sequence into front-half / back-half 2-slide focus series."""
    body = slide_ast.get("body", {})
    if body.get("type") != "Sequence":
        return None
    slots = body.get("slots", [])
    if len(slots) < 4:
        return None
    mid = (len(slots) + 1) // 2

    s1 = copy.deepcopy(slide_ast)
    s2 = copy.deepcopy(slide_ast)
    s1["id"] = f"{slide_ast.get('id', 'slide')}_step1"
    s2["id"] = f"{slide_ast.get('id', 'slide')}_step2"
    s1["title"] = f"{slide_ast.get('title', '')} (1/2 前半工程)"
    s2["title"] = f"{slide_ast.get('title', '')} (2/2 後半工程)"
    s1["body"]["slots"] = copy.deepcopy(slots[:mid])
    s2["body"]["slots"] = copy.deepcopy(slots[mid:])
    s1["overlays"] = []
    s2["overlays"] = []
    return [s1, s2]


def _repair_cross_slide_carry_over(slide_ast: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Split a >= 3 child horizontal Split into (1/2: left..mid) + (2/2: mid carry-over -> right)."""
    body = slide_ast.get("body", {})
    if body.get("type") != "Split" or body.get("direction", "horizontal") != "horizontal":
        return None
    children = body.get("children", [])
    if len(children) < 3:
        return None
    mid = len(children) - 2  # keep overlap bridge child
    s1 = copy.deepcopy(slide_ast)
    s2 = copy.deepcopy(slide_ast)
    s1["id"] = f"{slide_ast.get('id', 'slide')}_co1"
    s2["id"] = f"{slide_ast.get('id', 'slide')}_co2"
    s1["title"] = f"{slide_ast.get('title', '')} (1/2)"
    s2["title"] = f"{slide_ast.get('title', '')} (2/2 継続)"
    s1["body"]["children"] = copy.deepcopy(children[: mid + 1])
    s1["body"]["ratios"] = "auto"
    carry = copy.deepcopy(children[mid])
    carry["emphasis"] = "scope"
    s2["body"]["children"] = [carry] + copy.deepcopy(children[mid + 1 :])
    s2["body"]["ratios"] = "auto"
    s2["body"]["connector"] = "arrow"
    s1["overlays"] = []
    s2["overlays"] = []
    return [s1, s2]


def evaluate_layout_edits(
    slide_ast: dict[str, Any],
    scenarios: list[dict[str, Any]] | None = None,
    include_auto_repairs: bool = True,
    theme: dict[str, str] | None = None,
    theme_path: str | None = None,
) -> dict[str, Any]:
    """Evaluate baseline, 4 built-in auto-repairs, and optional user scenarios; rank by validity & density."""
    baseline = lint_and_solve_slide(slide_ast, theme=theme, theme_path=theme_path)

    candidate_sets: list[tuple[str, str, list[dict[str, Any]]]] = []
    if include_auto_repairs:
        for name, fn in [
            ("rebalance_ratios", _repair_rebalance_ratios),
            ("cross_slide_zoom_extract", _repair_cross_slide_zoom_extract),
            ("cross_slide_focus_step", _repair_cross_slide_focus_step),
            ("cross_slide_carry_over", _repair_cross_slide_carry_over),
        ]:
            repaired = fn(slide_ast)
            if repaired:
                candidate_sets.append((name, "auto_repair", repaired))

    for idx, sc in enumerate(scenarios or []):
        sname = str(sc.get("name") or f"scenario_{idx+1}")
        if isinstance(sc.get("slides_ast"), list):
            candidate_sets.append((sname, "custom", sc["slides_ast"]))
        elif isinstance(sc.get("slide_ast"), dict):
            candidate_sets.append((sname, "custom", [sc["slide_ast"]]))

    ranked: list[dict[str, Any]] = []
    for name, kind, pages in candidate_sets:
        results = [lint_and_solve_slide(pg, theme=theme, theme_path=theme_path) for pg in pages]
        err_sum = sum(r["error_count"] for r in results)
        warn_sum = sum(r["warning_count"] for r in results)
        verdict = "FAIL" if err_sum > 0 else ("WARN" if warn_sum > 0 else "PASS")
        avg_occ = round(sum(r["metrics"]["avg_occupancy"] for r in results) / max(1, len(results)), 4)
        ranked.append({
            "name": name,
            "kind": kind,
            "page_count": len(pages),
            "verdict": verdict,
            "error_count": err_sum,
            "warning_count": warn_sum,
            "avg_occupancy": avg_occ,
            "page_verdicts": [r["verdict"] for r in results],
            "slides_ast": pages,
        })

    ranked.sort(key=lambda e: (0 if e["verdict"] == "PASS" else (1 if e["verdict"] == "WARN" else 2), e["error_count"], e["warning_count"], e["page_count"], -e["avg_occupancy"]))

    return {
        "baseline": {
            "verdict": baseline["verdict"],
            "error_count": baseline["error_count"],
            "warning_count": baseline["warning_count"],
            "issues": [f"{i['code']}({i.get('severity')})" for i in baseline["issues"]],
            "avg_occupancy": baseline["metrics"]["avg_occupancy"],
        },
        "best_scenario": ranked[0]["name"] if ranked else None,
        "ranked_scenarios": ranked,
    }
