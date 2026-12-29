"""Layer 3: WCAG 2.1 contrast, color-vision deficiency (CVD) & minimal auto-fix auditor.

Pure deterministic Python stdlib only — zero ML imports and zero numpy dependency
(0-second startup).

Enforces 4 deterministic accessibility rules:
  1. `A11Y_INVALID_HEX`: malformed color token (expects `#RGB` or `#RRGGBB`).
  2. `A11Y_TEXT_CONTRAST_FAIL`: active text/background pair below `aa_normal_ratio` (default 4.5).
  3. `A11Y_LARGE_OR_UI_CONTRAST_FAIL`: UI border, chart series, or `is_large_text=True` pair
     below `aa_large_ratio` (default 3.0).
  4. `A11Y_CVD_CONFLICT`: opposing semantic tokens (`risk`/`recommendation`, `risk`/`primary`,
     `warn`/`recommendation`) or pairwise `chart_series_*` tokens below `cvd_min_delta_e`
     (default 10.0 CIE L*a*b* ΔE76) under Protanopia (P), Deuteranopia (D), or Tritanopia (T).

All thresholds are explicit optional parameters. Every contrast violation includes a
hue-preserving binary-search fix (`suggest_contrast_fix`) with an 8-bit quantization guard
that guarantees `CR >= target_ratio` whenever mathematically feasible.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from slide_logic.layer3_schema import DEFAULT_THEME

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")

# Linear sRGB -> Hunt-Pointer-Estevez LMS (normalized for Viénot/Brettel 1999)
RGB_TO_LMS: tuple[tuple[float, float, float], ...] = (
    (0.31399022, 0.63951294, 0.04649755),
    (0.15537241, 0.75789446, 0.08670142),
    (0.01775239, 0.10944209, 0.87256922),
)
LMS_TO_RGB: tuple[tuple[float, float, float], ...] = (
    (5.47221206, -4.64196010, 0.16963708),
    (-1.12524190, 2.29317094, -0.16789520),
    (0.02980165, -0.19318073, 1.16364789),
)
VIENOT_MATS: dict[str, tuple[tuple[float, float, float], ...]] = {
    "P": ((0.0, 1.05118294, -0.05116099), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    "D": ((1.0, 0.0, 0.0), (0.9513092, 0.0, 0.04866992), (0.0, 0.0, 1.0)),
    "T": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (-0.86744736, 1.86727089, 0.0)),
}
MACHADO_MATS: dict[str, tuple[tuple[float, float, float], ...]] = {
    "P": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "D": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "T": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

# Exact geometric midpoint where CR(0, L) == CR(1, L) == sqrt(21) ≈ 4.582576 > 4.5
EQUAL_CONTRAST_L = math.sqrt(1.05 * 0.05) - 0.05

SUPPORTED_CVD_METHODS: tuple[str, ...] = ("vienot_lms_lab", "machado_lab")

TEXT_BG_SPECS: tuple[tuple[str, str], ...] = (
    ("ink", "bg"),
    ("ink", "surface"),
    ("muted", "bg"),
    ("muted", "surface"),
    ("primary", "bg"),
    ("primary", "primary_soft"),
    ("recommendation", "bg"),
    ("recommendation", "recommendation_soft"),
    ("scope", "bg"),
    ("scope", "scope_soft"),
    ("risk", "bg"),
    ("risk", "risk_soft"),
    ("warn", "bg"),
    ("warn", "warn_soft"),
)

UI_BG_SPECS: tuple[tuple[str, str], ...] = (
    ("border_strong", "bg"),
    ("border_strong", "surface"),
)

SEMANTIC_CVD_PAIRS: tuple[tuple[str, str], ...] = (
    ("risk", "recommendation"),
    ("risk", "primary"),
    ("warn", "recommendation"),
)


def parse_hex_rgb8(value: Any) -> tuple[int, int, int] | None:
    """Parse `#RGB` or `#RRGGBB` into `(r, g, b)` integers in `[0, 255]`, else `None`."""
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not HEX_RE.match(s):
        return None
    h = s[1:]
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def rgb8_to_hex(rgb: tuple[int, int, int]) -> str:
    """Format `(r, g, b)` integer triple as uppercase `#RRGGBB`."""
    r, g, b = (max(0, min(255, int(c))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def srgb_channel_to_linear(c: float) -> float:
    """WCAG 2.1 sRGB channel linearization (`c ∈ [0, 1]`)."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance_rgb8(rgb: tuple[int, int, int]) -> float:
    """WCAG 2.1 relative luminance in `[0, 1]`."""
    r, g, b = (srgb_channel_to_linear(c / 255.0) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio_from_luminance(l1: float, l2: float) -> float:
    """WCAG 2.1 contrast ratio in `[1, 21]`."""
    hi = max(l1, l2)
    lo = min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def contrast_ratio_hex(fg: str, bg: str) -> float:
    """Compute exact WCAG 2.1 contrast ratio for two hex color strings."""
    r1 = parse_hex_rgb8(fg)
    r2 = parse_hex_rgb8(bg)
    if r1 is None or r2 is None:
        raise ValueError(f"Invalid hex color pair: {fg!r}, {bg!r}")
    return contrast_ratio_from_luminance(
        relative_luminance_rgb8(r1),
        relative_luminance_rgb8(r2),
    )


def _mat_vec(
    m: tuple[tuple[float, float, float], ...],
    v: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _linear_rgb_to_lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (max(0.0, min(1.0, x)) for x in rgb)
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else 7.787 * t + 16.0 / 116.0

    fx = _f(x / 0.95047)
    fy = _f(y)
    fz = _f(z / 1.08883)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def color_pair_distance(
    rgb1: tuple[int, int, int],
    rgb2: tuple[int, int, int],
    method: str = "vienot_lms_lab",
) -> tuple[float, str]:
    """Return `(min_delta_e, worst_cvd_kind)` across Protanopia/Deuteranopia/Tritanopia."""
    if method not in SUPPORTED_CVD_METHODS:
        raise ValueError(f"Unsupported cvd_method: {method!r} (expected one of {SUPPORTED_CVD_METHODS})")

    lrgb1 = tuple(srgb_channel_to_linear(c / 255.0) for c in rgb1)
    lrgb2 = tuple(srgb_channel_to_linear(c / 255.0) for c in rgb2)

    best_d = math.inf
    worst_k = "P"
    for k in ("P", "D", "T"):
        if method == "vienot_lms_lab":
            s1 = _mat_vec(LMS_TO_RGB, _mat_vec(VIENOT_MATS[k], _mat_vec(RGB_TO_LMS, lrgb1)))
            s2 = _mat_vec(LMS_TO_RGB, _mat_vec(VIENOT_MATS[k], _mat_vec(RGB_TO_LMS, lrgb2)))
        else:
            s1 = _mat_vec(MACHADO_MATS[k], lrgb1)
            s2 = _mat_vec(MACHADO_MATS[k], lrgb2)
        lab1 = _linear_rgb_to_lab(s1)
        lab2 = _linear_rgb_to_lab(s2)
        d = math.sqrt(sum((a - b) ** 2 for a, b in zip(lab1, lab2)))
        if d < best_d:
            best_d = d
            worst_k = k
    return best_d, worst_k


def suggest_contrast_fix(
    fg_hex: str,
    bg_hex: str,
    target_ratio: float = 4.5,
) -> dict[str, Any]:
    """Compute a minimal hue-preserving 8-bit `#RRGGBB` fix meeting `target_ratio`."""
    fg = parse_hex_rgb8(fg_hex)
    bg = parse_hex_rgb8(bg_hex)
    if fg is None or bg is None:
        return {"fixable": False, "reason": "INVALID_HEX"}

    l_bg = relative_luminance_rgb8(bg)
    cr_orig = contrast_ratio_from_luminance(relative_luminance_rgb8(fg), l_bg)
    if cr_orig >= target_ratio:
        return {
            "fixable": True,
            "already_ok": True,
            "original_hex": rgb8_to_hex(fg),
            "fixed_hex": rgb8_to_hex(fg),
            "direction": "none",
            "original_ratio": round(cr_orig, 4),
            "fixed_ratio": round(cr_orig, 4),
        }

    cr_black = contrast_ratio_from_luminance(0.0, l_bg)
    cr_white = contrast_ratio_from_luminance(1.0, l_bg)
    if max(cr_black, cr_white) < target_ratio:
        return {
            "fixable": False,
            "reason": "IMPOSSIBLE_ON_BG",
            "original_hex": rgb8_to_hex(fg),
            "bg_hex": rgb8_to_hex(bg),
            "target_ratio": target_ratio,
            "max_achievable_ratio": round(max(cr_black, cr_white), 4),
        }

    if l_bg >= EQUAL_CONTRAST_L and cr_black >= target_ratio:
        target_end = (0.0, 0.0, 0.0)
        direction = "darken"
        step = -1
    elif cr_white >= target_ratio:
        target_end = (255.0, 255.0, 255.0)
        direction = "lighten"
        step = 1
    else:
        target_end = (0.0, 0.0, 0.0)
        direction = "darken"
        step = -1

    def _interp(t: float) -> tuple[int, int, int]:
        return (
            max(0, min(255, int(round(fg[0] * (1.0 - t) + target_end[0] * t)))),
            max(0, min(255, int(round(fg[1] * (1.0 - t) + target_end[1] * t)))),
            max(0, min(255, int(round(fg[2] * (1.0 - t) + target_end[2] * t)))),
        )

    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        cand = _interp(mid)
        if contrast_ratio_from_luminance(relative_luminance_rgb8(cand), l_bg) >= target_ratio:
            hi = mid
        else:
            lo = mid

    best = _interp(hi)
    guard = 0
    while (
        contrast_ratio_from_luminance(relative_luminance_rgb8(best), l_bg) < target_ratio
        and guard < 256
    ):
        nxt = (
            max(0, min(255, best[0] + step)),
            max(0, min(255, best[1] + step)),
            max(0, min(255, best[2] + step)),
        )
        if nxt == best:
            break
        best = nxt
        guard += 1

    cr_fixed = contrast_ratio_from_luminance(relative_luminance_rgb8(best), l_bg)
    return {
        "fixable": cr_fixed >= target_ratio,
        "already_ok": False,
        "original_hex": rgb8_to_hex(fg),
        "fixed_hex": rgb8_to_hex(best),
        "direction": direction,
        "original_ratio": round(cr_orig, 4),
        "fixed_ratio": round(cr_fixed, 4),
    }


def suggest_multi_bg_contrast_fix(
    fg_hex: str,
    bg_targets: list[tuple[str, float]],
) -> dict[str, Any]:
    """Compute a single 8-bit `#RRGGBB` fix satisfying ALL `(bg_hex, target_ratio)` pairs in 1 pass."""
    fg = parse_hex_rgb8(fg_hex)
    if fg is None or not bg_targets:
        return {"fixable": False, "reason": "INVALID_HEX"}

    parsed_targets: list[tuple[float, float]] = []
    for bg_hex, target in bg_targets:
        bg_rgb = parse_hex_rgb8(bg_hex)
        if bg_rgb is None:
            return {"fixable": False, "reason": "INVALID_HEX"}
        parsed_targets.append((relative_luminance_rgb8(bg_rgb), float(target)))

    def _all_ok(rgb: tuple[int, int, int]) -> bool:
        l_fg = relative_luminance_rgb8(rgb)
        return all(
            contrast_ratio_from_luminance(l_fg, l_bg) >= tgt
            for l_bg, tgt in parsed_targets
        )

    def _min_cr(rgb: tuple[int, int, int]) -> float:
        l_fg = relative_luminance_rgb8(rgb)
        return min(
            contrast_ratio_from_luminance(l_fg, l_bg)
            for l_bg, _ in parsed_targets
        )

    if _all_ok(fg):
        return {
            "fixable": True,
            "already_ok": True,
            "original_hex": rgb8_to_hex(fg),
            "fixed_hex": rgb8_to_hex(fg),
            "direction": "none",
            "min_fixed_ratio": round(_min_cr(fg), 4),
            "backgrounds_checked": len(parsed_targets),
        }

    candidates: list[tuple[float, str, tuple[int, int, int]]] = []
    for direction, target_end, step in (
        ("darken", (0.0, 0.0, 0.0), -1),
        ("lighten", (255.0, 255.0, 255.0), 1),
    ):
        end_rgb = (int(target_end[0]), int(target_end[1]), int(target_end[2]))
        if not _all_ok(end_rgb):
            continue

        def _interp(t: float, end: tuple[float, float, float] = target_end) -> tuple[int, int, int]:
            return (
                max(0, min(255, int(round(fg[0] * (1.0 - t) + end[0] * t)))),
                max(0, min(255, int(round(fg[1] * (1.0 - t) + end[1] * t)))),
                max(0, min(255, int(round(fg[2] * (1.0 - t) + end[2] * t)))),
            )

        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if _all_ok(_interp(mid)):
                hi = mid
            else:
                lo = mid

        best = _interp(hi)
        guard = 0
        while not _all_ok(best) and guard < 256:
            nxt = (
                max(0, min(255, best[0] + step)),
                max(0, min(255, best[1] + step)),
                max(0, min(255, best[2] + step)),
            )
            if nxt == best:
                break
            best = nxt
            guard += 1

        if _all_ok(best):
            candidates.append((hi, direction, best))

    if not candidates:
        return {
            "fixable": False,
            "reason": "IMPOSSIBLE_ACROSS_BACKGROUNDS",
            "original_hex": rgb8_to_hex(fg),
            "backgrounds_checked": len(parsed_targets),
        }

    candidates.sort(key=lambda x: x[0])
    _, best_dir, best_rgb = candidates[0]
    return {
        "fixable": True,
        "already_ok": False,
        "original_hex": rgb8_to_hex(fg),
        "fixed_hex": rgb8_to_hex(best_rgb),
        "direction": best_dir,
        "min_fixed_ratio": round(_min_cr(best_rgb), 4),
        "backgrounds_checked": len(parsed_targets),
    }


def _load_raw_theme_file(theme_path: str) -> dict[str, Any]:
    p = Path(theme_path).expanduser()
    raw = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        tokens = raw.get("palette", raw)
        if isinstance(tokens, dict):
            return dict(tokens)
    return {}


def audit_deck_accessibility(
    theme: dict[str, Any] | None = None,
    theme_path: str | None = None,
    extra_pairs: list[dict[str, Any]] | None = None,
    aa_normal_ratio: float = 4.5,
    aa_large_ratio: float = 3.0,
    cvd_method: str = "vienot_lms_lab",
    cvd_min_delta_e: float = 10.0,
    merge_default_theme: bool = True,
) -> dict[str, Any]:
    """Audit a theme palette and optional explicit `(fg, bg)` pairs for WCAG 2.1 & CVD."""
    if cvd_method not in SUPPORTED_CVD_METHODS:
        raise ValueError(f"Unsupported cvd_method: {cvd_method!r} (expected one of {SUPPORTED_CVD_METHODS})")

    raw_tokens: dict[str, Any] = {}
    if theme_path:
        raw_tokens.update(_load_raw_theme_file(theme_path))
    if theme:
        raw_tokens.update(theme)

    violations: list[dict[str, Any]] = []
    valid_user_tokens: dict[str, str] = {}
    for k, v in raw_tokens.items():
        if parse_hex_rgb8(v) is None:
            violations.append({
                "code": "A11Y_INVALID_HEX",
                "token": str(k),
                "value": v,
            })
        else:
            valid_user_tokens[str(k)] = str(v).strip()

    effective_theme: dict[str, str] = dict(DEFAULT_THEME) if merge_default_theme else {}
    effective_theme.update(valid_user_tokens)

    # When a caller explicitly overrides a primary color on a partial theme without
    # providing matching `*_soft`, only keep `DEFAULT_THEME` soft pairs when valid.
    parsed: dict[str, tuple[int, int, int]] = {}
    for k, v in effective_theme.items():
        rgb = parse_hex_rgb8(v)
        if rgb is not None:
            parsed[k] = rgb

    token_bg_targets: dict[str, list[tuple[str, float]]] = {}
    failing_fg_tokens: set[str] = set()

    # 1. Text vs background pairs
    for fg_k, bg_k in TEXT_BG_SPECS:
        if fg_k in parsed and bg_k in parsed:
            token_bg_targets.setdefault(fg_k, []).append((effective_theme[bg_k], aa_normal_ratio))
            cr = contrast_ratio_from_luminance(
                relative_luminance_rgb8(parsed[fg_k]),
                relative_luminance_rgb8(parsed[bg_k]),
            )
            if cr < aa_normal_ratio:
                failing_fg_tokens.add(fg_k)
                violations.append({
                    "code": "A11Y_TEXT_CONTRAST_FAIL",
                    "pair": f"{fg_k} on {bg_k}",
                    "fg": effective_theme[fg_k],
                    "bg": effective_theme[bg_k],
                    "ratio": round(cr, 3),
                    "min_ratio": aa_normal_ratio,
                    "fix": suggest_contrast_fix(effective_theme[fg_k], effective_theme[bg_k], aa_normal_ratio),
                })

    # 2. UI borders & all chart_series_* tokens vs bg/surface
    series_keys = sorted(k for k in parsed if k.startswith("chart_series_"))
    ui_specs = list(UI_BG_SPECS) + [(sk, bg_k) for sk in series_keys for bg_k in ("bg", "surface")]
    for fg_k, bg_k in ui_specs:
        if fg_k in parsed and bg_k in parsed:
            token_bg_targets.setdefault(fg_k, []).append((effective_theme[bg_k], aa_large_ratio))
            cr = contrast_ratio_from_luminance(
                relative_luminance_rgb8(parsed[fg_k]),
                relative_luminance_rgb8(parsed[bg_k]),
            )
            if cr < aa_large_ratio:
                failing_fg_tokens.add(fg_k)
                violations.append({
                    "code": "A11Y_LARGE_OR_UI_CONTRAST_FAIL",
                    "pair": f"{fg_k} on {bg_k}",
                    "fg": effective_theme[fg_k],
                    "bg": effective_theme[bg_k],
                    "ratio": round(cr, 3),
                    "min_ratio": aa_large_ratio,
                    "fix": suggest_contrast_fix(effective_theme[fg_k], effective_theme[bg_k], aa_large_ratio),
                })

    # 3. Extra explicit pairs
    for ep in extra_pairs or []:
        fg_s = ep.get("fg")
        bg_s = ep.get("bg")
        fg_rgb = parse_hex_rgb8(fg_s)
        bg_rgb = parse_hex_rgb8(bg_s)
        if fg_rgb is None or bg_rgb is None:
            violations.append({
                "code": "A11Y_INVALID_HEX",
                "token": str(ep.get("name", "extra_pair")),
                "value": f"{fg_s} / {bg_s}",
            })
            continue
        is_large = bool(ep.get("is_large_text", False))
        min_r = float(ep.get("min_ratio", aa_large_ratio if is_large else aa_normal_ratio))
        cr = contrast_ratio_from_luminance(
            relative_luminance_rgb8(fg_rgb),
            relative_luminance_rgb8(bg_rgb),
        )
        if cr < min_r:
            violations.append({
                "code": "A11Y_LARGE_OR_UI_CONTRAST_FAIL" if is_large else "A11Y_TEXT_CONTRAST_FAIL",
                "pair": str(ep.get("name", "extra_pair")),
                "fg": str(fg_s),
                "bg": str(bg_s),
                "ratio": round(cr, 3),
                "min_ratio": min_r,
                "fix": suggest_contrast_fix(str(fg_s), str(bg_s), min_r),
            })

    # 4. CVD distinguishability (opposing semantic pairs + pairwise chart_series_*)
    cvd_pairs: list[tuple[str, str]] = list(SEMANTIC_CVD_PAIRS)
    for i in range(len(series_keys)):
        for j in range(i + 1, len(series_keys)):
            cvd_pairs.append((series_keys[i], series_keys[j]))

    min_pair_dist = math.inf
    pair_details: list[dict[str, Any]] = []
    for k1, k2 in cvd_pairs:
        if k1 in parsed and k2 in parsed:
            d, worst_k = color_pair_distance(parsed[k1], parsed[k2], method=cvd_method)
            min_pair_dist = min(min_pair_dist, d)
            pair_details.append({
                "pair": f"{k1} vs {k2}",
                "c1": effective_theme[k1],
                "c2": effective_theme[k2],
                "min_delta_e": round(d, 2),
                "worst_cvd": worst_k,
            })
            if d < cvd_min_delta_e:
                violations.append({
                    "code": "A11Y_CVD_CONFLICT",
                    "pair": f"{k1} vs {k2}",
                    "c1": effective_theme[k1],
                    "c2": effective_theme[k2],
                    "min_delta_e": round(d, 2),
                    "worst_cvd": worst_k,
                    "threshold": cvd_min_delta_e,
                })

    informational: dict[str, Any] = {}
    if "dim_ink" in parsed and "dim_fill" in parsed:
        informational["dim_ink_on_dim_fill_ratio"] = round(
            contrast_ratio_from_luminance(
                relative_luminance_rgb8(parsed["dim_ink"]),
                relative_luminance_rgb8(parsed["dim_fill"]),
            ),
            3,
        )

    token_fixes: dict[str, dict[str, Any]] = {
        tok: suggest_multi_bg_contrast_fix(effective_theme[tok], token_bg_targets[tok])
        for tok in sorted(failing_fg_tokens)
        if tok in token_bg_targets
    }

    issue_codes = sorted({v["code"] for v in violations})
    return {
        "verdict": "PASS" if not violations else "FAIL",
        "issue_codes": issue_codes,
        "violations": violations,
        "token_fixes": token_fixes,
        "cvd_method": cvd_method,
        "cvd_min_delta_e": cvd_min_delta_e,
        "min_cvd_delta": None if min_pair_dist == math.inf else round(min_pair_dist, 2),
        "cvd_pair_details": pair_details,
        "informational": informational,
        "summary": {
            "violation_count": len(violations),
            "cvd_pairs_checked": len(pair_details),
            "aa_normal_ratio": aa_normal_ratio,
            "aa_large_ratio": aa_large_ratio,
        },
    }
