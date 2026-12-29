"""Layer 3: Single-IR SVG & self-contained HTML deck renderer.

Pure deterministic Python — NO layout recalculation; renders only layout_ir coordinates.
"""

from __future__ import annotations

import html
import math
from typing import Any

from slide_logic.layer3_schema import (
    CANVAS_H,
    CANVAS_W,
    TYPO,
    clamp_body_font_px,
    emphasis_style,
    resolve_theme,
)

FONT_STACK = "'Hiragino Sans','Yu Gothic','Meiryo',-apple-system,BlinkMacSystemFont,sans-serif"


def _esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def _svg_text_lines(
    lines: list[str],
    x: float,
    y: float,
    font_px: float,
    fill: str,
    anchor: str = "start",
    weight: str = "400",
    lh: float = 1.30,
) -> str:
    if not lines:
        return ""
    step = font_px * lh
    parts = [f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{fill}" font-size="{font_px:.1f}" font-weight="{weight}" font-family="{FONT_STACK}">']
    for i, ln in enumerate(lines):
        dy = "0" if i == 0 else f"{step:.1f}"
        parts.append(f'<tspan x="{x:.1f}" dy="{dy}">{_esc(ln)}</tspan>')
    parts.append("</text>")
    return "".join(parts)


def _svg_chevron_points(box: dict[str, float], is_first: bool, is_last: bool) -> str:
    x, y, w, h = box["x"], box["y"], box["w"], box["h"]
    tip = min(16.0, w * 0.10)
    my = y + h / 2.0
    if is_first:
        pts = [(x, y), (x + w - tip, y), (x + w, my), (x + w - tip, y + h), (x, y + h)]
    elif is_last:
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x + tip, my)]
    else:
        pts = [(x, y), (x + w - tip, y), (x + w, my), (x + w - tip, y + h), (x, y + h), (x + tip, my)]
    return " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)


