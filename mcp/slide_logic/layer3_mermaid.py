"""Layer 3: Pure-stdlib Mermaid logic diagram & plain-Japanese TL;DR exporter (`export_logic_mermaid`).

0-second startup, zero ML / zero numpy dependencies.
Converts raw memos, outlines, slide lists, or verified Layer 1/2/3 MCP outputs into:
  - A valid, syntax-sanitized Mermaid `flowchart TD|LR` diagram (always quoted labels,
    no raw HTML tags, reserved-keyword-safe unique ASCII node/subgraph IDs)
  - A plain-Japanese "つまり何？" (`tldr`) summary free of internal solver jargon
    (`σ(C)`, `Δσ(C)`, `DF-QuAD`, `QBAF`, etc.).

Supported views (`mode`):
  - `argument`  : Single-slide argument map (claim, facts, hypotheses, attacks, rebuttals, leaps, gaps)
  - `deck`      : Multi-slide argument DAG (support/attack edges, paradoxes, bottlenecks, minimal fix)
  - `hierarchy` : Bullet / outline abstraction tree (clustering subgraphs, granularity & overlap marks)
  - `flow`      : Deck story progression, topic jumps, time budget, and Main vs Appendix closure
  - `story`     : Interactive story skeleton (filled / hypothesis / empty beats, causal leaps, concerns, unassigned pool)
  - `auto`      : Deterministically infers the view from `data` keys
"""

from __future__ import annotations

import re
from collections import deque
from typing import Any

MERMAID_RESERVED_IDS: frozenset[str] = frozenset(
    {
        "end",
        "subgraph",
        "graph",
        "flowchart",
        "style",
        "class",
        "classdef",
        "click",
        "linkstyle",
        "direction",
        "default",
        "call",
        "href",
        "callback",
        "acctitle",
        "accdescr",
    }
)

VALID_MODES: frozenset[str] = frozenset({"auto", "argument", "deck", "hierarchy", "flow", "story"})
VALID_DIRECTIONS: frozenset[str] = frozenset({"TD", "LR"})

CLASS_DEFS: dict[str, str] = {
    "claimPass": "fill:#DCFCE7,stroke:#15803D,stroke-width:2px,color:#14532D",
    "claimFail": "fill:#FEE2E2,stroke:#B91C1C,stroke-width:2px,color:#7F1D1D",
    "claimNeutral": "fill:#DBEAFE,stroke:#1D4ED8,stroke-width:2px,color:#1E3A8A",
    "fact": "fill:#EFF6FF,stroke:#2563EB,stroke-width:1.5px,color:#1E3A8A",
    "hypothesis": "fill:#FEF9C3,stroke:#A16207,stroke-width:1.5px,stroke-dasharray:5 3,color:#713F12",
    "attack": "fill:#FEE2E2,stroke:#DC2626,stroke-width:1.5px,stroke-dasharray:5 3,color:#7F1D1D",
    "rebuttal": "fill:#DCFCE7,stroke:#16A34A,stroke-width:1.5px,color:#14532D",
    "gap": "fill:#FFEDD5,stroke:#C2410C,stroke-width:1.5px,stroke-dasharray:4 4,color:#7C2D12",
    "warn": "fill:#FEF3C7,stroke:#D97706,stroke-width:2px,color:#78350F",
    "appendix": "fill:#F3F4F6,stroke:#6B7280,stroke-width:1.2px,color:#374151",
    "fixTarget": "fill:#F3E8FF,stroke:#7E22CE,stroke-width:2.5px,color:#581C87",
}

_NON_ID_RE = re.compile(r"[^A-Za-z0-9_]+")
_MULTI_UNDERSCORE_RE = re.compile(r"_+")
_WS_RE = re.compile(r"\s+")

_PARADOX_JA: dict[str, str] = {
    "CIRCULAR_ARGUMENT": "循環論法（根拠がループ）",
    "DISCONNECTED_ARGUMENT": "孤立スライド（結論に未接続）",
    "EPISTEMIC_LAUNDERING": "仮説の積み上げのみ（一次根拠なし）",
    "SIGN_CONFLICT_PATH": "賛成と反対が同じ根拠から矛盾",
}


# ===========================================================================
# Sanitization & Allocation Helpers
# ===========================================================================
def sanitize_mermaid_id(raw: Any, used: set[str], prefix: str = "N") -> str:
    """Return a unique, ASCII, reserved-word-safe Mermaid identifier."""
    safe_prefix = _MULTI_UNDERSCORE_RE.sub("_", _NON_ID_RE.sub("_", str(prefix or "N"))).strip("_") or "N"
    if safe_prefix[0].isdigit():
        safe_prefix = f"P_{safe_prefix}"

    cleaned = _NON_ID_RE.sub("_", str(raw or "").strip())
    cleaned = _MULTI_UNDERSCORE_RE.sub("_", cleaned).strip("_")

    if not cleaned or cleaned[0].isdigit() or cleaned.lower() in MERMAID_RESERVED_IDS:
        base = f"{safe_prefix}_{cleaned}" if cleaned else f"{safe_prefix}_node"
    else:
        base = cleaned

    if len(base) > 32:
        base = base[:32].rstrip("_")
        if not base or base[0].isdigit() or base.lower() in MERMAID_RESERVED_IDS:
            base = f"{safe_prefix}_node"

    candidate = base
    suffix = 2
    while candidate in used or candidate.lower() in MERMAID_RESERVED_IDS:
        tail = f"_{suffix}"
        head = base[: max(1, 32 - len(tail))].rstrip("_") or safe_prefix
        candidate = f"{head}{tail}"
        suffix += 1
    used.add(candidate)
    return candidate


def sanitize_mermaid_label(text: Any, max_len: int = 44, fallback: str = "(無題)") -> str:
    """Normalize and escape arbitrary text for safe placement inside Mermaid double quotes."""
    limit = max(8, int(max_len))
    raw = str(text if text is not None else "")
    s = raw.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    s = _WS_RE.sub(" ", s).strip()
    s = (
        s.replace('"', "'")
        .replace("<", "＜")
        .replace(">", "＞")
        .replace("#", "＃")
        .replace(";", "；")
        .replace("`", "'")
        .replace("|", "｜")
        .replace("\\", "/")
    )
    if not s:
        return fallback
    if len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
        if not s:
            return fallback
    return s


