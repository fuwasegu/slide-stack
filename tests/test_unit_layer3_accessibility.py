"""Unit & property tests for `slide_logic.layer3_accessibility` (Track F)."""

from __future__ import annotations

import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

from slide_logic import layer3_accessibility as a11y
from slide_logic.layer3_schema import DEFAULT_THEME


def test_zero_ml_and_zero_numpy_imports() -> None:
    repo = Path(__file__).resolve().parent.parent
    code = (
        f"import sys; sys.path.insert(0, {str(repo / 'mcp')!r}); "
        "import slide_logic.layer3_accessibility as m; "
        "assert not any(k in sys.modules for k in ('torch', 'transformers', 'numpy')); "
        "assert m.audit_deck_accessibility()['verdict'] == 'PASS'"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr


def test_parse_hex_and_format() -> None:
    assert a11y.parse_hex_rgb8("#fff") == (255, 255, 255)
    assert a11y.parse_hex_rgb8("#000") == (0, 0, 0)
    assert a11y.parse_hex_rgb8("#1e3") == (0x11, 0xEE, 0x33)
    assert a11y.parse_hex_rgb8(" #aBcDeF ") == (0xAB, 0xCD, 0xEF)
    assert a11y.rgb8_to_hex((0, 15, 255)) == "#000FFF"
    assert a11y.rgb8_to_hex((-5, 300, 16)) == "#00FF10"

    for bad in ("#12345", "#1234567", "#GGGGGG", "rgb(0,0,0)", "", "  ", None, 123, "1E293B"):
        assert a11y.parse_hex_rgb8(bad) is None


def test_wcag_exact_boundaries_and_invariants() -> None:
    assert a11y.contrast_ratio_hex("#767676", "#FFFFFF") >= 4.5
    assert a11y.contrast_ratio_hex("#777777", "#FFFFFF") < 4.5
    assert a11y.contrast_ratio_hex("#949494", "#FFFFFF") >= 3.0
    assert a11y.contrast_ratio_hex("#959595", "#FFFFFF") < 3.0

    assert a11y.contrast_ratio_hex("#000000", "#FFFFFF") == pytest.approx(21.0, abs=1e-12)
    assert a11y.contrast_ratio_hex("#FFFFFF", "#000000") == pytest.approx(21.0, abs=1e-12)
    assert a11y.contrast_ratio_hex("#1E3A8A", "#1E3A8A") == 1.0
    assert a11y.contrast_ratio_hex("#1E3A8A", "#FEF2F2") == pytest.approx(
        a11y.contrast_ratio_hex("#FEF2F2", "#1E3A8A"), abs=1e-12
    )
    assert a11y.relative_luminance_rgb8((0, 0, 0)) == 0.0
    assert a11y.relative_luminance_rgb8((255, 255, 255)) == pytest.approx(1.0, abs=1e-12)

    cr_b = a11y.contrast_ratio_from_luminance(0.0, a11y.EQUAL_CONTRAST_L)
    cr_w = a11y.contrast_ratio_from_luminance(1.0, a11y.EQUAL_CONTRAST_L)
    assert cr_b == pytest.approx(cr_w, abs=1e-12)
    assert cr_b > 4.5

    with pytest.raises(ValueError, match="Invalid hex"):
        a11y.contrast_ratio_hex("bad", "#FFFFFF")


def test_cvd_methods_and_errors() -> None:
    d_self_v, _ = a11y.color_pair_distance((30, 58, 138), (30, 58, 138), "vienot_lms_lab")
    d_self_m, _ = a11y.color_pair_distance((30, 58, 138), (30, 58, 138), "machado_lab")
    assert d_self_v == 0.0
    assert d_self_m == 0.0

    # Crimson vs olive collapses under Deuteranopia in both models
    dv, kv = a11y.color_pair_distance((0xB9, 0x1C, 0x1C), (0x4D, 0x7C, 0x0F), "vienot_lms_lab")
    dm, km = a11y.color_pair_distance((0xB9, 0x1C, 0x1C), (0x4D, 0x7C, 0x0F), "machado_lab")
    assert dv < 10.0 and kv == "D"
    assert dm < 10.0 and km == "D"

    with pytest.raises(ValueError, match="Unsupported cvd_method"):
        a11y.color_pair_distance((0, 0, 0), (255, 255, 255), "invalid")
    with pytest.raises(ValueError, match="Unsupported cvd_method"):
        a11y.audit_deck_accessibility(cvd_method="invalid")


def test_suggest_contrast_fix_property_suite() -> None:
    rng = random.Random(20261229)

    def _rhex() -> str:
        return f"#{rng.randint(0, 255):02X}{rng.randint(0, 255):02X}{rng.randint(0, 255):02X}"

    assert a11y.suggest_contrast_fix("bad", "#FFFFFF")["fixable"] is False
    assert a11y.suggest_contrast_fix("#000000", "bad")["fixable"] is False

    # Already passing pair
    ok_res = a11y.suggest_contrast_fix("#1E293B", "#FFFFFF", 4.5)
    assert ok_res["fixable"] is True
    assert ok_res["already_ok"] is True
    assert ok_res["direction"] == "none"

    # Unfixable AAA on mid-gray
    unfix = a11y.suggest_contrast_fix("#FFFFFF", "#767676", 7.0)
    assert unfix["fixable"] is False
    assert unfix["reason"] == "IMPOSSIBLE_ON_BG"
    assert unfix["max_achievable_ratio"] < 7.0

    # 300 AA 4.5 + 300 AA 3.0 + 300 AAA 7.0 + 256 exhaustive grayscale = 1,156 checks
    for target, must_fix in ((4.5, True), (3.0, True), (7.0, False)):
        for _ in range(300):
            fg, bg = _rhex(), _rhex()
            res = a11y.suggest_contrast_fix(fg, bg, target)
            l_bg = a11y.relative_luminance_rgb8(a11y.parse_hex_rgb8(bg))  # type: ignore[arg-type]
            max_cr = max(
                a11y.contrast_ratio_from_luminance(0.0, l_bg),
                a11y.contrast_ratio_from_luminance(1.0, l_bg),
            )
            if must_fix:
                assert res["fixable"] is True
            assert res["fixable"] == (max_cr >= target)
            if res["fixable"]:
                fx = res["fixed_hex"]
                assert a11y.contrast_ratio_hex(fx, bg) >= target
                again = a11y.suggest_contrast_fix(fx, bg, target)
                assert again["already_ok"] is True and again["fixed_hex"] == fx

    for g in range(256):
        bg = f"#{g:02X}{g:02X}{g:02X}"
        res_aa = a11y.suggest_contrast_fix("#808080", bg, 4.5)
        assert res_aa["fixable"] is True
        assert a11y.contrast_ratio_hex(res_aa["fixed_hex"], bg) >= 4.5


def test_audit_default_theme_and_published_palettes() -> None:
    res_v = a11y.audit_deck_accessibility(DEFAULT_THEME, cvd_method="vienot_lms_lab", cvd_min_delta_e=10.0)
    res_m = a11y.audit_deck_accessibility(DEFAULT_THEME, cvd_method="machado_lab", cvd_min_delta_e=10.0)
    assert res_v["verdict"] == "PASS" and res_v["issue_codes"] == []
    assert res_m["verdict"] == "PASS" and res_m["issue_codes"] == []
    assert res_v["informational"]["dim_ink_on_dim_fill_ratio"] == pytest.approx(2.34, abs=0.02)
    assert res_v["summary"]["cvd_pairs_checked"] == 9
    assert res_v["min_cvd_delta"] is not None and res_v["min_cvd_delta"] > 10.0

    okabe = {
        "bg": "#FFFFFF", "surface": "#FFFFFF", "ink": "#1E293B", "muted": "#475569",
        "border_strong": "#64748B", "primary": "#005A8D", "recommendation": "#006B4E",
        "risk": "#A84900", "warn": "#7A5200",
        "chart_series_1": "#0072B2", "chart_series_2": "#D55E00",
        "chart_series_3": "#009E73", "chart_series_4": "#CC79A7",
    }
    res_ok = a11y.audit_deck_accessibility(okabe, merge_default_theme=False)
    assert res_ok["verdict"] == "PASS"


def test_audit_detects_all_four_rules_and_theme_path(tmp_path: Path) -> None:
    bad_theme = {
        "primary": "not-a-hex",
        "muted": "#9CA3AF",
        "border_strong": "#E2E8F0",
        "chart_series_3": "#FACC15",
        "risk": "#B91C1C",
        "recommendation": "#4D7C0F",
    }
    extra = [
        {"name": "bad_pair", "fg": "zzz", "bg": "#FFFFFF"},
        {"name": "large_low", "fg": "#A3A3A3", "bg": "#FFFFFF", "is_large_text": True},
        {"name": "aaa_unfix", "fg": "#000000", "bg": "#767676", "min_ratio": 7.0},
    ]
    res = a11y.audit_deck_accessibility(theme=bad_theme, extra_pairs=extra)
    assert res["verdict"] == "FAIL"
    assert set(res["issue_codes"]) == {
        "A11Y_INVALID_HEX",
        "A11Y_TEXT_CONTRAST_FAIL",
        "A11Y_LARGE_OR_UI_CONTRAST_FAIL",
        "A11Y_CVD_CONFLICT",
    }
    # Contrast fixes must satisfy target whenever fixable
    for v in res["violations"]:
        if v.get("pair") == "aaa_unfix":
            assert v["fix"]["fixable"] is False
        elif "fix" in v:
            assert v["fix"]["fixable"] is True
            assert v["fix"]["fixed_ratio"] >= v["min_ratio"]

    # theme_path with nested palette key & invalid token preserved
    tpath = tmp_path / "theme.json"
    tpath.write_text(json.dumps({"palette": {"muted": "#A1A1AA", "accent": "bad"}}), encoding="utf-8")
    res_fp = a11y.audit_deck_accessibility(theme_path=str(tpath))
    assert "A11Y_INVALID_HEX" in res_fp["issue_codes"]
    assert "A11Y_TEXT_CONTRAST_FAIL" in res_fp["issue_codes"]

    # 6-series chart checks C(6, 2) = 15 pairs when merge_default_theme=False
    th6 = {
        "bg": "#FFFFFF",
        "surface": "#FFFFFF",
        "chart_series_1": "#1E3A8A",
        "chart_series_2": "#0F766E",
        "chart_series_3": "#B45309",
        "chart_series_4": "#6D28D9",
        "chart_series_5": "#2563EB",
        "chart_series_6": "#7C3AED",
    }
    res6 = a11y.audit_deck_accessibility(th6, merge_default_theme=False)
    assert res6["summary"]["cvd_pairs_checked"] == 15
    assert "A11Y_CVD_CONFLICT" in res6["issue_codes"]

    # Parameter override test: relaxing cvd_min_delta_e silences borderline conflict
    res_relaxed = a11y.audit_deck_accessibility(
        {"risk": "#B91C1C", "recommendation": "#4D7C0F"},
        cvd_min_delta_e=1.0,
    )
    assert "A11Y_CVD_CONFLICT" not in res_relaxed["issue_codes"]


def test_suggest_multi_bg_token_fixes_one_pass() -> None:
    # Multi-background regression: muted on bg (#FFFFFF) + surface (#F8FAFC) must resolve in 1 pass
    res_bad = a11y.audit_deck_accessibility({"muted": "#9CA3AF"})
    assert "muted" in res_bad["token_fixes"]
    mfix = res_bad["token_fixes"]["muted"]
    assert mfix["fixable"] is True
    assert mfix["backgrounds_checked"] == 2
    res_recheck = a11y.audit_deck_accessibility({"muted": mfix["fixed_hex"]})
    assert res_recheck["verdict"] == "PASS"

    # Dark-mode multi-background (bg + surface) 1-pass lighten fix
    dark_bad = {
        "bg": "#0F172A", "surface": "#1E293B", "ink": "#F8FAFC", "muted": "#475569",
        "border_strong": "#94A3B8", "primary": "#93C5FD", "recommendation": "#5EEAD4",
        "risk": "#F97316", "warn": "#FACC15",
    }
    res_dark = a11y.audit_deck_accessibility(dark_bad, merge_default_theme=False)
    dfix = res_dark["token_fixes"]["muted"]
    assert dfix["fixable"] is True and dfix["direction"] == "lighten"
    dark_fixed = dict(dark_bad, muted=dfix["fixed_hex"])
    assert a11y.audit_deck_accessibility(dark_fixed, merge_default_theme=False)["verdict"] == "PASS"

    # Conflicting black + white backgrounds simultaneously impossible at 4.5:1
    imp = a11y.suggest_multi_bg_contrast_fix("#808080", [("#000000", 4.5), ("#FFFFFF", 4.5)])
    assert imp["fixable"] is False and imp["reason"] == "IMPOSSIBLE_ACROSS_BACKGROUNDS"

    # Invalid inputs and already-passing case
    assert a11y.suggest_multi_bg_contrast_fix("bad", [("#FFFFFF", 4.5)])["fixable"] is False
    assert a11y.suggest_multi_bg_contrast_fix("#000000", [])["fixable"] is False
    assert a11y.suggest_multi_bg_contrast_fix("#000000", [("bad", 4.5)])["fixable"] is False
    ok = a11y.suggest_multi_bg_contrast_fix("#1E293B", [("#FFFFFF", 4.5), ("#F8FAFC", 4.5)])
    assert ok["fixable"] is True and ok["already_ok"] is True and ok["direction"] == "none"

    # Randomized 200 multi-bg light & dark cases: 100% 1-pass satisfaction & idempotence
    rng = random.Random(20261230)
    for idx in range(200):
        fg = f"#{rng.randint(0, 255):02X}{rng.randint(0, 255):02X}{rng.randint(0, 255):02X}"
        if idx % 2 == 0:
            # Light backgrounds (L_bg >= ~0.85)
            bgs = [("#FFFFFF", 4.5), ("#F8FAFC", 4.5), ("#F1F5F9", 4.5)]
        else:
            # Dark backgrounds
            bgs = [("#0F172A", 4.5), ("#1E293B", 4.5)]
        fix = a11y.suggest_multi_bg_contrast_fix(fg, bgs)
        assert fix["fixable"] is True
        fx = fix["fixed_hex"]
        for bg, tgt in bgs:
            assert a11y.contrast_ratio_hex(fx, bg) >= tgt
        again = a11y.suggest_multi_bg_contrast_fix(fx, bgs)
        assert again["already_ok"] is True and again["fixed_hex"] == fx