def _emit_node_svg(node: dict[str, Any], palette: dict[str, str]) -> str:
    nt = node["type"]
    parts: list[str] = []

    if nt == "Card":
        b = node["box"]
        st = emphasis_style(node.get("emphasis"), palette)
        parts.append(f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="4" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="{st["stroke_w"]:.1f}"/>')
        if node.get("emphasis") not in (None, "none", "dim"):
            parts.append(f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="3.5" height="{b["h"]:.1f}" rx="1.5" fill="{st["accent"]}"/>')
        pk = node["packed"]
        px = b["x"] + node["pad_x"]
        py = b["y"] + node["pad_y"]
        iw = b["w"] - 2.0 * node["pad_x"]

        if pk["title_lines"]:
            t_fpx = clamp_body_font_px(pk["title_font_px"])
            parts.append(_svg_text_lines(pk["title_lines"], px, py + t_fpx, t_fpx, st["ink"], weight="700", lh=1.28))
        if node.get("badge"):
            bd = str(node["badge"])
            bw = max(32.0, len(bd) * 9.5 + 12.0)
            bx = b["x"] + b["w"] - node["pad_x"] - bw
            parts.append(f'<rect x="{bx:.1f}" y="{py:.1f}" width="{bw:.1f}" height="16" rx="8" fill="{st["accent"]}"/>')
            parts.append(f'<text x="{bx + bw/2:.1f}" y="{py + 11.5:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="8.8" font-weight="700" font-family="{FONT_STACK}">{_esc(bd)}</text>')
        if pk["kpi_block"]:
            kb = pk["kpi_block"]
            ky = py + kb["y_off"]
            parts.append(f'<rect x="{px:.1f}" y="{ky:.1f}" width="{iw:.1f}" height="{kb["h"]:.1f}" rx="3" fill="{palette["surface"]}" stroke="{st["stroke"]}" stroke-width="0.9"/>')
            parts.append(f'<text x="{px + iw/2:.1f}" y="{ky + 20.5:.1f}" text-anchor="middle" fill="{st["accent"]}" font-size="{clamp_body_font_px(kb["font_px"]):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(kb["kpi"])}</text>')
        if pk["lead_lines"]:
            lf = clamp_body_font_px(pk["lead_font_px"])
            parts.append(_svg_text_lines(pk["lead_lines"], px, py + pk["lead_y"] + lf, lf, palette["ink"], weight="600", lh=1.32))
        for sb in pk["section_blocks"]:
            sy = py + sb["y_off"]
            sst = emphasis_style(sb.get("emphasis"), palette)
            s_fill = sst["fill"] if sb.get("emphasis") not in (None, "none") else "#FFFFFF"
            parts.append(f'<rect x="{px:.1f}" y="{sy:.1f}" width="{iw:.1f}" height="{sb["h"]:.1f}" rx="3" fill="{s_fill}" stroke="{palette["border"]}" stroke-width="0.8"/>')
            parts.append(f'<rect x="{px:.1f}" y="{sy:.1f}" width="3" height="{sb["h"]:.1f}" rx="1" fill="{sst["accent"]}"/>')
            sx = px + sb["pad"] + 3.0
            hf = clamp_body_font_px(sb["heading_font_px"])
            if sb["heading_lines"]:
                parts.append(_svg_text_lines(sb["heading_lines"], sx, sy + sb["pad"] + hf, hf, sst["ink"], weight="700", lh=1.26))
            if sb.get("metric"):
                mt = str(sb["metric"])
                mw = max(30.0, len(mt) * 7.5 + 10.0)
                mx = px + iw - sb["pad"] - mw
                parts.append(f'<rect x="{mx:.1f}" y="{sy + sb["pad"] - 1:.1f}" width="{mw:.1f}" height="14" rx="2" fill="{sst["accent"]}"/>')
                parts.append(f'<text x="{mx + mw/2:.1f}" y="{sy + sb["pad"] + 9.2:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="8.8" font-weight="700" font-family="{FONT_STACK}">{_esc(mt)}</text>')
            if sb["detail_lines"]:
                df = clamp_body_font_px(sb["detail_font_px"])
                dy0 = sy + sb["pad"] + (sb["heading_h"] + 3.0 if sb["heading_h"] else 0.0) + df
                parts.append(_svg_text_lines(sb["detail_lines"], sx, dy0, df, palette["muted"], lh=1.30))
        bf = clamp_body_font_px(pk["font_px"])
        for bb in pk["bullet_blocks"]:
            parts.append(_svg_text_lines(bb["lines"], px, py + bb["y_off"] + bf, bf, palette["ink"], lh=TYPO["line_height"]))
        if pk["note_lines"]:
            nf = clamp_body_font_px(pk["note_font_px"])
            parts.append(_svg_text_lines(pk["note_lines"], px, py + pk["note_y"] + nf, nf, palette["muted"], lh=1.28))
        if pk["footer_block"]:
            fb = pk["footer_block"]
            fst = emphasis_style(fb.get("emphasis"), palette)
            fy = py + fb["y_off"]
            parts.append(f'<rect x="{px:.1f}" y="{fy:.1f}" width="{iw:.1f}" height="{fb["h"]:.1f}" rx="3" fill="{fst["accent"]}"/>')
            ff = clamp_body_font_px(fb["font_px"])
            fx = px + 8.0
            if fb.get("label"):
                parts.append(f'<text x="{fx:.1f}" y="{fy + fb["h"]/2 + ff*0.35:.1f}" fill="#FFFFFF" font-size="{ff:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(fb["label"])}:</text>')
                fx += fb["label_w"]
            if fb.get("lines"):
                parts.append(_svg_text_lines(fb["lines"], fx, fy + (fb["h"] - len(fb["lines"]) * ff * 1.25) / 2.0 + ff * 0.9, ff, "#FFFFFF", weight="500", lh=1.25))

    elif nt == "Matrix":
        b = node["box"]
        if node.get("title"):
            parts.append(f'<text x="{b["x"]:.1f}" y="{b["y"] + 14:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(11.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["title"])}</text>')
        hf = clamp_body_font_px(node.get("header_font_px", 10.0))
        for h in node.get("headers", []):
            hb = h["box"]
            he = h.get("emphasis", "none")
            hfill = palette["recommendation"] if he == "recommendation" else (palette["surface_alt"] if he == "dim" else palette["primary"])
            htxt = palette["muted"] if he == "dim" else "#FFFFFF"
            parts.append(f'<rect x="{hb["x"]:.1f}" y="{hb["y"]:.1f}" width="{hb["w"]:.1f}" height="{hb["h"]:.1f}" rx="2" fill="{hfill}" stroke="{hfill}" stroke-width="0.6"/>')
            cy = hb["y"] + (hb["h"] - len(h["lines"]) * hf * 1.24) / 2.0 + hf * 0.9
            parts.append(_svg_text_lines(h["lines"], hb["x"] + hb["w"] / 2.0, cy, hf, htxt, anchor="middle", weight="700", lh=1.24))

        cf = clamp_body_font_px(node.get("font_px", 10.0))
        for cell in node.get("cells", []):
            cb = cell["box"]
            ce = cell.get("emphasis", "none")
            st = emphasis_style(ce, palette)
            if ce in (None, "none"):
                cfill = "#FFFFFF" if cell["r0"] % 2 == 0 else palette["surface"]
                cstroke = palette["border"]
                sw = 0.8
            else:
                cfill = st["fill"]
                cstroke = st["stroke"]
                sw = 1.6 if ce in ("recommendation", "risk", "scope", "primary") else 0.9
            parts.append(f'<rect x="{cb["x"]:.1f}" y="{cb["y"]:.1f}" width="{cb["w"]:.1f}" height="{cb["h"]:.1f}" rx="2" fill="{cfill}" stroke="{cstroke}" stroke-width="{sw:.1f}"/>')
            if ce in ("recommendation", "risk", "scope", "primary"):
                parts.append(f'<rect x="{cb["x"]:.1f}" y="{cb["y"]:.1f}" width="3" height="{cb["h"]:.1f}" rx="1" fill="{st["accent"]}"/>')
            if cell.get("child_ir") is not None:
                parts.append(_emit_node_svg(cell["child_ir"], palette))
            else:
                if cell.get("lines"):
                    is_mark_only = bool(cell.get("mark")) and not cell.get("text")
                    anchor = "middle" if is_mark_only else "start"
                    tx = cb["x"] + cb["w"] / 2.0 if is_mark_only else cb["x"] + 7.0
                    lh = 1.26
                    ty = cb["y"] + (cb["h"] - len(cell["lines"]) * cf * lh) / 2.0 + cf * 0.9
                    ink = st["ink"] if ce not in (None, "none") else palette["ink"]
                    parts.append(_svg_text_lines(cell["lines"], tx, ty, cf, ink, anchor=anchor, weight="700" if (cell["c0"] == 0 or is_mark_only) else "400", lh=lh))
        if node.get("footer_note"):
            fn = node["footer_note"]
            fnb = fn["box"]
            parts.append(f'<text x="{fnb["x"]:.1f}" y="{fnb["y"] + fn["font_px"]:.1f}" fill="{palette["muted"]}" font-size="{clamp_body_font_px(fn["font_px"]):.1f}" font-family="{FONT_STACK}">{_esc(fn["text"])}</text>')

    elif nt == "Cycle":
        c = node["center"]
        parts.append(f'<ellipse cx="{c["x"]:.1f}" cy="{c["y"]:.1f}" rx="{node["rx"]:.1f}" ry="{node["ry"]:.1f}" fill="none" stroke="{palette["border_strong"]}" stroke-width="1.2" stroke-dasharray="4 3"/>')
        if node.get("center_label"):
            parts.append(f'<text x="{c["x"]:.1f}" y="{c["y"] + 3:.1f}" text-anchor="middle" fill="{palette["primary"]}" font-size="{clamp_body_font_px(9.5):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["center_label"])}</text>')
        nds = node["nodes"]
        if node.get("directed", True):
            for i in range(len(nds)):
                a = nds[i]["box"]
                b = nds[(i + 1) % len(nds)]["box"]
                ax, ay = a["x"] + a["w"] / 2.0, a["y"] + a["h"] / 2.0
                bx, by = b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0
                dx, dy = bx - ax, by - ay
                dist = math.hypot(dx, dy) or 1.0
                ux, uy = dx / dist, dy / dist
                x1, y1 = ax + ux * (a["w"] * 0.36), ay + uy * (a["h"] * 0.52)
                x2, y2 = bx - ux * (b["w"] * 0.38), by - uy * (b["h"] * 0.55)
                parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{palette["primary"]}" stroke-width="1.8" marker-end="url(#arr-primary)"/>')
        for nd in nds:
            nb = nd["box"]
            st = emphasis_style(nd.get("emphasis"), palette)
            fpx = clamp_body_font_px(nd["font_px"])
            parts.append(f'<rect x="{nb["x"]:.1f}" y="{nb["y"]:.1f}" width="{nb["w"]:.1f}" height="{nb["h"]:.1f}" rx="5" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="{st["stroke_w"]:.1f}"/>')
            ty = nb["y"] + (nb["h"] - len(nd["lines"]) * fpx * 1.25) / 2.0 + fpx * 0.9
            parts.append(_svg_text_lines(nd["lines"], nb["x"] + nb["w"] / 2.0, ty, fpx, st["ink"], anchor="middle", weight="600", lh=1.25))

    elif nt == "Hierarchy":
        b = node["box"]
        if node.get("title"):
            parts.append(f'<text x="{b["x"]:.1f}" y="{b["y"] + 14:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(11.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["title"])}</text>')
        for lv in node.get("levels", []):
            st = emphasis_style(lv.get("emphasis"), palette)
            if lv.get("poly"):
                pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in lv["poly"])
                parts.append(f'<polygon points="{pts}" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="{st["stroke_w"]:.1f}"/>')
            else:
                ob = lv["outer_box"]
                parts.append(f'<rect x="{ob["x"]:.1f}" y="{ob["y"]:.1f}" width="{ob["w"]:.1f}" height="{ob["h"]:.1f}" rx="4" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="{st["stroke_w"]:.1f}"/>')
            lb = lv["box"]
            lf = clamp_body_font_px(lv["lbl_font_px"])
            sf = clamp_body_font_px(lv["sub_font_px"])
            cx = lb["x"] + lb["w"] / 2.0
            if lv.get("body"):
                parts.append(_svg_text_lines(lv["lbl_lines"][:1], cx, lb["y"] + 15.0, lf, st["ink"], anchor="middle", weight="700", lh=1.2))
                parts.append(_emit_node_svg(lv["body"], palette))
            else:
                ty = lb["y"] + lb["h"] / 2.0 + (0.0 if not lv["sub_lines"] else -4.0)
                parts.append(_svg_text_lines(lv["lbl_lines"][:2], cx, ty + 3.0, lf, st["ink"], anchor="middle", weight="700", lh=1.2))
                if lv["sub_lines"]:
                    parts.append(_svg_text_lines(lv["sub_lines"][:1], cx, ty + 15.0, sf, palette["muted"], anchor="middle", lh=1.2))
        if node.get("waterline_y") is not None:
            wy = node["waterline_y"]
            parts.append(f'<line x1="{b["x"]:.1f}" y1="{wy:.1f}" x2="{b["x"] + b["w"]:.1f}" y2="{wy:.1f}" stroke="{palette["scope"]}" stroke-width="1.6" stroke-dasharray="6 4"/>')
            if node.get("waterline_label"):
                parts.append(f'<text x="{b["x"] + b["w"] - 4:.1f}" y="{wy - 4:.1f}" text-anchor="end" fill="{palette["scope"]}" font-size="{clamp_body_font_px(9.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["waterline_label"])}</text>')

    elif nt == "Sequence":
        slots = node.get("slots", [])
        n = len(slots)
        for i, sl in enumerate(slots):
            hb = sl["header_box"]
            st = emphasis_style(sl.get("emphasis"), palette)
            hfill = st["accent"] if sl.get("emphasis") not in (None, "none", "dim") else palette["primary"]
            if sl.get("emphasis") == "dim":
                hfill = palette["surface_alt"]
            htxt = palette["muted"] if sl.get("emphasis") == "dim" else "#FFFFFF"
            if node.get("variant") == "chevron":
                pts = _svg_chevron_points(hb, i == 0, i == n - 1)
                parts.append(f'<polygon points="{pts}" fill="{hfill}"/>')
            else:
                parts.append(f'<rect x="{hb["x"]:.1f}" y="{hb["y"]:.1f}" width="{hb["w"]:.1f}" height="{hb["h"]:.1f}" rx="4" fill="{hfill}"/>')
            tf = clamp_body_font_px(sl["title_font_px"])
            ty = hb["y"] + (hb["h"] - len(sl["title_lines"]) * tf * 1.2) / 2.0 + tf * 0.88
            parts.append(_svg_text_lines(sl["title_lines"][:2], hb["x"] + hb["w"] / 2.0, ty, tf, htxt, anchor="middle", weight="700", lh=1.2))
            if sl.get("body"):
                parts.append(_emit_node_svg(sl["body"], palette))

    elif nt == "TimelineGrid":
        b = node["box"]
        if node.get("title"):
            parts.append(f'<text x="{b["x"]:.1f}" y="{b["y"] + 14:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(11.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["title"])}</text>')
        cb = node["corner_box"]
        parts.append(f'<rect x="{cb["x"]:.1f}" y="{cb["y"]:.1f}" width="{cb["w"]:.1f}" height="{cb["h"]:.1f}" rx="2" fill="{palette["primary"]}"/>')
        parts.append(f'<text x="{cb["x"] + cb["w"]/2:.1f}" y="{cb["y"] + cb["h"]/2 + 3.5:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="{clamp_body_font_px(9.8):.1f}" font-weight="700" font-family="{FONT_STACK}">領域 / 工程</text>')
        for p in node.get("periods", []):
            pb = p["box"]
            pf = clamp_body_font_px(p["font_px"])
            parts.append(f'<rect x="{pb["x"]:.1f}" y="{pb["y"]:.1f}" width="{pb["w"]:.1f}" height="{pb["h"]:.1f}" rx="2" fill="{palette["primary"]}"/>')
            parts.append(f'<text x="{pb["x"] + pb["w"]/2:.1f}" y="{pb["y"] + pb["h"]/2 + pf*0.35:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="{pf:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(p["label"])}</text>')
        for li, lane in enumerate(node.get("lanes", [])):
            lb = lane["label_box"]
            lf = clamp_body_font_px(lane["font_px"])
            parts.append(f'<rect x="{lb["x"]:.1f}" y="{lb["y"]:.1f}" width="{lb["w"]:.1f}" height="{lb["h"]:.1f}" rx="2" fill="{palette["surface_alt"]}" stroke="{palette["border"]}" stroke-width="0.9"/>')
            ly = lb["y"] + (lb["h"] - len(lane["label_lines"]) * lf * 1.24) / 2.0 + lf * 0.9
            parts.append(_svg_text_lines(lane["label_lines"], lb["x"] + lb["w"] / 2.0, ly, lf, palette["ink"], anchor="middle", weight="700", lh=1.24))
            for gc in lane["grid_cells"]:
                gfill = "#FFFFFF" if li % 2 == 0 else palette["surface"]
                parts.append(f'<rect x="{gc["x"]:.1f}" y="{gc["y"]:.1f}" width="{gc["w"]:.1f}" height="{gc["h"]:.1f}" rx="2" fill="{gfill}" stroke="{palette["border"]}" stroke-width="0.6"/>')
            for bar in lane["bars"]:
                bb = bar["box"]
                bst = emphasis_style(bar.get("emphasis"), palette)
                bf = clamp_body_font_px(bar["font_px"])
                parts.append(f'<rect x="{bb["x"]:.1f}" y="{bb["y"]:.1f}" width="{bb["w"]:.1f}" height="{bb["h"]:.1f}" rx="3" fill="{bst["accent"]}"/>')
                parts.append(_svg_text_lines(bar["lines"], bb["x"] + 6.0, bb["y"] + bb["h"] / 2.0 + bf * 0.35, bf, "#FFFFFF", weight="600", lh=1.15))
            for ms in lane["milestones"]:
                mx, my = ms["x"], ms["y"]
                mf = clamp_body_font_px(ms["font_px"])
                parts.append(f'<polygon points="{mx:.1f},{my-6:.1f} {mx+6:.1f},{my:.1f} {mx:.1f},{my+6:.1f} {mx-6:.1f},{my:.1f}" fill="{palette["risk"]}"/>')
                parts.append(f'<text x="{mx - 8:.1f}" y="{my + 3:.1f}" text-anchor="end" fill="{palette["risk"]}" font-size="{mf:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(ms["label"])}</text>')

    elif nt == "Tree":
        b = node["box"]
        if node.get("title"):
            parts.append(f'<text x="{b["x"]:.1f}" y="{b["y"] + 14:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(11.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["title"])}</text>')
        for e in node.get("edges", []):
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in e["points"])
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{palette["border_strong"]}" stroke-width="1.3"/>')
        for nd in node.get("nodes", []):
            nb = nd["box"]
            st = emphasis_style(nd.get("emphasis"), palette)
            fpx = clamp_body_font_px(nd["font_px"])
            sfpx = clamp_body_font_px(nd["sub_font_px"])
            parts.append(f'<rect x="{nb["x"]:.1f}" y="{nb["y"]:.1f}" width="{nb["w"]:.1f}" height="{nb["h"]:.1f}" rx="4" fill="{st["fill"]}" stroke="{st["stroke"]}" stroke-width="{st["stroke_w"]:.1f}"/>')
            ty = nb["y"] + (nb["h"] - (len(nd["label_lines"]) * fpx * 1.2 + (sfpx * 1.2 if nd["sub_lines"] else 0.0))) / 2.0 + fpx * 0.9
            parts.append(_svg_text_lines(nd["label_lines"], nb["x"] + nb["w"] / 2.0, ty, fpx, st["ink"], anchor="middle", weight="700", lh=1.2))
            if nd["sub_lines"]:
                parts.append(_svg_text_lines(nd["sub_lines"], nb["x"] + nb["w"] / 2.0, ty + len(nd["label_lines"]) * fpx * 1.22, sfpx, palette["muted"], anchor="middle", lh=1.15))

    elif nt == "Chart":
        b = node["box"]
        pb = node["plot_box"]
        lf = clamp_body_font_px(node["lbl_font_px"])
        vf = clamp_body_font_px(node["val_font_px"])
        parts.append(f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="4" fill="{palette["surface"]}" stroke="{palette["border"]}" stroke-width="0.9"/>')
        if node.get("title"):
            t_str = f"{node['title']} ({node['unit']})" if node.get("unit") else str(node["title"])
            parts.append(f'<text x="{b["x"] + 12:.1f}" y="{b["y"] + 18:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(10.8):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(t_str)}</text>')
        if len(node.get("legend", [])) >= 2:
            lx = pb["x"]
            ly = b["y"] + (32.0 if node.get("title") else 12.0)
            for lg in node["legend"]:
                parts.append(f'<rect x="{lx:.1f}" y="{ly:.1f}" width="10" height="8" rx="1" fill="{lg["color"]}"/>')
                parts.append(f'<text x="{lx + 14:.1f}" y="{ly + 7.5:.1f}" fill="{palette["muted"]}" font-size="{lf:.1f}" font-family="{FONT_STACK}">{_esc(lg["name"])}</text>')
                lx += 14.0 + len(lg["name"]) * 9.5 + 16.0
        for yt in node.get("y_ticks", []):
            parts.append(f'<line x1="{pb["x"]:.1f}" y1="{yt["y"]:.1f}" x2="{pb["x"] + pb["w"]:.1f}" y2="{yt["y"]:.1f}" stroke="{palette["border"]}" stroke-width="0.6"/>')
            parts.append(f'<text x="{pb["x"] - 6:.1f}" y="{yt["y"] + 3:.1f}" text-anchor="end" fill="{palette["muted"]}" font-size="{vf:.1f}" font-family="{FONT_STACK}">{_esc(yt["label"])}</text>')
        parts.append(f'<line x1="{pb["x"]:.1f}" y1="{pb["y"] + pb["h"]:.1f}" x2="{pb["x"] + pb["w"]:.1f}" y2="{pb["y"] + pb["h"]:.1f}" stroke="{palette["border_strong"]}" stroke-width="1.2"/>')
        parts.append(f'<line x1="{pb["x"]:.1f}" y1="{pb["y"]:.1f}" x2="{pb["x"]:.1f}" y2="{pb["y"] + pb["h"]:.1f}" stroke="{palette["border_strong"]}" stroke-width="1.0"/>')
        for xl in node.get("x_labels", []):
            parts.append(f'<text x="{xl["x"]:.1f}" y="{pb["y"] + pb["h"] + 15:.1f}" text-anchor="middle" fill="{palette["ink"]}" font-size="{lf:.1f}" font-family="{FONT_STACK}">{_esc(xl["label"])}</text>')
        for bar in node.get("bars", []):
            parts.append(f'<rect x="{bar["x"]:.1f}" y="{bar["y"]:.1f}" width="{bar["w"]:.1f}" height="{bar["h"]:.1f}" rx="1.5" fill="{bar["color"]}"/>')
            if bar.get("label"):
                ty = (bar["y"] - 3.0) if node.get("variant") == "bar" else (bar["y"] + bar["h"] / 2.0 + 3.0)
                tcol = palette["ink"] if node.get("variant") == "bar" else "#FFFFFF"
                parts.append(f'<text x="{bar["x"] + bar["w"]/2:.1f}" y="{ty:.1f}" text-anchor="middle" fill="{tcol}" font-size="{vf:.1f}" font-weight="600" font-family="{FONT_STACK}">{_esc(bar["label"])}</text>')
        for ln in node.get("lines", []):
            pts = " ".join(f"{p['x']:.1f},{p['y']:.1f}" for p in ln["points"])
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{ln["color"]}" stroke-width="2.0"/>')
            for p in ln["points"]:
                parts.append(f'<circle cx="{p["x"]:.1f}" cy="{p["y"]:.1f}" r="3.5" fill="{ln["color"]}"/>')
                parts.append(f'<text x="{p["x"]:.1f}" y="{p["y"] - 7:.1f}" text-anchor="middle" fill="{palette["ink"]}" font-size="{vf:.1f}" font-family="{FONT_STACK}">{_esc(p["label"])}</text>')
        for pt in node.get("points", []):
            parts.append(f'<circle cx="{pt["x"]:.1f}" cy="{pt["y"]:.1f}" r="{pt["r"]:.1f}" fill="{pt["color"]}"/>')
            if pt.get("label"):
                parts.append(f'<text x="{pt["x"] + pt["r"] + 3:.1f}" y="{pt["y"] + 3:.1f}" fill="{palette["ink"]}" font-size="{lf:.1f}" font-family="{FONT_STACK}">{_esc(pt["label"])}</text>')
        if node.get("callout"):
            co = node["callout"]
            parts.append(f'<text x="{co["x"]:.1f}" y="{co["y"]:.1f}" text-anchor="middle" fill="{palette["recommendation"]}" font-size="{vf:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(co["label"])}</text>')

    elif nt == "AssetSlot":
        b = node["box"]
        mb = node["media_box"]
        if node.get("title"):
            parts.append(f'<text x="{b["x"]:.1f}" y="{b["y"] + 14:.1f}" fill="{palette["primary"]}" font-size="{clamp_body_font_px(10.8):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(node["title"])}</text>')
        parts.append(f'<rect x="{mb["x"]:.1f}" y="{mb["y"]:.1f}" width="{mb["w"]:.1f}" height="{mb["h"]:.1f}" rx="4" fill="{palette["surface_alt"]}" stroke="{palette["border_strong"]}" stroke-width="1.2" stroke-dasharray="5 4"/>')
        parts.append(f'<line x1="{mb["x"]:.1f}" y1="{mb["y"]:.1f}" x2="{mb["x"]+mb["w"]:.1f}" y2="{mb["y"]+mb["h"]:.1f}" stroke="{palette["border"]}" stroke-width="0.8"/>')
        parts.append(f'<line x1="{mb["x"]+mb["w"]:.1f}" y1="{mb["y"]:.1f}" x2="{mb["x"]:.1f}" y2="{mb["y"]+mb["h"]:.1f}" stroke="{palette["border"]}" stroke-width="0.8"/>')
        tag = f"[{node.get('asset_kind', 'asset').upper()} / {node.get('aspect_ratio', '16:9')}]"
        parts.append(f'<text x="{mb["x"]+mb["w"]/2:.1f}" y="{mb["y"]+mb["h"]/2 + 4:.1f}" text-anchor="middle" fill="{palette["muted"]}" font-size="{clamp_body_font_px(10.0):.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(tag)}</text>')
        if node.get("cap_lines"):
            cb = node["cap_box"]
            cf = clamp_body_font_px(node["cap_font_px"])
            parts.append(_svg_text_lines(node["cap_lines"], cb["x"] + cb["w"] / 2.0, cb["y"] + cf, cf, palette["muted"], anchor="middle", lh=1.28))

    elif nt == "Split":
        for ch in node.get("children", []):
            parts.append(_emit_node_svg(ch, palette))
        for cn in node.get("connectors", []):
            x, y = cn["x"], cn["y"]
            if cn["direction"] == "right":
                pts = f"{x-7:.1f},{y-12:.1f} {x+7:.1f},{y:.1f} {x-7:.1f},{y+12:.1f}"
            else:
                pts = f"{x-12:.1f},{y-6:.1f} {x+12:.1f},{y-6:.1f} {x:.1f},{y+7:.1f}"
            parts.append(f'<polygon points="{pts}" fill="{palette["primary"]}"/>')

    return "".join(parts)


def _emit_overlays_svg(overlays: list[dict[str, Any]], palette: dict[str, str]) -> str:
    parts: list[str] = []
    for ov in overlays:
        ot = ov["type"]
        role = ov.get("semantic_role", "scope")
        col = palette.get(role, palette["scope"])
        fpx = clamp_body_font_px(ov.get("font_px", TYPO["body_min_px"]))
        if ot == "focus_frame":
            b = ov["box"]
            parts.append(f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="4" fill="none" stroke="{col}" stroke-width="2.0" stroke-dasharray="6 4"/>')
            if ov.get("label"):
                lbl = str(ov["label"])
                lw = max(44.0, len(lbl) * 9.5 + 14.0)
                ly = max(2.0, b["y"] - 14.0)
                parts.append(f'<rect x="{b["x"]:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="15" rx="3" fill="{col}"/>')
                parts.append(f'<text x="{b["x"] + lw/2:.1f}" y="{ly + 10.8:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="{fpx:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(lbl)}</text>')
        elif ot == "return_arrow":
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in ov["points"])
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="1.8" marker-end="url(#arr-primary)"/>')
            if ov.get("label"):
                mx = (ov["points"][1][0] + ov["points"][2][0]) / 2.0
                my = ov["points"][1][1] - 4.0
                parts.append(f'<text x="{mx:.1f}" y="{my:.1f}" text-anchor="middle" fill="{col}" font-size="{fpx:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(ov["label"])}</text>')
        elif ot == "side_arrow":
            x, y1, y2 = ov["x"], ov["y1"], ov["y2"]
            parts.append(f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="2.2" marker-end="url(#arr-primary)"/>')
            if ov.get("label"):
                my = (y1 + y2) / 2.0
                parts.append(f'<text x="{x:.1f}" y="{my:.1f}" text-anchor="middle" fill="{col}" font-size="{fpx:.1f}" font-weight="700" transform="rotate(-90 {x:.1f} {my:.1f})" font-family="{FONT_STACK}">{_esc(ov["label"])}</text>')
        elif ot == "callout":
            b = ov["box"]
            parts.append(f'<rect x="{b["x"]:.1f}" y="{b["y"]:.1f}" width="{b["w"]:.1f}" height="{b["h"]:.1f}" rx="4" fill="{palette.get(role + "_soft", palette["risk_soft"])}" stroke="{col}" stroke-width="1.5"/>')
            parts.append(_svg_text_lines(ov.get("lines", [ov.get("text", "")]), b["x"] + 7.0, b["y"] + fpx + 6.0, fpx, col, weight="600", lh=1.28))
        elif ot == "index_badge":
            parts.append(f'<circle cx="{ov["cx"]:.1f}" cy="{ov["cy"]:.1f}" r="{ov["r"]:.1f}" fill="{col}" stroke="#FFFFFF" stroke-width="1.2"/>')
            parts.append(f'<text x="{ov["cx"]:.1f}" y="{ov["cy"] + 3.4:.1f}" text-anchor="middle" fill="#FFFFFF" font-size="{fpx:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(ov["label"])}</text>')
    return "".join(parts)


def render_slide_svg(layout_ir: dict[str, Any], theme: dict[str, str] | None = None) -> str:
    palette = resolve_theme(theme or layout_ir.get("theme"))
    hdr = layout_ir["header"]
    tb, lb = hdr["title_box"], hdr["lead_box"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_W:.0f} {CANVAS_H:.0f}" width="{CANVAS_W:.0f}" height="{CANVAS_H:.0f}">',
        f'<defs><marker id="arr-primary" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 1 L10 5 L0 9 z" fill="{palette["primary"]}"/></marker></defs>',
        f'<rect width="{CANVAS_W:.0f}" height="{CANVAS_H:.0f}" fill="{palette["bg"]}"/>',
        f'<rect x="{tb["x"]:.1f}" y="{tb["y"] + tb["h"] + 2:.1f}" width="{tb["w"]:.1f}" height="2" fill="{palette["primary"]}"/>',
        f'<text x="{tb["x"]:.1f}" y="{tb["y"] + 22:.1f}" fill="{palette["primary"]}" font-size="{TYPO["title_px"]:.1f}" font-weight="700" font-family="{FONT_STACK}">{_esc(hdr["title"])}</text>',
        f'<rect x="{lb["x"]:.1f}" y="{lb["y"]:.1f}" width="{lb["w"]:.1f}" height="{lb["h"]:.1f}" rx="3" fill="{palette["primary_soft"]}" stroke="{palette["border"]}" stroke-width="0.8"/>',
        f'<rect x="{lb["x"]:.1f}" y="{lb["y"]:.1f}" width="4" height="{lb["h"]:.1f}" rx="1" fill="{palette["primary"]}"/>',
        _svg_text_lines(hdr["lead_lines"][:2], lb["x"] + 12.0, lb["y"] + 17.5, TYPO["lead_px"], palette["ink"], weight="600", lh=1.28),
        _emit_node_svg(layout_ir["root"], palette),
        _emit_overlays_svg(layout_ir.get("overlays", []), palette),
        "</svg>",
    ]
    return "".join(parts)


def render_deck_html(
    svgs: list[str],
    titles: list[str],
    verdicts: list[str] | None = None,
    deck_name: str = "slides",
) -> str:
    sections = []
    for i, (svg, title) in enumerate(zip(svgs, titles)):
        vd = verdicts[i] if verdicts and i < len(verdicts) else "PASS"
        badge_cls = "ok" if vd == "PASS" else ("warn" if vd == "WARN" else "fail")
        sections.append(
            f'<section class="slide">'
            f'<div class="meta"><span class="idx">Slide {i+1}</span><span class="t">{_esc(title)}</span><span class="bd {badge_cls}">{_esc(vd)}</span></div>'
            f'<div class="canvas">{svg}</div>'
            f'</section>'
        )
    return (
        "<!DOCTYPE html><html lang='ja'><head><meta charset='UTF-8'/>"
        f"<title>{_esc(deck_name)} — Preview</title>"
        "<style>"
        "body{margin:0;padding:24px;background:#0f172a;color:#e2e8f0;font-family:-apple-system,BlinkMacSystemFont,'Hiragino Sans',sans-serif;}"
        ".wrap{max-width:1320px;margin:0 auto;}"
        "h1{margin:0 0 18px 0;font-size:18px;font-weight:700;}"
        ".slide{margin-bottom:28px;background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px;}"
        ".meta{display:flex;align-items:center;gap:10px;margin-bottom:8px;font-size:13px;}"
        ".idx{color:#94a3b8;font-weight:700;}"
        ".t{flex:1;font-weight:600;}"
        ".bd{padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;}"
        ".ok{background:#064e3b;color:#6ee7b7;}.warn{background:#78350f;color:#fcd34d;}.fail{background:#7f1d1d;color:#fca5a5;}"
        ".canvas svg{width:100%;height:auto;display:block;border-radius:4px;background:#fff;}"
        "</style></head><body><div class='wrap'>"
        f"<h1>{_esc(deck_name)} ({len(svgs)} slides)</h1>"
        + "".join(sections)
        + "</div></body></html>"
    )