def _pct(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        return int(round(float(val) * 100.0))
    except (TypeError, ValueError):
        return None


def _fmt_sec(val: Any) -> str | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        sec = int(round(float(val)))
    except (TypeError, ValueError):
        return None
    if sec < 0:
        return None
    if sec >= 60 and sec % 60 == 0:
        return f"{sec // 60}分"
    return f"{sec}秒"


def _make_one_liner(headline: str, status_label: str) -> str:
    return f"{headline} — {status_label}" if status_label else headline


def _append_styles(
    lines: list[str],
    class_assignments: list[tuple[str, str]],
    include_styles: bool,
) -> None:
    if not include_styles or not class_assignments:
        return
    used_classes: list[str] = []
    seen: set[str] = set()
    for _, cls in class_assignments:
        if cls in CLASS_DEFS and cls not in seen:
            seen.add(cls)
            used_classes.append(cls)
    for cls in used_classes:
        lines.append(f"  classDef {cls} {CLASS_DEFS[cls]}")
    for nid, cls in class_assignments:
        if cls in CLASS_DEFS:
            lines.append(f"  class {nid} {cls}")


def _invalid_response(mode: Any, error: str) -> dict[str, Any]:
    return {
        "verdict": "INVALID_INPUT",
        "error": error,
        "mode": str(mode),
        "direction": "TD",
        "tldr": {
            "headline": "",
            "status_label": "入力エラー",
            "bullet_points": [],
            "one_liner": "",
        },
        "mermaid": "",
        "mermaid_fenced": "",
        "stats": {
            "node_count": 0,
            "edge_count": 0,
            "subgraph_count": 0,
            "highlight_count": 0,
        },
        "node_id_map": {},
    }


def detect_mermaid_mode(data: dict[str, Any]) -> str | None:
    """Deterministically infer the most appropriate Mermaid view from `data` keys."""
    if "story_beats" in data:
        return "story"
    if "claim" in data and "target_slide_id" not in data and "slides" not in data:
        return "argument"
    if (
        "target_slide_id" in data
        or "slide_sigmas" in data
        or ("edges" in data and "slides" in data)
        or "deck_result" in data
    ):
        return "deck"
    if "parent" in data or ("results" in data and isinstance(data.get("results"), list)):
        return "hierarchy"
    if any(
        k in data
        for k in (
            "slides",
            "slide_texts",
            "main_deck",
            "jumps",
            "flow_result",
            "budget_result",
            "integrity_result",
        )
    ):
        return "flow"
    return None


# ===========================================================================
# View 1: Argument (Single-Slide QBAF)
# ===========================================================================
def _plain_deficiency_text(d: dict[str, Any]) -> str:
    dtype = str(d.get("type") or "")
    delta = d.get("delta_sigma")
    pt = _pct(delta)
    gain = f"（補うと説得力が約 +{pt}pt 改善見込み）" if pt is not None and pt > 0 else ""
    target = str(d.get("target") or "").strip()
    if dtype == "UNDEFEATED_ATTACK":
        return f"未回答の反論「{target}」への対策が必要{gain}"
    if dtype == "MISSING_PILLAR":
        return f"必須論点「{target}」を支える根拠が不足{gain}"
    if dtype == "MISSING_WARRANT":
        return f"項目「{target}」から結論へのつなぎ（因果）が欠落{gain}"
    if dtype == "WEAK_EVIDENCE":
        return f"根拠が未検証の仮説のみのため定量データ補強が必要{gain}"
    detail = str(d.get("detail") or dtype or "要確認項目").strip()
    detail = detail.replace("σ(C)", "説得力").replace("Δσ", "改善幅")
    return f"{detail}{gain}"


def _build_argument_view(
    data: dict[str, Any],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    claim_raw = str(data.get("claim") or "").strip()
    verdict = str(data.get("verdict") or "").upper()
    sigma_pct = _pct(data.get("sigma_claim"))
    th_pct = _pct(data.get("pass_threshold", 0.70)) or 70

    claim_nid = sanitize_mermaid_id("CLAIM", used, prefix="C")
    node_id_map["CLAIM"] = claim_nid
    score_suffix = f" ({sigma_pct}/100)" if sigma_pct is not None else ""
    claim_base = claim_raw or "(主張未指定)"
    if claim_base.startswith(("結論:", "結論：")):
        claim_text = f"{claim_base}{score_suffix}"
    else:
        claim_text = f"結論: {claim_base}{score_suffix}"
    claim_lbl = sanitize_mermaid_label(claim_text, max_len=max_label_len + 8)
    lines.append(f'  {claim_nid}(["{claim_lbl}"])')

    if verdict == "PASS":
        class_assignments.append((claim_nid, "claimPass"))
    elif verdict == "FAIL":
        class_assignments.append((claim_nid, "claimFail"))
    else:
        class_assignments.append((claim_nid, "claimNeutral"))

    nodes_emitted = 1
    edges_emitted = 0
    highlight_count = 0

    raw_items = list(data.get("items") or [])
    norm_items: list[dict[str, Any]] = []
    for idx, it in enumerate(raw_items):
        if isinstance(it, str):
            item_dict: dict[str, Any] = {"id": f"item_{idx}", "text": it, "role": "support", "evidence_type": "qualitative"}
        elif isinstance(it, dict):
            item_dict = dict(it)
            item_dict.setdefault("id", f"item_{idx}")
        else:
            continue
        raw_id = str(item_dict["id"])
        if raw_id in node_id_map:
            raw_id = f"{raw_id}_{idx}"
        nid = sanitize_mermaid_id(raw_id, used, prefix="I")
        item_dict["_raw_id"] = str(item_dict["id"])
        item_dict["_nid"] = nid
        node_id_map[raw_id] = nid
        norm_items.append(item_dict)

    raw_to_nid: dict[str, str] = {}
    for item_dict in norm_items:
        raw_to_nid.setdefault(item_dict["_raw_id"], item_dict["_nid"])

    fact_cnt = 0
    hyp_cnt = 0
    attack_cnt = 0
    rebutted_targets: set[str] = set()
    rebuttal_cnt = 0
    leap_cnt = 0
    noise_cnt = 0

    for item_dict in norm_items:
        nid = item_dict["_nid"]
        text = str(item_dict.get("text") or item_dict.get("_raw_id"))
        role = str(item_dict.get("role") or item_dict.get("role_override") or "support").strip().lower()
        ev = str(item_dict.get("evidence_type") or "qualitative").strip().lower()
        rebuts_raw = str(item_dict.get("rebuts") or item_dict.get("rebuts_override") or "").strip()

        if role == "support" and ev == "hypothesis":
            badge, cls, arrow, edge_lbl = "[仮説] ", "hypothesis", "-.->", "仮説"
            dst = claim_nid
            hyp_cnt += 1
            highlight_count += 1
        elif role == "support" and ev == "quantitative":
            badge, cls, arrow, edge_lbl = "[定量] ", "fact", "-->", "根拠"
            dst = claim_nid
            fact_cnt += 1
        elif role == "support":
            badge, cls, arrow, edge_lbl = "[定性] ", "fact", "-->", "根拠"
            dst = claim_nid
            fact_cnt += 1
        elif role == "attack":
            badge, cls, arrow, edge_lbl = "[懸念] ", "attack", "-.->", "反論"
            dst = claim_nid
            attack_cnt += 1
            highlight_count += 1
        elif role == "rebuttal":
            badge, cls, arrow = "[対策] ", "rebuttal", "-->"
            rebuttal_cnt += 1
            if rebuts_raw and rebuts_raw in raw_to_nid and raw_to_nid[rebuts_raw] != nid:
                dst = raw_to_nid[rebuts_raw]
                edge_lbl = "反論に回答"
                rebutted_targets.add(rebuts_raw)
            else:
                dst = claim_nid
                edge_lbl = "補足"
        elif role == "leap":
            badge, cls, arrow, edge_lbl = "[飛躍] ", "warn", "-.->", "因果不足"
            dst = claim_nid
            leap_cnt += 1
            highlight_count += 1
        else:
            badge, cls, arrow, edge_lbl = "[関連薄] ", "appendix", "-.->", "要整理"
            dst = claim_nid
            noise_cnt += 1
            highlight_count += 1

        lbl = sanitize_mermaid_label(f"{badge}{text}", max_len=max_label_len)
        lines.append(f'  {nid}["{lbl}"]')
        class_assignments.append((nid, cls))
        lines.append(f'  {nid} {arrow}|"{edge_lbl}"| {dst}')
        nodes_emitted += 1
        edges_emitted += 1

    missing_pillars = list(data.get("missing_pillars") or [])
    for idx, mp in enumerate(missing_pillars):
        mp_label = mp.get("label") or mp.get("pillar") if isinstance(mp, dict) else str(mp)
        gid = sanitize_mermaid_id(f"GAP_{idx}", used, prefix="G")
        node_id_map[f"GAP_{idx}"] = gid
        lbl = sanitize_mermaid_label(f"[不足論点] {mp_label}", max_len=max_label_len)
        lines.append(f'  {gid}["{lbl}"]')
        class_assignments.append((gid, "gap"))
        lines.append(f'  {gid} -.->|"不足"| {claim_nid}')
        nodes_emitted += 1
        edges_emitted += 1
        highlight_count += 1

    _append_styles(lines, class_assignments, include_styles)

    # Plain-Japanese TL;DR
    claim_short = sanitize_mermaid_label(claim_raw or "(主張未指定)", max_len=40)
    headline = f"つまり：{claim_short}"
    if verdict == "PASS" and sigma_pct is not None:
        status_label = f"言い切れる（説得力 {sigma_pct}/100）"
    elif verdict == "PASS":
        status_label = "言い切れる"
    elif verdict == "FAIL" and sigma_pct is not None:
        status_label = f"要補強（説得力 {sigma_pct}/100・目安 {th_pct} 未満）"
    elif verdict == "FAIL":
        status_label = "要補強（根拠・反論対策が不足）"
    else:
        status_label = "論点マップ（未採点）"

    bullets: list[str] = []
    bullets.append(f"根拠の内訳：確認済み {fact_cnt} 件 / 仮説 {hyp_cnt} 件")
    if attack_cnt > 0:
        unrebutted = max(0, attack_cnt - len(rebutted_targets))
        bullets.append(f"懸念・反論：{attack_cnt} 件（うち未回答 {unrebutted} 件・対策 {rebuttal_cnt} 件）")
    if leap_cnt > 0 or missing_pillars or noise_cnt > 0:
        parts = []
        if missing_pillars:
            parts.append(f"不足論点 {len(missing_pillars)} 件")
        if leap_cnt:
            parts.append(f"因果の飛躍 {leap_cnt} 件")
        if noise_cnt:
            parts.append(f"関連の薄い項目 {noise_cnt} 件")
        bullets.append("整理ポイント：" + "・".join(parts))

    defs = list(data.get("deficiencies") or [])
    if defs:
        bullets.append("最優先の穴：" + _plain_deficiency_text(defs[0]))
    elif verdict == "FAIL":
        bullets.append("最優先の穴：未回答の反論対策または定量根拠の追加が必要です")
    elif not bullets:
        bullets.append("論点を構造化しました。")

    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, 0, highlight_count, node_id_map, lines, tldr


# ===========================================================================
# View 2: Deck Argument DAG
# ===========================================================================
def _build_deck_view(
    data: dict[str, Any],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    deck_res = data.get("deck_result") if isinstance(data.get("deck_result"), dict) else {}
    fix_res = data.get("fix_result") if isinstance(data.get("fix_result"), dict) else {}

    def _pick(key: str, default: Any = None) -> Any:
        if key in data and data[key] is not None:
            return data[key]
        if key in deck_res and deck_res[key] is not None:
            return deck_res[key]
        return default

    target_id = str(_pick("target_slide_id", "")).strip()
    verdict = str(_pick("verdict", "")).upper()
    pass_th = float(_pick("pass_threshold", 0.70))
    th_pct = int(round(pass_th * 100.0))
    sigma_target_pct = _pct(_pick("sigma_target"))
    slide_sigmas: dict[str, Any] = dict(_pick("slide_sigmas", {}) or {})
    paradoxes: list[dict[str, Any]] = list(_pick("paradoxes", []) or [])
    bottlenecks: dict[str, Any] = dict(_pick("bottlenecks", {}) or {})
    top_bn = str(bottlenecks.get("top_bottleneck_slide") or "").strip()
    laundering = bool(_pick("laundering_detected", False))
    edge_sem = dict(_pick("edge_semantics", {}) or {})
    flagged_pairs: set[tuple[str, str]] = {
        (str(fe.get("src", "")), str(fe.get("dst", "")))
        for fe in (edge_sem.get("flagged_edges") or [])
        if isinstance(fe, dict)
    }

    min_fixes: list[dict[str, Any]] = list(
        data.get("minimal_fixes") if data.get("minimal_fixes") is not None else (fix_res.get("minimal_fixes") or [])
    )
    fix_slide_ids: set[str] = {str(f.get("slide_id", "")).strip() for f in min_fixes if isinstance(f, dict) and f.get("slide_id")}

    paradox_slide_ids: set[str] = set()
    paradox_types: list[str] = []
    for p in paradoxes:
        if not isinstance(p, dict):
            continue
        pt = str(p.get("type") or p.get("code") or "").strip()
        if pt and pt not in paradox_types:
            paradox_types.append(pt)
        for key in ("slide_id", "slide_ids", "slides", "nodes"):
            val = p.get(key)
            if isinstance(val, str) and val.strip():
                paradox_slide_ids.add(val.strip())
            elif isinstance(val, list):
                for x in val:
                    if str(x).strip():
                        paradox_slide_ids.add(str(x).strip())

    raw_slides = list(_pick("slides", []) or [])
    if not raw_slides and slide_sigmas:
        raw_slides = [{"id": sid, "claim": sid} for sid in slide_sigmas.keys()]

    if not target_id and raw_slides:
        last_s = raw_slides[-1]
        target_id = str(last_s.get("id") or last_s.get("slide_id") or "") if isinstance(last_s, dict) else str(last_s)

    slide_claims: dict[str, str] = {}
    nodes_emitted = 0
    highlight_count = 0

    for idx, s in enumerate(raw_slides):
        if isinstance(s, dict):
            sid = str(s.get("id") or s.get("slide_id") or f"S{idx + 1}")
            claim = str(s.get("claim") or s.get("title") or sid)
        else:
            sid = f"S{idx + 1}"
            claim = str(s)
        slide_claims[sid] = claim
        nid = sanitize_mermaid_id(sid, used, prefix="S")
        node_id_map[sid] = nid
        spct = _pct(slide_sigmas.get(sid))
        score_txt = f" ({spct}/100)" if spct is not None else ""

        if sid == target_id:
            lbl = sanitize_mermaid_label(f"★最終結論 {sid}: {claim}{score_txt}", max_len=max_label_len + 10)
            lines.append(f'  {nid}(["{lbl}"])')
            if verdict == "PASS":
                class_assignments.append((nid, "claimPass"))
            elif verdict == "FAIL":
                class_assignments.append((nid, "claimFail"))
            else:
                class_assignments.append((nid, "claimNeutral"))
        elif sid in fix_slide_ids:
            lbl = sanitize_mermaid_label(f"[最短修正] {sid}: {claim}{score_txt}", max_len=max_label_len + 6)
            lines.append(f'  {nid}["{lbl}"]')
            class_assignments.append((nid, "fixTarget"))
            highlight_count += 1
        elif sid == top_bn or sid in paradox_slide_ids:
            lbl = sanitize_mermaid_label(f"[要確認] {sid}: {claim}{score_txt}", max_len=max_label_len + 6)
            lines.append(f'  {nid}["{lbl}"]')
            class_assignments.append((nid, "warn"))
            highlight_count += 1
        else:
            lbl = sanitize_mermaid_label(f"{sid}: {claim}{score_txt}", max_len=max_label_len + 4)
            lines.append(f'  {nid}["{lbl}"]')
            if sid in slide_sigmas:
                try:
                    cls = "fact" if float(slide_sigmas[sid]) >= pass_th else "hypothesis"
                except (TypeError, ValueError):
                    cls = "fact"
            else:
                cls = "fact"
            class_assignments.append((nid, cls))
        nodes_emitted += 1

    raw_edges = list(_pick("edges", []) or [])
    edges_emitted = 0
    for e in raw_edges:
        if not isinstance(e, dict):
            continue
        src = str(e.get("src", "")).strip()
        dst = str(e.get("dst", "")).strip()
        if src not in node_id_map or dst not in node_id_map:
            continue
        snid, dnid = node_id_map[src], node_id_map[dst]
        kind = str(e.get("kind") or "support").strip().lower()
        if kind == "attack":
            lines.append(f'  {snid} -.->|"反論"| {dnid}')
        elif (src, dst) in flagged_pairs:
            lines.append(f'  {snid} ==>|"根拠(関連弱)"| {dnid}')
            highlight_count += 1
        else:
            lines.append(f'  {snid} -->|"根拠"| {dnid}')
        edges_emitted += 1

    _append_styles(lines, class_assignments, include_styles)

    target_claim_short = sanitize_mermaid_label(slide_claims.get(target_id, target_id or "(未指定)"), max_len=36)
    headline = f"つまり：{target_claim_short}（全{len(raw_slides)}枚の論証連鎖）"
    if verdict == "PASS" and sigma_target_pct is not None:
        status_label = f"最終結論は妥当（説得力 {sigma_target_pct}/100）"
    elif verdict == "PASS":
        status_label = "最終結論は妥当"
    elif verdict == "FAIL" and sigma_target_pct is not None:
        status_label = f"要修正（説得力 {sigma_target_pct}/100・目安 {th_pct} 未満）"
    elif verdict == "FAIL":
        status_label = "要修正（構造エラーまたは根拠不足）"
    else:
        status_label = "論証チェーン図（未採点）"

    bullets: list[str] = []
    p_labels = [_PARADOX_JA.get(pt, pt) for pt in paradox_types]
    if laundering and "EPISTEMIC_LAUNDERING" not in paradox_types:
        p_labels.append(_PARADOX_JA["EPISTEMIC_LAUNDERING"])
    if p_labels:
        bullets.append("検出した構造リスク：" + "・".join(p_labels))
    if flagged_pairs:
        bullets.append(f"つながりが弱い根拠矢印：{len(flagged_pairs)} 本")
    if top_bn:
        bullets.append(f"最大の弱点スライド：{top_bn}（{sanitize_mermaid_label(slide_claims.get(top_bn, top_bn), max_len=28)}）")
    if min_fixes:
        cost = fix_res.get("total_cost", len(min_fixes))
        fix_summary = "、".join(
            f"{f.get('slide_id', '?')}" for f in min_fixes[:3] if isinstance(f, dict)
        )
        bullets.append(f"最短修正（コスト {cost}）：{fix_summary} を補強")
    elif not bullets:
        bullets.append(f"スライド {len(raw_slides)} 枚・矢印 {edges_emitted} 本のつながりに重大な矛盾は見当たりません。")

    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, 0, highlight_count, node_id_map, lines, tldr


# ===========================================================================
# View 3: Hierarchy (lint_slide / lint_outline / raw parent+items)
# ===========================================================================
def _node_status_badge(status: str) -> tuple[str, str, int]:
    st = status.lower()
    if st == "too_concrete":
        return "[細かすぎ] ", "warn", 1
    if st == "too_abstract":
        return "[広すぎ] ", "gap", 1
    return "", "fact", 0


def _build_hierarchy_outline(
    results: list[dict[str, Any]],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    nodes_emitted = 0
    edges_emitted = 0
    highlight_count = 0
    status_counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    text_to_nid: dict[str, str] = {}

    for r_idx, res in enumerate(results):
        if not isinstance(res, dict):
            continue
        parent = str(res.get("parent") or f"セクション{r_idx + 1}").strip()
        p_path = str(res.get("path") or parent)
        p_status = str(res.get("status") or "").upper()
        if p_status in status_counts:
            status_counts[p_status] += 1

        if parent in text_to_nid and r_idx > 0:
            p_nid = text_to_nid[parent]
        else:
            p_nid = sanitize_mermaid_id(f"SEC_{r_idx}", used, prefix="H")
            node_id_map[p_path] = p_nid
            text_to_nid.setdefault(parent, p_nid)
            lbl = sanitize_mermaid_label(parent, max_len=max_label_len)
            lines.append(f'  {p_nid}(["{lbl}"])')
            cls = "claimFail" if p_status == "FAIL" else ("warn" if p_status == "WARN" else "claimPass" if p_status == "PASS" else "claimNeutral")
            class_assignments.append((p_nid, cls))
            nodes_emitted += 1
            if p_status in ("WARN", "FAIL"):
                highlight_count += 1

        nsum = list(res.get("nodes_summary") or [])
        items_list = nsum if nsum else [{"text": str(x), "status": "ok"} for x in (res.get("items") or [])]
        for c_idx, it in enumerate(items_list):
            if not isinstance(it, dict):
                continue
            ctext = str(it.get("text") or "").strip()
            cstatus = str(it.get("status") or "ok")
            if ctext in text_to_nid and text_to_nid[ctext] != p_nid:
                c_nid = text_to_nid[ctext]
            else:
                c_nid = sanitize_mermaid_id(f"IT_{r_idx}_{c_idx}", used, prefix="T")
                node_id_map[f"{p_path}::{c_idx}"] = c_nid
                text_to_nid.setdefault(ctext, c_nid)
                badge, cls, hl = _node_status_badge(cstatus)
                lbl = sanitize_mermaid_label(f"{badge}{ctext}", max_len=max_label_len)
                lines.append(f'  {c_nid}["{lbl}"]')
                class_assignments.append((c_nid, cls))
                nodes_emitted += 1
                highlight_count += hl
            lines.append(f"  {p_nid} --> {c_nid}")
            edges_emitted += 1

    _append_styles(lines, class_assignments, include_styles)
    headline = f"つまり：全 {len(results)} セクションの階層構造マップ"
    if status_counts["FAIL"] > 0:
        status_label = f"要修正セクションあり（FAIL {status_counts['FAIL']}・WARN {status_counts['WARN']}）"
    elif status_counts["WARN"] > 0:
        status_label = f"粒度・重複に注意（WARN {status_counts['WARN']}）"
    else:
        status_label = "全セクションの階層は安定"
    bullets = [
        f"内訳：PASS {status_counts['PASS']} / WARN {status_counts['WARN']} / FAIL {status_counts['FAIL']}",
        f"可視化したノード：{nodes_emitted} 件・親子関係：{edges_emitted} 本",
    ]
    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, 0, highlight_count, node_id_map, lines, tldr


def _build_hierarchy_view(
    data: dict[str, Any],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    results = data.get("results")
    if isinstance(results, list) and results:
        return _build_hierarchy_outline(results, direction, max_label_len, include_styles)

    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    parent = str(data.get("parent") or "(テーマ未指定)").strip()
    status = str(data.get("status") or "").upper()
    root_nid = sanitize_mermaid_id("ROOT", used, prefix="R")
    node_id_map["ROOT"] = root_nid
    root_lbl = sanitize_mermaid_label(f"テーマ: {parent}", max_len=max_label_len + 6)
    lines.append(f'  {root_nid}(["{root_lbl}"])')
    root_cls = "claimFail" if status == "FAIL" else ("warn" if status == "WARN" else "claimPass" if status == "PASS" else "claimNeutral")
    class_assignments.append((root_nid, root_cls))

    nodes_emitted = 1
    edges_emitted = 0
    subgraphs_emitted = 0
    highlight_count = 0

    raw_nodes = list(data.get("nodes") or [])
    items_meta: list[dict[str, Any]] = []
    if raw_nodes:
        for idx, nd in enumerate(raw_nodes):
            if not isinstance(nd, dict):
                continue
            item_idx = int(nd.get("index", idx))
            items_meta.append({"index": item_idx, "text": str(nd.get("text") or f"項目{idx + 1}"), "status": str(nd.get("status") or "ok")})
    else:
        for idx, txt in enumerate(data.get("items") or []):
            if isinstance(txt, dict):
                items_meta.append({"index": int(txt.get("index", idx)), "text": str(txt.get("text") or f"項目{idx + 1}"), "status": str(txt.get("status") or "ok")})
            else:
                items_meta.append({"index": idx, "text": str(txt), "status": "ok"})

    idx_to_meta = {m["index"]: m for m in items_meta}
    idx_to_nid: dict[int, str] = {}
    for m in items_meta:
        nid = sanitize_mermaid_id(f"I_{m['index']}", used, prefix="I")
        idx_to_nid[m["index"]] = nid
        node_id_map[str(m["index"])] = nid

    # Determine grouping proposals
    groups: list[dict[str, Any]] = []
    if isinstance(data.get("groups"), list) and data["groups"]:
        groups = [g for g in data["groups"] if isinstance(g, dict)]
    else:
        clustering = data.get("clustering")
        if isinstance(clustering, dict) and clustering.get("available"):
            rk = str(clustering.get("recommended_k", ""))
            opts = clustering.get("options") or {}
            chosen = opts.get(rk) if isinstance(opts, dict) else None
            if isinstance(chosen, dict) and isinstance(chosen.get("groups"), list):
                groups = chosen["groups"]

    too_concrete_cnt = sum(1 for m in items_meta if m["status"] == "too_concrete")
    too_abstract_cnt = sum(1 for m in items_meta if m["status"] == "too_abstract")

    if groups:
        grouped_indices: set[int] = set()
        for g_idx, g in enumerate(groups):
            head_idx = g.get("head_index")
            member_indices = [int(mi) for mi in (g.get("member_indices") or []) if int(mi) in idx_to_nid]
            if not member_indices and head_idx is not None and int(head_idx) in idx_to_nid:
                member_indices = [int(head_idx)]
            if not member_indices:
                continue
            head_txt = str(g.get("head_text") or idx_to_meta[member_indices[0]]["text"])
            needs_umb = bool(g.get("needs_new_umbrella_heading", False))
            sg_id = sanitize_mermaid_id(f"SG_{g_idx + 1}", used, prefix="SG")
            sg_lbl = sanitize_mermaid_label(f"グループ{g_idx + 1}: {head_txt}", max_len=max_label_len)
            lines.append(f'  subgraph {sg_id}["{sg_lbl}"]')
            subgraphs_emitted += 1
            for mi in member_indices:
                grouped_indices.add(mi)
                m = idx_to_meta[mi]
                badge, cls, hl = _node_status_badge(m["status"])
                lbl = sanitize_mermaid_label(f"{badge}{m['text']}", max_len=max_label_len)
                lines.append(f'    {idx_to_nid[mi]}["{lbl}"]')
                class_assignments.append((idx_to_nid[mi], cls))
                nodes_emitted += 1
                highlight_count += hl
            umb_nid: str | None = None
            if needs_umb:
                umb_nid = sanitize_mermaid_id(f"UMB_{g_idx + 1}", used, prefix="U")
                node_id_map[f"UMB_{g_idx + 1}"] = umb_nid
                lines.append(f'    {umb_nid}["[上位見出し案が必要]"]')
                class_assignments.append((umb_nid, "gap"))
                nodes_emitted += 1
                highlight_count += 1
            lines.append("  end")

            if umb_nid is not None:
                lines.append(f"  {root_nid} --> {umb_nid}")
                edges_emitted += 1
                for mi in member_indices:
                    lines.append(f"  {umb_nid} --> {idx_to_nid[mi]}")
                    edges_emitted += 1
            else:
                h_idx = int(head_idx) if head_idx is not None and int(head_idx) in idx_to_nid else member_indices[0]
                lines.append(f"  {root_nid} --> {idx_to_nid[h_idx]}")
                edges_emitted += 1
                for mi in member_indices:
                    if mi != h_idx:
                        lines.append(f"  {idx_to_nid[h_idx]} --> {idx_to_nid[mi]}")
                        edges_emitted += 1

        # Emit any ungrouped leftovers so zero items are silently dropped
        for m in items_meta:
            if m["index"] not in grouped_indices:
                mi = m["index"]
                badge, cls, hl = _node_status_badge(m["status"])
                lbl = sanitize_mermaid_label(f"{badge}{m['text']}", max_len=max_label_len)
                lines.append(f'  {idx_to_nid[mi]}["{lbl}"]')
                class_assignments.append((idx_to_nid[mi], cls))
                lines.append(f"  {root_nid} --> {idx_to_nid[mi]}")
                nodes_emitted += 1
                edges_emitted += 1
                highlight_count += hl
    else:
        for m in items_meta:
            mi = m["index"]
            badge, cls, hl = _node_status_badge(m["status"])
            lbl = sanitize_mermaid_label(f"{badge}{m['text']}", max_len=max_label_len)
            lines.append(f'  {idx_to_nid[mi]}["{lbl}"]')
            class_assignments.append((idx_to_nid[mi], cls))
            lines.append(f"  {root_nid} --> {idx_to_nid[mi]}")
            nodes_emitted += 1
            edges_emitted += 1
            highlight_count += hl

    contain_cnt = 0
    overlap_cnt = 0
    for pc in data.get("pair_candidates") or []:
        if not isinstance(pc, dict):
            continue
        p_i = pc.get("parent_index")
        c_i = pc.get("child_index")
        if p_i not in idx_to_nid or c_i not in idx_to_nid or p_i == c_i:
            continue
        kind = str(pc.get("kind") or "")
        if kind == "directed_containment":
            lines.append(f'  {idx_to_nid[p_i]} -.->|"包含関係?"| {idx_to_nid[c_i]}')
            contain_cnt += 1
            edges_emitted += 1
            highlight_count += 1
        elif kind == "ambiguous_overlap":
            lines.append(f'  {idx_to_nid[p_i]} <-.->|"内容重複?"| {idx_to_nid[c_i]}')
            overlap_cnt += 1
            edges_emitted += 1
            highlight_count += 1

    _append_styles(lines, class_assignments, include_styles)

    parent_short = sanitize_mermaid_label(parent, max_len=32)
    headline = f"つまり：「{parent_short}」を {len(items_meta)} 項目で整理した構成"
    if status == "PASS":
        status_label = "粒度・並びともに揃っている"
    elif status == "FAIL":
        status_label = "包含・重複の整理が必要"
    elif status == "WARN":
        status_label = "粒度のバラつきに注意"
    else:
        status_label = "階層ツリー図"

    bullets: list[str] = []
    if too_concrete_cnt or too_abstract_cnt:
        bullets.append(f"粒度のズレ：細かすぎ {too_concrete_cnt} 件 / 広すぎ {too_abstract_cnt} 件")
    else:
        bullets.append("粒度のズレ：目立った飛び出しはありません")
    if groups:
        bullets.append(f"グルーピング案：{len(groups)} グループに分けると見通しが良くなります")
    if contain_cnt or overlap_cnt:
        bullets.append(f"要確認ペア：包含関係 {contain_cnt} 件・内容重複 {overlap_cnt} 件")

    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, subgraphs_emitted, highlight_count, node_id_map, lines, tldr


# ===========================================================================
# View 4: Flow (Deck story progression, budget, Main vs Appendix)
# ===========================================================================
def _infer_orphan_appendices(slides: list[dict[str, Any]]) -> set[str]:
    has_refs = any(bool(s.get("references")) for s in slides)
    if not has_refs:
        return set()
    all_ids = [s["id"] for s in slides]
    id_set = set(all_ids)
    main_roots = [s["id"] for s in slides if s["role"] != "appendix"]
    adj: dict[str, list[str]] = {
        s["id"]: [str(r) for r in (s.get("references") or []) if str(r) in id_set]
        for s in slides
    }
    visited = set(main_roots)
    q: deque[str] = deque(main_roots)
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in visited:
                visited.add(nxt)
                q.append(nxt)
    return {s["id"] for s in slides if s["role"] == "appendix" and s["id"] not in visited}


def _build_flow_view(
    data: dict[str, Any],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    flow_res = data.get("flow_result") if isinstance(data.get("flow_result"), dict) else data
    budget_res = data.get("budget_result") if isinstance(data.get("budget_result"), dict) else data
    integrity_res = data.get("integrity_result") if isinstance(data.get("integrity_result"), dict) else data

    # Build slide list with role, title, sec, references
    slides: list[dict[str, Any]] = []
    raw_refs: dict[str, list[str]] = {}
    for s in data.get("slides") or []:
        if isinstance(s, dict):
            sid = str(s.get("id") or s.get("slide_id") or "")
            if sid:
                raw_refs[sid] = [str(r) for r in (s.get("references") or [])]

    if isinstance(budget_res.get("main_deck"), list) or isinstance(budget_res.get("appendix_slides"), list):
        for s in budget_res.get("main_deck") or []:
            if not isinstance(s, dict):
                continue
            sid = str(s.get("id") or s.get("slide_id") or f"M{len(slides) + 1}")
            slides.append(
                {
                    "id": sid,
                    "title": str(s.get("title") or s.get("claim") or sid),
                    "role": "main",
                    "sec": s.get("allocated_sec", s.get("est_sec")),
                    "references": raw_refs.get(sid, list(s.get("references") or [])),
                }
            )
        for s in budget_res.get("appendix_slides") or []:
            if not isinstance(s, dict):
                continue
            sid = str(s.get("id") or s.get("slide_id") or f"A{len(slides) + 1}")
            slides.append(
                {
                    "id": sid,
                    "title": str(s.get("title") or s.get("claim") or sid),
                    "role": "appendix",
                    "sec": s.get("est_sec"),
                    "references": raw_refs.get(sid, list(s.get("references") or [])),
                }
            )
    elif isinstance(data.get("slides"), list) and data["slides"]:
        for idx, s in enumerate(data["slides"]):
            if isinstance(s, dict):
                sid = str(s.get("id") or s.get("slide_id") or f"S{idx + 1}")
                role = "appendix" if str(s.get("role") or "main").strip().lower() == "appendix" else "main"
                slides.append(
                    {
                        "id": sid,
                        "title": str(s.get("title") or s.get("text") or s.get("claim") or sid),
                        "role": role,
                        "sec": s.get("allocated_sec", s.get("est_sec")),
                        "references": [str(r) for r in (s.get("references") or [])],
                    }
                )
            else:
                slides.append({"id": f"S{idx + 1}", "title": str(s), "role": "main", "sec": None, "references": []})
    elif isinstance(data.get("slide_texts"), list) and data["slide_texts"]:
        for idx, txt in enumerate(data["slide_texts"]):
            slides.append({"id": f"S{idx + 1}", "title": str(txt), "role": "main", "sec": None, "references": []})
    elif isinstance(flow_res.get("jumps"), list) and flow_res["jumps"]:
        idx_texts: dict[int, str] = {}
        for j in flow_res["jumps"]:
            if not isinstance(j, dict):
                continue
            txts = j.get("texts") or []
            if len(txts) == 2:
                idx_texts.setdefault(int(j.get("from_index", 0)), str(txts[0]))
                idx_texts.setdefault(int(j.get("to_index", 1)), str(txts[1]))
        for idx in sorted(idx_texts.keys()):
            slides.append({"id": f"S{idx + 1}", "title": idx_texts[idx], "role": "main", "sec": None, "references": []})

    # Map flow warnings
    jump_map: dict[tuple[int, int], str] = {}
    for j in flow_res.get("jumps") or []:
        if isinstance(j, dict):
            lvl = str(j.get("level") or "OK").upper()
            if lvl in ("WARN", "REVIEW"):
                jump_map[(int(j.get("from_index", -1)), int(j.get("to_index", -1)))] = lvl

    detour_indices: set[int] = {
        int(d.get("slide_index", -1))
        for d in (flow_res.get("local_detours") or [])
        if isinstance(d, dict) and str(d.get("level") or "OK").upper() == "WARN"
    }

    int_summary = integrity_res.get("summary") if isinstance(integrity_res.get("summary"), dict) else {}
    if "orphan_appendix_ids" in int_summary:
        orphan_ids = {str(x) for x in (int_summary.get("orphan_appendix_ids") or [])}
    else:
        orphan_ids = _infer_orphan_appendices(slides)

    # Deduplicate IDs in case raw data contains duplicates
    seen_sids: set[str] = set()
    for idx, s in enumerate(slides):
        sid = s["id"]
        if sid in seen_sids:
            sid = f"{sid}_{idx + 1}"
            s["id"] = sid
        seen_sids.add(sid)
        nid = sanitize_mermaid_id(sid, used, prefix="S")
        node_id_map[sid] = nid

    main_slides = [s for s in slides if s["role"] != "appendix"]
    appendix_slides = [s for s in slides if s["role"] == "appendix"]

    nodes_emitted = 0
    edges_emitted = 0
    subgraphs_emitted = 0
    highlight_count = 0

    def _emit_slide_node(s: dict[str, Any], indent: str, main_idx: int | None) -> None:
        nonlocal nodes_emitted, highlight_count
        sid = s["id"]
        nid = node_id_map[sid]
        sec_str = _fmt_sec(s.get("sec"))
        time_part = f" ({sec_str})" if sec_str else ""
        if s["role"] == "appendix" and sid in orphan_ids:
            badge, cls = "[迷子Appendix] ", "attack"
            highlight_count += 1
        elif s["role"] == "appendix":
            badge, cls = "", "appendix"
        elif main_idx is not None and main_idx in detour_indices:
            badge, cls = "[寄り道?] ", "warn"
            highlight_count += 1
        else:
            badge, cls = "", "fact"
        lbl = sanitize_mermaid_label(f"{badge}{sid}: {s['title']}{time_part}", max_len=max_label_len + 6)
        lines.append(f'{indent}{nid}["{lbl}"]')
        class_assignments.append((nid, cls))
        nodes_emitted += 1

    total_alloc_str = _fmt_sec(budget_res.get("total_allocated_sec"))
    if main_slides and appendix_slides:
        sg_main = sanitize_mermaid_id("SG_MAIN", used, prefix="SG")
        main_title = f"本編 ({len(main_slides)}枚・{total_alloc_str})" if total_alloc_str else f"本編 ({len(main_slides)}枚)"
        lines.append(f'  subgraph {sg_main}["{sanitize_mermaid_label(main_title, max_len=40)}"]')
        subgraphs_emitted += 1
        for i, s in enumerate(main_slides):
            _emit_slide_node(s, "    ", i)
        lines.append("  end")

        sg_app = sanitize_mermaid_id("SG_APP", used, prefix="SG")
        lines.append(f'  subgraph {sg_app}["Appendix ({len(appendix_slides)}枚)"]')
        subgraphs_emitted += 1
        for s in appendix_slides:
            _emit_slide_node(s, "    ", None)
        lines.append("  end")
    else:
        for i, s in enumerate(main_slides):
            _emit_slide_node(s, "  ", i)
        for s in appendix_slides:
            _emit_slide_node(s, "  ", None)

    jump_warn_cnt = 0
    for i in range(len(main_slides) - 1):
        src_nid = node_id_map[main_slides[i]["id"]]
        dst_nid = node_id_map[main_slides[i + 1]["id"]]
        lvl = jump_map.get((i, i + 1))
        if lvl == "WARN":
            lines.append(f'  {src_nid} -.->|"話題ジャンプ⚠"| {dst_nid}')
            jump_warn_cnt += 1
            highlight_count += 1
        elif lvl == "REVIEW":
            lines.append(f'  {src_nid} -.->|"つなぎ要確認"| {dst_nid}')
            highlight_count += 1
        else:
            lines.append(f"  {src_nid} --> {dst_nid}")
        edges_emitted += 1

    for r in flow_res.get("redundancies") or []:
        if not isinstance(r, dict) or str(r.get("level") or "").upper() != "WARN":
            continue
        pair = r.get("pair") or []
        if len(pair) == 2:
            a, b = int(pair[0]), int(pair[1])
            if 0 <= a < len(main_slides) and 0 <= b < len(main_slides) and a != b:
                lines.append(f'  {node_id_map[main_slides[a]["id"]]} <-.->|"内容かぶり"| {node_id_map[main_slides[b]["id"]]}')
                edges_emitted += 1
                highlight_count += 1

    for bt in flow_res.get("backtracks") or []:
        if not isinstance(bt, dict) or str(bt.get("level") or "").upper() != "WARN":
            continue
        si = int(bt.get("slide_index", -1))
        ti = int(bt.get("returns_to_index", -1))
        if 0 <= si < len(main_slides) and 0 <= ti < len(main_slides) and si != ti:
            lines.append(f'  {node_id_map[main_slides[si]["id"]]} -.->|"話が戻る"| {node_id_map[main_slides[ti]["id"]]}')
            edges_emitted += 1
            highlight_count += 1

    emitted_refs: set[tuple[str, str]] = set()
    for s in slides:
        src_nid = node_id_map[s["id"]]
        for ref in s.get("references") or []:
            r_str = str(ref)
            if r_str in node_id_map and r_str != s["id"] and (s["id"], r_str) not in emitted_refs:
                emitted_refs.add((s["id"], r_str))
                lines.append(f'  {src_nid} -.->|"参照"| {node_id_map[r_str]}')
                edges_emitted += 1

    _append_styles(lines, class_assignments, include_styles)

    time_part = f"・{total_alloc_str}" if total_alloc_str else ""
    app_part = f"＋Appendix {len(appendix_slides)} 枚" if appendix_slides else ""
    headline = f"つまり：全 {len(slides)} 枚（本編 {len(main_slides)} 枚{time_part}{app_part}）のストーリー構成"

    if orphan_ids or jump_warn_cnt > 0 or detour_indices:
        status_label = "構成の見直しポイントあり"
    else:
        status_label = "流れはスムーズ"

    bullets: list[str] = []
    if jump_warn_cnt or detour_indices:
        bullets.append(f"話の流れ：話題ジャンプ {jump_warn_cnt} 箇所・寄り道候補 {len(detour_indices)} 枚")
    else:
        bullets.append("話の流れ：大きな話題の飛びはありません")
    if budget_res.get("time_budget_sec") is not None and total_alloc_str:
        b_str = _fmt_sec(budget_res["time_budget_sec"]) or f"{budget_res['time_budget_sec']}秒"
        bullets.append(f"時間配分：予算 {b_str} に対し本編 {total_alloc_str} を割り当て")
    if orphan_ids:
        bullets.append(f"迷子 Appendix：{', '.join(sorted(orphan_ids))}（本編から参照されていません）")
    if integrity_res.get("violations"):
        bullets.append(f"提出前チェック指摘：{len(integrity_res['violations'])} 件")

    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, subgraphs_emitted, highlight_count, node_id_map, lines, tldr


# ===========================================================================
# View 5: Story Skeleton (Interactive Story Builder)
# ===========================================================================
def _build_story_view(
    data: dict[str, Any],
    direction: str,
    max_label_len: int,
    include_styles: bool,
) -> tuple[int, int, int, int, dict[str, str], list[str], dict[str, Any]]:
    used: set[str] = set()
    node_id_map: dict[str, str] = {}
    class_assignments: list[tuple[str, str]] = []
    lines: list[str] = [f"flowchart {direction}"]

    theme_raw = str(data.get("theme") or "(主題未指定)").strip()
    pattern_label = str(data.get("pattern_label") or data.get("pattern") or "ストーリー").strip()
    verdict = str(data.get("verdict") or "").upper()
    deficit = int(data.get("deficit_total") or 0)
    readiness_pct = int(data.get("readiness_pct") or 0)

    story_beats: list[dict[str, Any]] = [b for b in (data.get("story_beats") or []) if isinstance(b, dict)]
    active_leaps: list[dict[str, Any]] = [lp for lp in (data.get("active_leaps") or []) if isinstance(lp, dict)]
    leap_pairs: set[tuple[str, str]] = {(str(lp.get("prereq", "")), str(lp.get("target", ""))) for lp in active_leaps}
    leap_prereq_ids: set[str] = {p for p, _ in leap_pairs if p}
    unaddressed_concerns: list[dict[str, Any]] = [
        c for c in (data.get("unaddressed_concerns") or []) if isinstance(c, dict)
    ]
    unassigned_frags: list[dict[str, Any]] = [
        f for f in (data.get("unassigned_fragments") or []) if isinstance(f, dict)
    ]

    nodes_emitted = 0
    edges_emitted = 0
    subgraphs_emitted = 0
    highlight_count = 0

    grounded_cnt = 0
    hyp_cnt = 0
    empty_req_cnt = 0

    beat_ids_ordered: list[str] = []
    for idx, b in enumerate(story_beats):
        bid = str(b.get("id") or f"B{idx + 1}")
        beat_ids_ordered.append(bid)
        nid = sanitize_mermaid_id(bid, used, prefix="B")
        node_id_map[bid] = nid
        lbl_raw = str(b.get("label") or bid)
        lvl = int(b.get("level") or 0)
        req = bool(b.get("required", False))
        f_cnt = len(b.get("fragment_ids") or b.get("fragments") or [])
        cnt_suffix = f" ({f_cnt}件)" if f_cnt > 0 else ""

        is_last = idx == len(story_beats) - 1
        if lvl >= 2:
            grounded_cnt += 1
            badge = "[確定] "
            cls = "claimPass" if (is_last and verdict == "READY") else "fact"
        elif lvl == 1:
            hyp_cnt += 1
            badge = "[仮説のみ] "
            cls = "hypothesis"
            highlight_count += 1
        elif req or bid in leap_prereq_ids:
            empty_req_cnt += 1
            badge = "[空・要ヒアリング] "
            cls = "gap"
            highlight_count += 1
        else:
            badge = "[任意・空] "
            cls = "appendix"

        lbl = sanitize_mermaid_label(f"{badge}{lbl_raw}{cnt_suffix}", max_len=max_label_len + 8)
        if is_last and verdict == "READY":
            lines.append(f'  {nid}(["{lbl}"])')
        else:
            lines.append(f'  {nid}["{lbl}"]')
        class_assignments.append((nid, cls))
        nodes_emitted += 1

    # Prerequisite DAG edges (fallback to sequential if no prereqs declared anywhere)
    has_any_prereq = any(bool(b.get("prereqs")) for b in story_beats)
    if has_any_prereq:
        for b in story_beats:
            bid = str(b.get("id") or "")
            if bid not in node_id_map:
                continue
            for pre in b.get("prereqs") or []:
                p_str = str(pre)
                if p_str not in node_id_map or p_str == bid:
                    continue
                if (p_str, bid) in leap_pairs:
                    lines.append(f'  {node_id_map[p_str]} -.->|"抜かし⚠"| {node_id_map[bid]}')
                    highlight_count += 1
                else:
                    lines.append(f"  {node_id_map[p_str]} --> {node_id_map[bid]}")
                edges_emitted += 1
    else:
        for i in range(len(beat_ids_ordered) - 1):
            lines.append(f"  {node_id_map[beat_ids_ordered[i]]} --> {node_id_map[beat_ids_ordered[i + 1]]}")
            edges_emitted += 1

    # Unaddressed stakeholder concerns -> risk_counter if present, else final beat
    concern_target_id: str | None = None
    if "risk_counter" in node_id_map:
        concern_target_id = node_id_map["risk_counter"]
    elif beat_ids_ordered:
        concern_target_id = node_id_map[beat_ids_ordered[-1]]

    for idx_c, c in enumerate(unaddressed_concerns):
        cid = str(c.get("id") or f"C{idx_c + 1}")
        cnid = sanitize_mermaid_id(f"CON_{cid}", used, prefix="C")
        node_id_map[f"CONCERN_{cid}"] = cnid
        clbl = sanitize_mermaid_label(f"[未対応の懸念] {c.get('text') or cid}", max_len=max_label_len + 6)
        lines.append(f'  {cnid}["{clbl}"]')
        class_assignments.append((cnid, "attack"))
        nodes_emitted += 1
        highlight_count += 1
        if concern_target_id is not None:
            lines.append(f'  {cnid} -.->|"要回答"| {concern_target_id}')
            edges_emitted += 1

    # Floating unassigned fragments pool
    if unassigned_frags:
        sg_id = sanitize_mermaid_id("SG_POOL", used, prefix="SG")
        lines.append(f'  subgraph {sg_id}["{sanitize_mermaid_label(f"未分類の断片 ({len(unassigned_frags)}件)", max_len=36)}"]')
        subgraphs_emitted += 1
        for idx_f, f in enumerate(unassigned_frags):
            fid = str(f.get("id") or f"F{idx_f + 1}")
            fnid = sanitize_mermaid_id(f"FRAG_{fid}", used, prefix="F")
            node_id_map[f"FRAG_{fid}"] = fnid
            flbl = sanitize_mermaid_label(str(f.get("text") or fid), max_len=max_label_len)
            lines.append(f'    {fnid}["{flbl}"]')
            class_assignments.append((fnid, "appendix"))
            nodes_emitted += 1
            highlight_count += 1
        lines.append("  end")

    _append_styles(lines, class_assignments, include_styles)

    theme_short = sanitize_mermaid_label(theme_raw, max_len=30)
    headline = f"つまり：「{theme_short}」のストーリー骨格（{pattern_label}・達成度 {readiness_pct}%）"
    if verdict == "READY":
        status_label = "骨組み完成・スライド詳細作成へ進める"
    elif verdict == "NEEDS_GROUNDING":
        status_label = f"根拠の裏付け待ち（残り {deficit} 箇所）"
    else:
        status_label = f"骨格の穴あり（残り {deficit} 問で完成）"

    bullets: list[str] = [
        f"パート状況：確定 {grounded_cnt} / 仮説のみ {hyp_cnt} / 空（要ヒアリング） {empty_req_cnt}"
    ]
    if active_leaps:
        bullets.append(f"論理の飛び：{len(active_leaps)} 箇所（前提が空のまま先のパートが書かれています）")
    if unaddressed_concerns:
        bullets.append(f"未対応の懸念：{len(unaddressed_concerns)} 件")
    if unassigned_frags:
        bullets.append(f"未分類の断片：{len(unassigned_frags)} 件")
    next_qs = list(data.get("next_questions") or [])
    if next_qs and isinstance(next_qs[0], dict) and next_qs[0].get("question_ja"):
        bullets.append(f"次に聞くべきこと：{next_qs[0]['question_ja']}")

    tldr = {
        "headline": headline,
        "status_label": status_label,
        "bullet_points": bullets,
        "one_liner": _make_one_liner(headline, status_label),
    }
    return nodes_emitted, edges_emitted, subgraphs_emitted, highlight_count, node_id_map, lines, tldr


# ===========================================================================
# Public Entry Point
# ===========================================================================
def export_logic_mermaid(
    data: dict[str, Any],
    mode: str = "auto",
    direction: str | None = None,
    max_label_len: int = 44,
    include_styles: bool = True,
) -> dict[str, Any]:
    """Export a deterministic Mermaid flowchart + plain-Japanese TL;DR summary."""
    if not isinstance(data, dict):
        return _invalid_response(mode, "data は辞書（dict）形式で指定してください。")

    norm_mode = str(mode or "auto").strip().lower()
    if norm_mode not in VALID_MODES:
        return _invalid_response(mode, f"未知の mode '{mode}' です。auto / argument / deck / hierarchy / flow / story のいずれかを指定してください。")

    if norm_mode == "auto":
        inferred = detect_mermaid_mode(data)
        if inferred is None:
            return _invalid_response(mode, "data の構造から表示モードを自動判定できません。mode を明示指定してください。")
        resolved_mode = inferred
    else:
        resolved_mode = norm_mode

    default_dir = "TD" if resolved_mode == "hierarchy" else "LR"
    if direction is None or str(direction).strip() == "":
        norm_dir = default_dir
    else:
        norm_dir = str(direction).strip().upper()
        if norm_dir not in VALID_DIRECTIONS:
            return _invalid_response(resolved_mode, f"direction '{direction}' は不正です。TD または LR を指定してください。")

    if resolved_mode == "argument":
        n_cnt, e_cnt, sg_cnt, hl_cnt, id_map, lines, tldr = _build_argument_view(
            data, norm_dir, max_label_len, include_styles
        )
    elif resolved_mode == "deck":
        n_cnt, e_cnt, sg_cnt, hl_cnt, id_map, lines, tldr = _build_deck_view(
            data, norm_dir, max_label_len, include_styles
        )
    elif resolved_mode == "hierarchy":
        n_cnt, e_cnt, sg_cnt, hl_cnt, id_map, lines, tldr = _build_hierarchy_view(
            data, norm_dir, max_label_len, include_styles
        )
    elif resolved_mode == "story":
        n_cnt, e_cnt, sg_cnt, hl_cnt, id_map, lines, tldr = _build_story_view(
            data, norm_dir, max_label_len, include_styles
        )
    else:
        n_cnt, e_cnt, sg_cnt, hl_cnt, id_map, lines, tldr = _build_flow_view(
            data, norm_dir, max_label_len, include_styles
        )

    mermaid = "\n".join(lines)
    return {
        "verdict": "OK",
        "mode": resolved_mode,
        "direction": norm_dir,
        "tldr": tldr,
        "mermaid": mermaid,
        "mermaid_fenced": f"```mermaid\n{mermaid}\n```",
        "stats": {
            "node_count": n_cnt,
            "edge_count": e_cnt,
            "subgraph_count": sg_cnt,
            "highlight_count": hl_cnt,
        },
        "node_id_map": id_map,
    }
