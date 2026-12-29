"""Layer 3: Single-IR Native Editable PPTX Compiler (ZERO add_table() — rectangle tile grid).

Invariants:
  - PowerPoint native tables (slide.shapes.add_table) are STRICTLY FORBIDDEN.
    Every Matrix and TimelineGrid cell is rendered as an individual MSO_SHAPE.RECTANGLE /
    MSO_SHAPE.ROUNDED_RECTANGLE with explicit gutters (col_gap=4px, row_gap=4px, header_gap=6px).
  - Body text font sizes (top > 1.15 in) are strictly clamped to [6.6pt, 9.0pt] ([8.8px, 12.0px]).
  - Every shape coordinate is clamped inside [0, 13.3333 in] x [0, 7.5 in].
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from slide_logic.layer3_schema import (
    CANVAS_H,
    CANVAS_W,
    PX_TO_IN,
    PX_TO_PT,
    TYPO,
    clamp_body_font_px,
    clamp_rect,
    emphasis_style,
    resolve_theme,
)


def _rgb(hex_col: str):
    from pptx.dml.color import RGBColor

    h = hex_col.lstrip("#")
    if len(h) != 6:
        h = "1E293B"
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _in(px: float):
    from pptx.util import Inches

    return Inches(px * PX_TO_IN)


def _pt_body(px: float):
    from pptx.util import Pt

    return Pt(clamp_body_font_px(px) * PX_TO_PT)


def _add_rect(
    slide,
    box: dict[str, float],
    fill_hex: str | None,
    stroke_hex: str | None = None,
    stroke_pt: float = 0.8,
    rounded: bool = False,
    radius: float = 0.03,
    dash: bool = False,
):
    from pptx.enum.dml import MSO_LINE_DASH_STYLE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Pt

    b = clamp_rect(box)
    stype = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(stype, _in(b["x"]), _in(b["y"]), _in(b["w"]), _in(b["h"]))
    sh.shadow.inherit = False
    if rounded and len(sh.adjustments) > 0:
        sh.adjustments[0] = radius
    if fill_hex is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = _rgb(fill_hex)
    if stroke_hex is None or stroke_pt <= 0:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = _rgb(stroke_hex)
        sh.line.width = Pt(stroke_pt)
        if dash:
            sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return sh


def _add_textbox(
    slide,
    box: dict[str, float],
    lines: list[str],
    font_px: float,
    color_hex: str,
    bold: bool = False,
    align: str = "left",
    valign: str = "top",
    is_body: bool = True,
    pad_lr_px: float = 2.0,
    pad_tb_px: float = 1.0,
):
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Pt

    b = clamp_rect(box)
    tb = slide.shapes.add_textbox(_in(b["x"]), _in(b["y"]), _in(b["w"]), _in(b["h"]))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = _in(pad_lr_px)
    tf.margin_right = _in(pad_lr_px)
    tf.margin_top = _in(pad_tb_px)
    tf.margin_bottom = _in(pad_tb_px)
    anchor_map = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}
    tf.vertical_anchor = anchor_map.get(valign, MSO_ANCHOR.TOP)
    align_map = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
    pa = align_map.get(align, PP_ALIGN.LEFT)
    font_pt = (clamp_body_font_px(font_px) * PX_TO_PT) if is_body else (font_px * PX_TO_PT)
    for i, ln in enumerate(lines or [""]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = pa
        p.space_before = Pt(0)
        p.space_after = Pt(0)
        run = p.add_run()
        run.text = str(ln)
        run.font.size = Pt(font_pt)
        run.font.bold = bold
        run.font.color.rgb = _rgb(color_hex)
    return tb


def _add_arrow_line(
    slide,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color_hex: str,
    width_pt: float = 1.4,
    with_head: bool = True,
):
    from pptx.enum.shapes import MSO_CONNECTOR
    from pptx.oxml.ns import qn
    from pptx.oxml.xmlchemy import OxmlElement
    from pptx.util import Pt

    x1c = max(0.0, min(CANVAS_W, x1))
    y1c = max(0.0, min(CANVAS_H, y1))
    x2c = max(0.0, min(CANVAS_W, x2))
    y2c = max(0.0, min(CANVAS_H, y2))
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, _in(x1c), _in(y1c), _in(x2c), _in(y2c))
    conn.line.color.rgb = _rgb(color_hex)
    conn.line.width = Pt(width_pt)
    if with_head:
        ln = conn._element.spPr.find(qn("a:ln"))
        if ln is None:
            ln = OxmlElement("a:ln")
            conn._element.spPr.append(ln)
        tail = OxmlElement("a:tailEnd")
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
        ln.append(tail)
    return conn


def _emit_node_pptx(slide, node: dict[str, Any], palette: dict[str, str]) -> None:
    from pptx.enum.shapes import MSO_SHAPE

    nt = node["type"]

    if nt == "Card":
        b = node["box"]
        st = emphasis_style(node.get("emphasis"), palette)
        _add_rect(slide, b, st["fill"], st["stroke"], stroke_pt=st["stroke_w"] * PX_TO_PT, rounded=True, radius=0.025)
        if node.get("emphasis") not in (None, "none", "dim"):
            _add_rect(slide, {"x": b["x"], "y": b["y"], "w": 3.5, "h": b["h"]}, st["accent"], None, 0.0)
        pk = node["packed"]
        px = b["x"] + node["pad_x"]
        py = b["y"] + node["pad_y"]
        iw = max(24.0, b["w"] - 2.0 * node["pad_x"])

        if pk["title_lines"]:
            _add_textbox(slide, {"x": px, "y": py, "w": iw, "h": max(16.0, pk["title_h"] + 2.0)}, pk["title_lines"], pk["title_font_px"], st["ink"], bold=True)
        if node.get("badge"):
            bd = str(node["badge"])
            bw = max(32.0, len(bd) * 9.5 + 12.0)
            bx = b["x"] + b["w"] - node["pad_x"] - bw
            _add_rect(slide, {"x": bx, "y": py, "w": bw, "h": 16.0}, st["accent"], None, 0.0, rounded=True, radius=0.4)
            _add_textbox(slide, {"x": bx, "y": py, "w": bw, "h": 16.0}, [bd], 8.8, "#FFFFFF", bold=True, align="center", valign="middle", pad_lr_px=1.0, pad_tb_px=0.0)
        if pk["kpi_block"]:
            kb = pk["kpi_block"]
            ky = py + kb["y_off"]
            _add_rect(slide, {"x": px, "y": ky, "w": iw, "h": kb["h"]}, palette["surface"], st["stroke"], stroke_pt=0.7, rounded=True, radius=0.05)
            _add_textbox(slide, {"x": px, "y": ky, "w": iw, "h": kb["h"]}, [kb["kpi"]], kb["font_px"], st["accent"], bold=True, align="center", valign="middle")
        if pk["lead_lines"]:
            _add_textbox(slide, {"x": px, "y": py + pk["lead_y"], "w": iw, "h": max(16.0, len(pk["lead_lines"]) * pk["lead_font_px"] * 1.35 + 2.0)}, pk["lead_lines"], pk["lead_font_px"], palette["ink"], bold=True)
        for sb in pk["section_blocks"]:
            sy = py + sb["y_off"]
            sst = emphasis_style(sb.get("emphasis"), palette)
            s_fill = sst["fill"] if sb.get("emphasis") not in (None, "none") else "#FFFFFF"
            _add_rect(slide, {"x": px, "y": sy, "w": iw, "h": sb["h"]}, s_fill, palette["border"], stroke_pt=0.6, rounded=True, radius=0.03)
            _add_rect(slide, {"x": px, "y": sy, "w": 3.0, "h": sb["h"]}, sst["accent"], None, 0.0)
            sx = px + sb["pad"] + 3.0
            sw = max(20.0, iw - 2.0 * sb["pad"] - 4.0)
            if sb["heading_lines"]:
                _add_textbox(slide, {"x": sx, "y": sy + sb["pad"] - 1.0, "w": sw, "h": max(14.0, sb["heading_h"] + 2.0)}, sb["heading_lines"], sb["heading_font_px"], sst["ink"], bold=True, pad_lr_px=1.0, pad_tb_px=0.0)
            if sb.get("metric"):
                mt = str(sb["metric"])
                mw = max(30.0, len(mt) * 7.5 + 10.0)
                mx = px + iw - sb["pad"] - mw
                _add_rect(slide, {"x": mx, "y": sy + sb["pad"] - 1.0, "w": mw, "h": 14.0}, sst["accent"], None, 0.0, rounded=True, radius=0.15)
                _add_textbox(slide, {"x": mx, "y": sy + sb["pad"] - 1.0, "w": mw, "h": 14.0}, [mt], 8.8, "#FFFFFF", bold=True, align="center", valign="middle", pad_lr_px=1.0, pad_tb_px=0.0)
            if sb["detail_lines"]:
                dy = sy + sb["pad"] + (sb["heading_h"] + 2.0 if sb["heading_h"] else 0.0)
                dh = max(12.0, sb["h"] - (dy - sy) - 2.0)
                _add_textbox(slide, {"x": sx, "y": dy, "w": sw, "h": dh}, sb["detail_lines"], sb["detail_font_px"], palette["muted"], pad_lr_px=1.0, pad_tb_px=0.0)
        for bb in pk["bullet_blocks"]:
            _add_textbox(slide, {"x": px, "y": py + bb["y_off"], "w": iw, "h": max(12.0, bb["h"] + 2.0)}, bb["lines"], pk["font_px"], palette["ink"], pad_lr_px=1.0, pad_tb_px=0.0)
        if pk["note_lines"]:
            _add_textbox(slide, {"x": px, "y": py + pk["note_y"], "w": iw, "h": max(12.0, len(pk["note_lines"]) * pk["note_font_px"] * 1.32 + 2.0)}, pk["note_lines"], pk["note_font_px"], palette["muted"], pad_lr_px=1.0, pad_tb_px=0.0)
        if pk["footer_block"]:
            fb = pk["footer_block"]
            fst = emphasis_style(fb.get("emphasis"), palette)
            fy = py + fb["y_off"]
            _add_rect(slide, {"x": px, "y": fy, "w": iw, "h": fb["h"]}, fst["accent"], None, 0.0, rounded=True, radius=0.05)
            txt = (f"{fb['label']}: " if fb.get("label") else "") + " ".join(fb.get("lines", []))
            _add_textbox(slide, {"x": px + 6.0, "y": fy, "w": max(20.0, iw - 12.0), "h": fb["h"]}, [txt], fb["font_px"], "#FFFFFF", bold=True, valign="middle", pad_lr_px=2.0, pad_tb_px=0.0)

    elif nt == "Matrix":
        # STRICTLY NO add_table()! Render every header & cell as an individual rectangle shape.
        b = node["box"]
        if node.get("title"):
            _add_textbox(slide, {"x": b["x"], "y": b["y"], "w": b["w"], "h": 20.0}, [str(node["title"])], 11.0, palette["primary"], bold=True)
        hf = node.get("header_font_px", 10.0)
        for h in node.get("headers", []):
            hb = h["box"]
            he = h.get("emphasis", "none")
            hfill = palette["recommendation"] if he == "recommendation" else (palette["surface_alt"] if he == "dim" else palette["primary"])
            htxt = palette["muted"] if he == "dim" else "#FFFFFF"
            _add_rect(slide, hb, hfill, hfill, stroke_pt=0.5, rounded=True, radius=0.03)
            _add_textbox(slide, hb, h["lines"], hf, htxt, bold=True, align="center", valign="middle", pad_lr_px=3.0, pad_tb_px=1.0)

        cf = node.get("font_px", 10.0)
        for cell in node.get("cells", []):
            cb = cell["box"]
            ce = cell.get("emphasis", "none")
            st = emphasis_style(ce, palette)
            if ce in (None, "none"):
                cfill = "#FFFFFF" if cell["r0"] % 2 == 0 else palette["surface"]
                cstroke = palette["border"]
                sw_pt = 0.65
            else:
                cfill = st["fill"]
                cstroke = st["stroke"]
                sw_pt = 1.6 if ce in ("recommendation", "risk", "scope", "primary") else 0.8
            _add_rect(slide, cb, cfill, cstroke, stroke_pt=sw_pt, rounded=True, radius=0.03)
            if ce in ("recommendation", "risk", "scope", "primary"):
                _add_rect(slide, {"x": cb["x"], "y": cb["y"], "w": 3.0, "h": cb["h"]}, st["accent"], None, 0.0)
            if cell.get("child_ir") is not None:
                _emit_node_pptx(slide, cell["child_ir"], palette)
            elif cell.get("lines"):
                is_mark_only = bool(cell.get("mark")) and not cell.get("text")
                align = "center" if is_mark_only else "left"
                ink = st["ink"] if ce not in (None, "none") else palette["ink"]
                _add_textbox(slide, cb, cell["lines"], cf, ink, bold=(cell["c0"] == 0 or is_mark_only), align=align, valign="middle", pad_lr_px=6.0, pad_tb_px=2.0)

        if node.get("footer_note"):
            fn = node["footer_note"]
            _add_textbox(slide, fn["box"], [fn["text"]], fn["font_px"], palette["muted"])

    elif nt == "Cycle":
        c = node["center"]
        ell = slide.shapes.add_shape(MSO_SHAPE.OVAL, _in(c["x"] - node["rx"]), _in(c["y"] - node["ry"]), _in(node["rx"] * 2.0), _in(node["ry"] * 2.0))
        ell.fill.background()
        ell.line.color.rgb = _rgb(palette["border_strong"])
        from pptx.enum.dml import MSO_LINE_DASH_STYLE
        from pptx.util import Pt

        ell.line.width = Pt(1.0)
        ell.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        if node.get("center_label"):
            _add_textbox(slide, {"x": c["x"] - 54.0, "y": c["y"] - 12.0, "w": 108.0, "h": 24.0}, [node["center_label"]], 9.5, palette["primary"], bold=True, align="center", valign="middle")
        nds = node["nodes"]
        if node.get("directed", True):
            import math

            for i in range(len(nds)):
                a = nds[i]["box"]
                b = nds[(i + 1) % len(nds)]["box"]
                ax, ay = a["x"] + a["w"] / 2.0, a["y"] + a["h"] / 2.0
                bx, by = b["x"] + b["w"] / 2.0, b["y"] + b["h"] / 2.0
                dx, dy = bx - ax, by - ay
                dist = math.hypot(dx, dy) or 1.0
                ux, uy = dx / dist, dy / dist
                _add_arrow_line(slide, ax + ux * (a["w"] * 0.36), ay + uy * (a["h"] * 0.52), bx - ux * (b["w"] * 0.38), by - uy * (b["h"] * 0.55), palette["primary"], width_pt=1.5, with_head=True)
        for nd in nds:
            nb = nd["box"]
            st = emphasis_style(nd.get("emphasis"), palette)
            _add_rect(slide, nb, st["fill"], st["stroke"], stroke_pt=st["stroke_w"] * PX_TO_PT, rounded=True, radius=0.08)
            _add_textbox(slide, nb, nd["lines"], nd["font_px"], st["ink"], bold=True, align="center", valign="middle", pad_lr_px=3.0, pad_tb_px=2.0)

    elif nt == "Hierarchy":
        b = node["box"]
        if node.get("title"):
            _add_textbox(slide, {"x": b["x"], "y": b["y"], "w": b["w"], "h": 20.0}, [str(node["title"])], 11.0, palette["primary"], bold=True)
        for lv in node.get("levels", []):
            st = emphasis_style(lv.get("emphasis"), palette)
            ob = clamp_rect(lv["outer_box"])
            if lv.get("poly"):
                sh = slide.shapes.add_shape(MSO_SHAPE.TRAPEZOID, _in(ob["x"]), _in(ob["y"]), _in(ob["w"]), _in(ob["h"]))
                sh.shadow.inherit = False
                if len(sh.adjustments) > 0:
                    # Match SVG trapezoid top-base ratio: python-pptx adjustment = (1 - top_ratio) / 2
                    tr = float(lv.get("top_ratio", 0.5))
                    sh.adjustments[0] = max(0.0, min(0.5, (1.0 - tr) / 2.0))
                sh.fill.solid()
                sh.fill.fore_color.rgb = _rgb(st["fill"])
                sh.line.color.rgb = _rgb(st["stroke"])
                from pptx.util import Pt

                sh.line.width = Pt(st["stroke_w"] * PX_TO_PT)
            else:
                _add_rect(slide, ob, st["fill"], st["stroke"], stroke_pt=st["stroke_w"] * PX_TO_PT, rounded=True, radius=0.03)
            lb = lv["box"]
            if lv.get("body"):
                _add_textbox(slide, {"x": lb["x"], "y": lb["y"] + 2.0, "w": lb["w"], "h": 18.0}, lv["lbl_lines"][:1], lv["lbl_font_px"], st["ink"], bold=True, align="center", valign="middle")
                _emit_node_pptx(slide, lv["body"], palette)
            else:
                lines = lv["lbl_lines"][:2] + (lv["sub_lines"][:1] if lv.get("sub_lines") else [])
                _add_textbox(slide, lb, lines, lv["lbl_font_px"], st["ink"], bold=True, align="center", valign="middle")
        if node.get("waterline_y") is not None:
            wy = node["waterline_y"]
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            from pptx.enum.shapes import MSO_CONNECTOR
            from pptx.util import Pt

            conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, _in(b["x"]), _in(wy), _in(b["x"] + b["w"]), _in(wy))
            conn.line.color.rgb = _rgb(palette["scope"])
            conn.line.width = Pt(1.2)
            conn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            if node.get("waterline_label"):
                _add_textbox(slide, {"x": b["x"] + b["w"] - 180.0, "y": wy - 16.0, "w": 176.0, "h": 15.0}, [node["waterline_label"]], 9.0, palette["scope"], bold=True, align="right")

    elif nt == "Sequence":
        for i, sl in enumerate(node.get("slots", [])):
            hb = clamp_rect(sl["header_box"])
            st = emphasis_style(sl.get("emphasis"), palette)
            hfill = st["accent"] if sl.get("emphasis") not in (None, "none", "dim") else palette["primary"]
            if sl.get("emphasis") == "dim":
                hfill = palette["surface_alt"]
            htxt = palette["muted"] if sl.get("emphasis") == "dim" else "#FFFFFF"
            stype = MSO_SHAPE.PENTAGON if (node.get("variant") == "chevron" and i == 0) else (MSO_SHAPE.CHEVRON if node.get("variant") == "chevron" else MSO_SHAPE.ROUNDED_RECTANGLE)
            sh = slide.shapes.add_shape(stype, _in(hb["x"]), _in(hb["y"]), _in(hb["w"]), _in(hb["h"]))
            sh.shadow.inherit = False
            sh.fill.solid()
            sh.fill.fore_color.rgb = _rgb(hfill)
            sh.line.fill.background()
            _add_textbox(slide, hb, sl["title_lines"][:2], sl["title_font_px"], htxt, bold=True, align="center", valign="middle", pad_lr_px=12.0, pad_tb_px=2.0)
            if sl.get("body"):
                _emit_node_pptx(slide, sl["body"], palette)

    elif nt == "TimelineGrid":
        # STRICTLY NO add_table()! Every period header, lane label, grid cell, and bar is an individual rectangle.
        b = node["box"]
        if node.get("title"):
            _add_textbox(slide, {"x": b["x"], "y": b["y"], "w": b["w"], "h": 20.0}, [str(node["title"])], 11.0, palette["primary"], bold=True)
        cb = node["corner_box"]
        _add_rect(slide, cb, palette["primary"], None, 0.0, rounded=True, radius=0.03)
        _add_textbox(slide, cb, ["領域 / 工程"], 9.8, "#FFFFFF", bold=True, align="center", valign="middle")
        for p in node.get("periods", []):
            _add_rect(slide, p["box"], palette["primary"], None, 0.0, rounded=True, radius=0.03)
            _add_textbox(slide, p["box"], [p["label"]], p["font_px"], "#FFFFFF", bold=True, align="center", valign="middle")
        for li, lane in enumerate(node.get("lanes", [])):
            lb = lane["label_box"]
            _add_rect(slide, lb, palette["surface_alt"], palette["border"], stroke_pt=0.7, rounded=True, radius=0.03)
            _add_textbox(slide, lb, lane["label_lines"], lane["font_px"], palette["ink"], bold=True, align="center", valign="middle", pad_lr_px=4.0)
            for gc in lane["grid_cells"]:
                gfill = "#FFFFFF" if li % 2 == 0 else palette["surface"]
                _add_rect(slide, gc, gfill, palette["border"], stroke_pt=0.5, rounded=True, radius=0.02)
            for bar in lane["bars"]:
                bst = emphasis_style(bar.get("emphasis"), palette)
                _add_rect(slide, bar["box"], bst["accent"], None, 0.0, rounded=True, radius=0.08)
                _add_textbox(slide, bar["box"], bar["lines"], bar["font_px"], "#FFFFFF", bold=True, align="left", valign="middle", pad_lr_px=5.0, pad_tb_px=1.0)
            for ms in lane["milestones"]:
                mx, my = ms["x"], ms["y"]
                dm = slide.shapes.add_shape(MSO_SHAPE.DIAMOND, _in(mx - 6.0), _in(my - 6.0), _in(12.0), _in(12.0))
                dm.fill.solid()
                dm.fill.fore_color.rgb = _rgb(palette["risk"])
                dm.line.fill.background()
                if ms.get("label"):
                    _add_textbox(slide, {"x": max(0.0, mx - 96.0), "y": my - 8.0, "w": 88.0, "h": 16.0}, [ms["label"]], ms["font_px"], palette["risk"], bold=True, align="right", valign="middle")

    elif nt == "Tree":
        b = node["box"]
        if node.get("title"):
            _add_textbox(slide, {"x": b["x"], "y": b["y"], "w": b["w"], "h": 20.0}, [str(node["title"])], 11.0, palette["primary"], bold=True)
        for e in node.get("edges", []):
            pts = e["points"]
            for i in range(len(pts) - 1):
                _add_arrow_line(slide, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], palette["border_strong"], width_pt=1.0, with_head=False)
        for nd in node.get("nodes", []):
            nb = nd["box"]
            st = emphasis_style(nd.get("emphasis"), palette)
            _add_rect(slide, nb, st["fill"], st["stroke"], stroke_pt=st["stroke_w"] * PX_TO_PT, rounded=True, radius=0.06)
            lines = nd["label_lines"] + (nd["sub_lines"] if nd.get("sub_lines") else [])
            _add_textbox(slide, nb, lines, nd["font_px"], st["ink"], bold=True, align="center", valign="middle", pad_lr_px=4.0, pad_tb_px=2.0)

    elif nt == "Chart":
        b = node["box"]
        pb = node["plot_box"]
        _add_rect(slide, b, palette["surface"], palette["border"], stroke_pt=0.7, rounded=True, radius=0.025)
        if node.get("title"):
            t_str = f"{node['title']} ({node['unit']})" if node.get("unit") else str(node["title"])
            _add_textbox(slide, {"x": b["x"] + 10.0, "y": b["y"] + 4.0, "w": b["w"] - 20.0, "h": 18.0}, [t_str], 10.8, palette["primary"], bold=True)
        if len(node.get("legend", [])) >= 2:
            lx = pb["x"]
            ly = b["y"] + (28.0 if node.get("title") else 8.0)
            for lg in node["legend"]:
                _add_rect(slide, {"x": lx, "y": ly + 2.0, "w": 10.0, "h": 8.0}, lg["color"], None, 0.0)
                lw = max(36.0, len(lg["name"]) * 9.5 + 8.0)
                _add_textbox(slide, {"x": lx + 12.0, "y": ly, "w": lw, "h": 14.0}, [lg["name"]], node["lbl_font_px"], palette["muted"])
                lx += 14.0 + lw + 6.0
        for yt in node.get("y_ticks", []):
            _add_arrow_line(slide, pb["x"], yt["y"], pb["x"] + pb["w"], yt["y"], palette["border"], width_pt=0.5, with_head=False)
            _add_textbox(slide, {"x": max(0.0, pb["x"] - 44.0), "y": yt["y"] - 7.0, "w": 38.0, "h": 14.0}, [yt["label"]], node["val_font_px"], palette["muted"], align="right", valign="middle")
        _add_arrow_line(slide, pb["x"], pb["y"] + pb["h"], pb["x"] + pb["w"], pb["y"] + pb["h"], palette["border_strong"], width_pt=1.0, with_head=False)
        _add_arrow_line(slide, pb["x"], pb["y"], pb["x"], pb["y"] + pb["h"], palette["border_strong"], width_pt=0.9, with_head=False)
        for xl in node.get("x_labels", []):
            _add_textbox(slide, {"x": xl["x"] - 44.0, "y": pb["y"] + pb["h"] + 4.0, "w": 88.0, "h": 18.0}, [xl["label"]], node["lbl_font_px"], palette["ink"], align="center")
        for bar in node.get("bars", []):
            _add_rect(slide, {"x": bar["x"], "y": bar["y"], "w": bar["w"], "h": bar["h"]}, bar["color"], None, 0.0)
            if bar.get("label"):
                ty = max(0.0, bar["y"] - 14.0) if node.get("variant") == "bar" else bar["y"]
                th = 14.0 if node.get("variant") == "bar" else bar["h"]
                tcol = palette["ink"] if node.get("variant") == "bar" else "#FFFFFF"
                _add_textbox(slide, {"x": bar["x"] - 8.0, "y": ty, "w": bar["w"] + 16.0, "h": th}, [bar["label"]], node["val_font_px"], tcol, bold=True, align="center", valign="middle")
        for ln in node.get("lines", []):
            pts = ln["points"]
            for i in range(len(pts) - 1):
                _add_arrow_line(slide, pts[i]["x"], pts[i]["y"], pts[i + 1]["x"], pts[i + 1]["y"], ln["color"], width_pt=1.8, with_head=False)
            for p in pts:
                ov = slide.shapes.add_shape(MSO_SHAPE.OVAL, _in(p["x"] - 3.5), _in(p["y"] - 3.5), _in(7.0), _in(7.0))
                ov.fill.solid()
                ov.fill.fore_color.rgb = _rgb(ln["color"])
                ov.line.fill.background()
                _add_textbox(slide, {"x": p["x"] - 20.0, "y": max(0.0, p["y"] - 16.0), "w": 40.0, "h": 14.0}, [p["label"]], node["val_font_px"], palette["ink"], align="center")
        for pt in node.get("points", []):
            r = pt["r"]
            ov = slide.shapes.add_shape(MSO_SHAPE.OVAL, _in(pt["x"] - r), _in(pt["y"] - r), _in(2 * r), _in(2 * r))
            ov.fill.solid()
            ov.fill.fore_color.rgb = _rgb(pt["color"])
            ov.line.fill.background()
            if pt.get("label"):
                _add_textbox(slide, {"x": pt["x"] + r + 2.0, "y": pt["y"] - 8.0, "w": 90.0, "h": 16.0}, [pt["label"]], node["lbl_font_px"], palette["ink"], valign="middle")
        if node.get("callout"):
            co = node["callout"]
            _add_textbox(slide, {"x": max(0.0, co["x"] - 64.0), "y": max(0.0, co["y"] - 14.0), "w": 128.0, "h": 16.0}, [co["label"]], node["val_font_px"], palette["recommendation"], bold=True, align="center")

    elif nt == "AssetSlot":
        b = node["box"]
        mb = clamp_rect(node["media_box"])
        if node.get("title"):
            _add_textbox(slide, {"x": b["x"], "y": b["y"], "w": b["w"], "h": 20.0}, [str(node["title"])], 10.8, palette["primary"], bold=True)
        img_path = node.get("image_path")
        if img_path and Path(str(img_path)).exists():
            slide.shapes.add_picture(str(img_path), _in(mb["x"]), _in(mb["y"]), _in(mb["w"]), _in(mb["h"]))
        else:
            _add_rect(slide, mb, palette["surface_alt"], palette["border_strong"], stroke_pt=1.0, rounded=True, radius=0.025, dash=True)
            _add_arrow_line(slide, mb["x"], mb["y"], mb["x"] + mb["w"], mb["y"] + mb["h"], palette["border"], width_pt=0.6, with_head=False)
            _add_arrow_line(slide, mb["x"] + mb["w"], mb["y"], mb["x"], mb["y"] + mb["h"], palette["border"], width_pt=0.6, with_head=False)
            tag = f"[{node.get('asset_kind', 'asset').upper()} / {node.get('aspect_ratio', '16:9')}]"
            _add_textbox(slide, mb, [tag], 10.0, palette["muted"], bold=True, align="center", valign="middle")
        if node.get("cap_lines"):
            _add_textbox(slide, node["cap_box"], node["cap_lines"], node["cap_font_px"], palette["muted"], align="center")

    elif nt == "Split":
        for ch in node.get("children", []):
            _emit_node_pptx(slide, ch, palette)
        for cn in node.get("connectors", []):
            x, y = cn["x"], cn["y"]
            if cn["direction"] == "right":
                sh = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, _in(max(0.0, x - 7.0)), _in(max(0.0, y - 10.0)), _in(14.0), _in(20.0))
                sh.rotation = 90.0
            else:
                sh = slide.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, _in(max(0.0, x - 10.0)), _in(max(0.0, y - 6.0)), _in(20.0), _in(12.0))
                sh.rotation = 180.0
            sh.fill.solid()
            sh.fill.fore_color.rgb = _rgb(palette["primary"])
            sh.line.fill.background()


def _emit_overlays_pptx(slide, overlays: list[dict[str, Any]], palette: dict[str, str]) -> None:
    from pptx.enum.shapes import MSO_SHAPE

    for ov in overlays:
        ot = ov["type"]
        role = ov.get("semantic_role", "scope")
        col = palette.get(role, palette["scope"])
        fpx = ov.get("font_px", TYPO["body_min_px"])
        if ot == "focus_frame":
            b = clamp_rect(ov["box"])
            _add_rect(slide, b, None, col, stroke_pt=1.6, rounded=True, radius=0.02, dash=True)
            if ov.get("label"):
                lbl = str(ov["label"])
                lw = max(48.0, len(lbl) * 9.5 + 14.0)
                ly = max(2.0, b["y"] - 14.0)
                _add_rect(slide, {"x": b["x"], "y": ly, "w": lw, "h": 15.0}, col, None, 0.0, rounded=True, radius=0.12)
                _add_textbox(slide, {"x": b["x"], "y": ly, "w": lw, "h": 15.0}, [lbl], fpx, "#FFFFFF", bold=True, align="center", valign="middle", pad_lr_px=1.0, pad_tb_px=0.0)
        elif ot == "return_arrow":
            pts = ov["points"]
            for i in range(len(pts) - 1):
                _add_arrow_line(slide, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, width_pt=1.4, with_head=(i == len(pts) - 2))
            if ov.get("label"):
                mx = (pts[1][0] + pts[2][0]) / 2.0
                _add_textbox(slide, {"x": max(0.0, mx - 80.0), "y": max(0.0, pts[1][1] - 15.0), "w": 160.0, "h": 14.0}, [ov["label"]], fpx, col, bold=True, align="center")
        elif ot == "side_arrow":
            _add_arrow_line(slide, ov["x"], ov["y1"], ov["x"], ov["y2"], col, width_pt=1.8, with_head=True)
            if ov.get("label"):
                my = (ov["y1"] + ov["y2"]) / 2.0
                tb = _add_textbox(slide, {"x": max(0.0, ov["x"] - 36.0), "y": max(0.0, my - 10.0), "w": 72.0, "h": 18.0}, [ov["label"]], fpx, col, bold=True, align="center", valign="middle")
                tb.rotation = 270.0
        elif ot == "callout":
            b = clamp_rect(ov["box"])
            _add_rect(slide, b, palette.get(role + "_soft", palette["risk_soft"]), col, stroke_pt=1.2, rounded=True, radius=0.06)
            _add_textbox(slide, b, ov.get("lines", [ov.get("text", "")]), fpx, col, bold=True, valign="middle", pad_lr_px=5.0, pad_tb_px=2.0)
        elif ot == "index_badge":
            b = clamp_rect(ov["box"])
            ov_sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, _in(b["x"]), _in(b["y"]), _in(b["w"]), _in(b["h"]))
            ov_sh.shadow.inherit = False
            ov_sh.fill.solid()
            ov_sh.fill.fore_color.rgb = _rgb(col)
            from pptx.util import Pt

            ov_sh.line.color.rgb = _rgb("#FFFFFF")
            ov_sh.line.width = Pt(1.0)
            _add_textbox(slide, b, [ov["label"]], fpx, "#FFFFFF", bold=True, align="center", valign="middle", pad_lr_px=0.0, pad_tb_px=0.0)


def render_deck_pptx(
    layout_irs: list[dict[str, Any]],
    output_path: str | Path,
    theme: dict[str, str] | None = None,
) -> Path:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    prs.slide_width = Inches(CANVAS_W * PX_TO_IN)
    prs.slide_height = Inches(CANVAS_H * PX_TO_IN)
    blank = prs.slide_layouts[6]

    for ir in layout_irs:
        palette = resolve_theme(theme or ir.get("theme"))
        slide = prs.slides.add_slide(blank)
        # Background
        _add_rect(slide, {"x": 0.0, "y": 0.0, "w": CANVAS_W, "h": CANVAS_H}, palette["bg"], None, 0.0)
        hdr = ir["header"]
        tb, lb = hdr["title_box"], hdr["lead_box"]
        # Title (1 line strict, 20px Bold)
        _add_textbox(slide, tb, [hdr["title"]], TYPO["title_px"], palette["primary"], bold=True, valign="middle", is_body=False)
        _add_rect(slide, {"x": tb["x"], "y": tb["y"] + tb["h"] + 2.0, "w": tb["w"], "h": 2.0}, palette["primary"], None, 0.0)
        # Lead (<= 2 lines strict, 13px SemiBold)
        _add_rect(slide, lb, palette["primary_soft"], palette["border"], stroke_pt=0.6, rounded=True, radius=0.03)
        _add_rect(slide, {"x": lb["x"], "y": lb["y"], "w": 4.0, "h": lb["h"]}, palette["primary"], None, 0.0)
        _add_textbox(slide, {"x": lb["x"] + 10.0, "y": lb["y"], "w": lb["w"] - 18.0, "h": lb["h"]}, hdr["lead_lines"][:2], TYPO["lead_px"], palette["ink"], bold=True, valign="middle", is_body=False)
        # Body IR + Overlays
        _emit_node_pptx(slide, ir["root"], palette)
        _emit_overlays_pptx(slide, ir.get("overlays", []), palette)

    out_p = Path(output_path).expanduser()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_p))
    return out_p.resolve()


def audit_pptx(pptx_path: str | Path) -> dict[str, Any]:
    """Read back a compiled .pptx and audit table_count, bounds, body font range, and header line counts."""
    from pptx import Presentation

    prs = Presentation(str(pptx_path))
    w_in = prs.slide_width / 914400.0
    h_in = prs.slide_height / 914400.0
    tol = 0.02

    table_count = 0
    out_of_bounds: list[dict[str, Any]] = []
    body_pts: list[float] = []
    title_max_lines = 0
    lead_max_lines = 0

    for si, slide in enumerate(prs.slides):
        for sh in slide.shapes:
            if getattr(sh, "has_table", False):
                table_count += 1
            left = sh.left / 914400.0
            top = sh.top / 914400.0
            right = (sh.left + sh.width) / 914400.0
            bottom = (sh.top + sh.height) / 914400.0
            if left < -tol or top < -tol or right > w_in + tol or bottom > h_in + tol:
                out_of_bounds.append({
                    "slide": si + 1,
                    "name": sh.name,
                    "left": round(left, 3),
                    "top": round(top, 3),
                    "right": round(right, 3),
                    "bottom": round(bottom, 3),
                })
            if getattr(sh, "has_text_frame", False):
                tf = sh.text_frame
                non_empty_paras = [p for p in tf.paragraphs if p.text.strip()]
                if top < 0.50:
                    title_max_lines = max(title_max_lines, len(non_empty_paras))
                elif top < 1.15:
                    lead_max_lines = max(lead_max_lines, len(non_empty_paras))
                else:
                    for p in tf.paragraphs:
                        for r in p.runs:
                            if r.text.strip() and r.font.size is not None:
                                body_pts.append(round(r.font.size.pt, 2))

    min_body_pt = min(body_pts) if body_pts else 0.0
    max_body_pt = max(body_pts) if body_pts else 0.0
    passed = (
        table_count == 0
        and len(out_of_bounds) == 0
        and (not body_pts or (6.59 <= min_body_pt and max_body_pt <= 9.01))
        and title_max_lines <= 1
        and lead_max_lines <= 2
    )
    return {
        "slide_count": len(prs.slides),
        "table_count": table_count,
        "out_of_bounds_count": len(out_of_bounds),
        "out_of_bounds": out_of_bounds,
        "min_body_pt": min_body_pt,
        "max_body_pt": max_body_pt,
        "title_max_lines": title_max_lines,
        "lead_max_lines": lead_max_lines,
        "passed": passed,
    }


def compile_slides(
    slides_ast: list[dict[str, Any]],
    output_dir: str,
    formats: list[str] | None = None,
    deck_name: str = "slides",
    theme: dict[str, str] | None = None,
    theme_path: str | None = None,
    allow_fail: bool = False,
) -> dict[str, Any]:
    """Solve, enforce allow_fail gate, compile SVG/HTML/PPTX from single Layout IR, and audit PPTX."""
    from slide_logic.layer3_render_svg import render_deck_html, render_slide_svg
    from slide_logic.layer3_solver import lint_and_solve_slide

    fmts = [f.lower() for f in (formats or ["svg", "html", "pptx"])]
    resolved_theme = resolve_theme(theme=theme, theme_path=theme_path)
    out_dir = Path(output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    solved = [lint_and_solve_slide(s, theme=resolved_theme) for s in slides_ast]
    verdicts = [r["verdict"] for r in solved]
    failing = [
        {"slide_index": i + 1, "slide_id": slides_ast[i].get("id", f"slide_{i+1}"), "issues": r["issues"]}
        for i, r in enumerate(solved)
        if r["verdict"] == "FAIL"
    ]
    if failing and not allow_fail:
        codes = ", ".join(f"slide {f['slide_index']}: {[x['code'] for x in f['issues'] if x['severity']=='error']}" for f in failing)
        raise ValueError(f"Compilation blocked because allow_fail=False and {len(failing)} slide(s) FAIL lint: {codes}")

    layout_irs = [r["layout_ir"] for r in solved]
    titles = [str(s.get("title", f"Slide {i+1}")) for i, s in enumerate(slides_ast)]
    svgs = [render_slide_svg(ir, theme=resolved_theme) for ir in layout_irs]

    svg_paths: list[str] = []
    if "svg" in fmts:
        for i, svg in enumerate(svgs):
            sp = out_dir / f"slide_{i+1:02d}.svg"
            sp.write_text(svg, encoding="utf-8")
            svg_paths.append(str(sp.resolve()))

    html_path: str | None = None
    if "html" in fmts:
        hp = out_dir / f"{deck_name}_preview.html"
        hp.write_text(render_deck_html(svgs, titles, verdicts=verdicts, deck_name=deck_name), encoding="utf-8")
        html_path = str(hp.resolve())

    pptx_path: str | None = None
    pptx_audit: dict[str, Any] | None = None
    if "pptx" in fmts:
        pp = out_dir / f"{deck_name}.pptx"
        resolved_pp = render_deck_pptx(layout_irs, pp, theme=resolved_theme)
        pptx_path = str(resolved_pp)
        pptx_audit = audit_pptx(resolved_pp)

    return {
        "slide_count": len(slides_ast),
        "verdicts": verdicts,
        "svg_paths": svg_paths,
        "html_path": html_path,
        "pptx_path": pptx_path,
        "pptx_audit": pptx_audit,
        "metrics": [r["metrics"] for r in solved],
    }
