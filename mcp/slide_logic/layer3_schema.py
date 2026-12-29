"""Layer 3: Compositional Diagram AST schema, typography invariants, theme tokens, and text metrics.

Pure deterministic Python — NO torch/transformers/sentence_transformers imports.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterator


# ===========================================================================
# Canvas & Typography Constants (1280 x 720 px == 13.3333 x 7.5 in)
# ===========================================================================
CANVAS_W = 1280.0
CANVAS_H = 720.0
MARGIN_X = 36.0
HEADER_Y = 18.0
TITLE_H = 30.0
LEAD_Y = 56.0
LEAD_H = 44.0
BODY_X = MARGIN_X
BODY_Y = 112.0  # 112px / 96 = 1.1667 in > 1.15 in
BODY_W = CANVAS_W - 2.0 * MARGIN_X
BODY_H = CANVAS_H - BODY_Y - 26.0  # 582.0 px

PX_TO_PT = 0.75
PX_TO_IN = 1.0 / 96.0

TYPO: dict[str, float] = {
    "title_px": 20.0,
    "lead_px": 13.0,
    "section_px": 11.5,
    "body_max_px": 12.0,
    "body_default_px": 10.8,
    "body_min_px": 8.8,
    "table_default_px": 10.2,
    "table_min_px": 8.8,
    "note_px": 9.2,
    "line_height": 1.36,
}

# Matrix tile gutter defaults (consulting rectangle-cell specification)
MATRIX_COL_GAP_PX = 4.0
MATRIX_ROW_GAP_PX = 4.0
MATRIX_HEADER_GAP_PX = 6.0
MATRIX_MAX_ROW_H_PX = 68.0
MATRIX_SHRINK_RATIO_CAP = 1.45
MATRIX_MIN_ROW_CAP_PX = 34.0
MATRIX_CELL_PAD_NEST_PX = 5.0

# Density / occupancy threshold
SPARSE_UNDERFILL_THRESHOLD = 0.35

DEFAULT_THEME: dict[str, str] = {
    "bg": "#FFFFFF",
    "surface": "#F8FAFC",
    "surface_alt": "#F1F5F9",
    "ink": "#1E293B",
    "muted": "#475569",
    "border": "#CBD5E1",
    "border_strong": "#64748B",
    "primary": "#1E3A8A",
    "primary_soft": "#EFF6FF",
    "recommendation": "#0F766E",
    "recommendation_soft": "#F0FDFA",
    "scope": "#6D28D9",
    "scope_soft": "#F5F3FF",
    "risk": "#B91C1C",
    "risk_soft": "#FEF2F2",
    "warn": "#B45309",
    "warn_soft": "#FFFBEB",
    "dim_ink": "#94A3B8",
    "dim_fill": "#F1F5F9",
    "chart_series_1": "#1E3A8A",
    "chart_series_2": "#0F766E",
    "chart_series_3": "#D97706",
    "chart_series_4": "#6D28D9",
}
PALETTE = DEFAULT_THEME

PRIMITIVE_TYPES: frozenset[str] = frozenset({
    "Split",
    "Sequence",
    "Hierarchy",
    "Matrix",
    "Cycle",
    "Card",
    "TimelineGrid",
    "Tree",
    "Chart",
    "AssetSlot",
})

MAJOR_FIG_TYPES: frozenset[str] = frozenset({
    "Sequence",
    "Hierarchy",
    "Matrix",
    "Cycle",
    "TimelineGrid",
    "Tree",
    "Chart",
})

OVERLAY_TYPES: frozenset[str] = frozenset({
    "focus_frame",
    "return_arrow",
    "side_arrow",
    "callout",
    "index_badge",
})

LEAF_TYPES: frozenset[str] = frozenset({
    "Card",
    "Matrix",
    "Cycle",
    "TimelineGrid",
    "Tree",
    "Chart",
    "AssetSlot",
})

FOCUS_WORDS_RE = re.compile(r"(?:最大|注力|今回対象|推奨|最優先|フォーカス|中核|コア|特に)")


# ===========================================================================
# Font & Geometry Helpers
# ===========================================================================
def clamp_body_font_px(px: float) -> float:
    """Strictly clamp every body-area font size to [8.8, 12.0] px ([6.6, 9.0] pt)."""
    return max(TYPO["body_min_px"], min(TYPO["body_max_px"], float(px)))


def clamp_rect(box: dict[str, float]) -> dict[str, float]:
    """Clamp rectangle strictly inside [0, CANVAS_W] x [0, CANVAS_H]."""
    x = max(0.0, min(CANVAS_W - 1.0, float(box.get("x", 0.0))))
    y = max(0.0, min(CANVAS_H - 1.0, float(box.get("y", 0.0))))
    w = max(1.0, min(CANVAS_W - x, float(box.get("w", 1.0))))
    h = max(1.0, min(CANVAS_H - y, float(box.get("h", 1.0))))
    return {"x": x, "y": y, "w": w, "h": h}


def resolve_theme(theme: dict[str, str] | None = None, theme_path: str | None = None) -> dict[str, str]:
    merged = dict(DEFAULT_THEME)
    if theme_path:
        p = Path(theme_path).expanduser()
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                tokens = raw.get("palette", raw)
                if isinstance(tokens, dict):
                    for k, v in tokens.items():
                        if isinstance(v, str) and v.startswith("#"):
                            merged[k] = v
    if theme:
        for k, v in theme.items():
            if isinstance(v, str) and v.startswith("#"):
                merged[k] = v
    return merged


def emphasis_style(emphasis: str | None, palette: dict[str, str]) -> dict[str, Any]:
    e = (emphasis or "none").lower()
    if e in ("recommendation", "rec", "target", "positive"):
        return {
            "fill": palette["recommendation_soft"],
            "stroke": palette["recommendation"],
            "accent": palette["recommendation"],
            "ink": palette["ink"],
            "stroke_w": 1.8,
        }
    if e in ("primary", "active", "key"):
        return {
            "fill": palette["primary_soft"],
            "stroke": palette["primary"],
            "accent": palette["primary"],
            "ink": palette["ink"],
            "stroke_w": 1.8,
        }
    if e in ("scope", "focus"):
        return {
            "fill": palette["scope_soft"],
            "stroke": palette["scope"],
            "accent": palette["scope"],
            "ink": palette["ink"],
            "stroke_w": 1.8,
        }
    if e in ("risk", "alert", "negative", "tbd"):
        return {
            "fill": palette["risk_soft"],
            "stroke": palette["risk"],
            "accent": palette["risk"],
            "ink": palette["risk"],
            "stroke_w": 1.8,
        }
    if e in ("warn", "warning", "caution"):
        return {
            "fill": palette["warn_soft"],
            "stroke": palette["warn"],
            "accent": palette["warn"],
            "ink": palette["ink"],
            "stroke_w": 1.5,
        }
    if e in ("dim", "muted", "inactive"):
        return {
            "fill": palette["dim_fill"],
            "stroke": palette["border"],
            "accent": palette["dim_ink"],
            "ink": palette["dim_ink"],
            "stroke_w": 0.9,
        }
    return {
        "fill": palette["surface"],
        "stroke": palette["border"],
        "accent": palette["primary"],
        "ink": palette["ink"],
        "stroke_w": 1.0,
    }


def char_em_width(ch: str) -> float:
    code = ord(ch)
    if ch in " 　":
        return 0.40 if ch == " " else 1.00
    if code < 128:
        if ch in "ilI1.,:;'|!()[]":
            return 0.38
        if ch.isupper() or ch in "WM%&@#":
            return 0.72
        return 0.56
    return 1.02


def text_width_px(text: str, font_px: float) -> float:
    return sum(char_em_width(c) for c in str(text)) * font_px


def wrap_text_lines(text: str, max_w_px: float, font_px: float) -> list[str]:
    if not text:
        return []
    safe_w = max(max_w_px, font_px * 1.5)
    out: list[str] = []
    for para in str(text).split("\n"):
        if not para:
            out.append("")
            continue
        cur = ""
        cur_w = 0.0
        for ch in para:
            cw = char_em_width(ch) * font_px
            kinsoku_head = ch in "）)。」、.,%％"
            if cur and cur_w + cw > safe_w:
                if kinsoku_head and len(cur) >= 2:
                    out.append(cur[:-1])
                    cur = cur[-1] + ch
                    cur_w = text_width_px(cur, font_px)
                else:
                    out.append(cur)
                    cur = ch
                    cur_w = cw
            else:
                cur += ch
                cur_w += cw
        if cur:
            out.append(cur)
    return out


def estimate_text_block_h(
    text: str,
    max_w_px: float,
    font_px: float,
    lh: float = TYPO["line_height"],
) -> tuple[float, list[str]]:
    lines = wrap_text_lines(text, max_w_px, font_px)
    return len(lines) * font_px * lh, lines


def rect_intersection_area(r1: dict[str, float], r2: dict[str, float]) -> float:
    x1 = max(r1["x"], r2["x"])
    y1 = max(r1["y"], r2["y"])
    x2 = min(r1["x"] + r1["w"], r2["x"] + r2["w"])
    y2 = min(r1["y"] + r1["h"], r2["y"] + r2["h"])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    return (x2 - x1) * (y2 - y1)


# ===========================================================================
# AST Traversal Helpers
# ===========================================================================
def is_ast_node(obj: Any) -> bool:
    return isinstance(obj, dict) and obj.get("type") in PRIMITIVE_TYPES


def extract_cell_child_ast(cell: Any) -> dict[str, Any] | None:
    """Return nested AST node if a Matrix cell is directly a primitive AST or wraps one via `body`/`ast`."""
    if not isinstance(cell, dict):
        return None
    if cell.get("type") in PRIMITIVE_TYPES:
        return cell
    for key in ("body", "ast"):
        sub = cell.get(key)
        if is_ast_node(sub):
            return sub
    return None


def walk_ast(node: dict[str, Any], depth: int = 0) -> Iterator[tuple[dict[str, Any], int]]:
    if not isinstance(node, dict):
        return
    yield node, depth
    ntype = node.get("type")
    if ntype == "Split":
        for ch in node.get("children", []):
            if isinstance(ch, dict):
                yield from walk_ast(ch, depth + 1)
    elif ntype == "Sequence":
        for sl in node.get("slots", []):
            if isinstance(sl, dict) and is_ast_node(sl.get("body")):
                yield from walk_ast(sl["body"], depth + 1)
    elif ntype == "Hierarchy":
        for lv in node.get("levels", []):
            if isinstance(lv, dict) and is_ast_node(lv.get("body")):
                yield from walk_ast(lv["body"], depth + 1)
    elif ntype == "Matrix":
        for row in node.get("rows", []):
            if not isinstance(row, list):
                continue
            for cell in row:
                sub = extract_cell_child_ast(cell)
                if sub is not None:
                    yield from walk_ast(sub, depth + 1)


def count_tree_nodes(t_node: dict[str, Any] | None) -> int:
    if not isinstance(t_node, dict):
        return 0
    return 1 + sum(count_tree_nodes(ch) for ch in t_node.get("children", []) if isinstance(ch, dict))


def parse_aspect_ratio(ar: str | float | int | None) -> float:
    if isinstance(ar, (int, float)) and ar > 0:
        return float(ar)
    if isinstance(ar, str) and ":" in ar:
        parts = ar.split(":", 1)
        try:
            a, b = float(parts[0].strip()), float(parts[1].strip())
            if a > 0 and b > 0:
                return a / b
        except ValueError:
            pass
    return 16.0 / 9.0


def circled_num(n: int) -> str:
    if 1 <= n <= 20:
        return chr(0x2460 + n - 1)
    return str(n)
