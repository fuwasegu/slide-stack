"""Layer 1: Exact rational cross-slide numeric, unit & arithmetic consistency auditor.

Pure deterministic Python (`fractions.Fraction` + `re` only) — zero ML imports and zero
numpy dependency (0-second startup).

Enforces 4 exact structured audit rules:
  1. `NUM_CROSS_SLIDE_CONFLICT`: entries in `metric_ledger` sharing canonical key
     `(entity, metric, period)` with compatible unit dimensions whose canonical values
     disagree beyond rounding tolerance.
  2. `NUM_UNIT_MISMATCH`: incompatible unit dimensions mixed within the same
     `(entity, metric, period)` key, within a `Matrix` numeric column, or inside a formula.
  3. `NUM_BREAKDOWN_SUM_MISMATCH`: `Chart(stacked_bar)` share stacks deviating from 100%,
     `Matrix` total rows (`合計`/`計`/`総計`/`Total`) deviating from component sums, or
     structured `breakdowns[]` deviating from stated totals.
  4. `NUM_FORMULA_CONFLICT`: exact verification of `payback_months`, `reduction_pct`,
     `growth_pct`, and `roi_pct`.

All rounding tolerances are explicit parameters and support `0.0` for strict exact equality.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

# unit_label -> (dimension, exact Fraction multiplier to canonical base unit)
UNIT_TABLE: dict[str, tuple[str, Fraction]] = {
    "円": ("JPY", Fraction(1)),
    "千円": ("JPY", Fraction(1_000)),
    "万円": ("JPY", Fraction(10_000)),
    "億円": ("JPY", Fraction(100_000_000)),
    "兆円": ("JPY", Fraction(1_000_000_000_000)),
    "ドル": ("USD", Fraction(1)),
    "千ドル": ("USD", Fraction(1_000)),
    "百万ドル": ("USD", Fraction(1_000_000)),
    "億ドル": ("USD", Fraction(100_000_000)),
    "ヶ月": ("duration_month", Fraction(1)),
    "か月": ("duration_month", Fraction(1)),
    "ヵ月": ("duration_month", Fraction(1)),
    "カ月": ("duration_month", Fraction(1)),
    "月": ("duration_month", Fraction(1)),
    "四半期": ("duration_month", Fraction(3)),
    "年": ("duration_month", Fraction(12)),
    "時間": ("work_hour", Fraction(1)),
    "分": ("work_hour", Fraction(1, 60)),
    "日": ("work_hour", Fraction(24)),
    "%": ("pct", Fraction(1)),
    "％": ("pct", Fraction(1)),
    "pt": ("pct_point", Fraction(1)),
    "ポイント": ("pct_point", Fraction(1)),
    "倍": ("multiple", Fraction(1)),
}

TOTAL_ROW_LABELS: frozenset[str] = frozenset({"合計", "計", "総計", "total", "Total", "TOTAL"})

_COUNT_UNITS = ["件", "名", "社", "台", "拠点", "店舗", "人"]
_UNIT_PAT = "|".join(
    sorted((re.escape(k) for k in list(UNIT_TABLE.keys()) + _COUNT_UNITS), key=len, reverse=True)
)
RE_NUM_UNIT = re.compile(rf"^\s*([+-]?[0-9][0-9,]*(?:\.[0-9]+)?)\s*({_UNIT_PAT})\s*$")


def _to_fraction(val: int | float | str) -> Fraction:
    return Fraction(str(val).replace(",", "").strip())


def normalize_quantity(value: int | float | str, unit: str) -> tuple[str, Fraction]:
    """Convert `(value, unit)` into `(dimension, exact_canonical_fraction)`."""
    u = str(unit).strip()
    f = _to_fraction(value)
    if u in UNIT_TABLE:
        dim, factor = UNIT_TABLE[u]
        return dim, f * factor
    return f"count:{u}", f


def parse_cell_quantity(cell_text: Any) -> tuple[str, Fraction, str] | None:
    """Parse a Matrix cell string like `'1,200万円'` into `(dim, canon, unit)`."""
    m = RE_NUM_UNIT.match(str(cell_text))
    if not m:
        return None
    val_str, unit = m.group(1), m.group(2)
    dim, canon = normalize_quantity(val_str, unit)
    return dim, canon, unit


def _rel_diff(a: Fraction, b: Fraction) -> float:
    denom = max(abs(float(a)), abs(float(b)), 1e-12)
    return abs(float(a - b)) / denom


def _exceeds_tol(a: Fraction, b: Fraction, rel_tol: float, abs_tol: float) -> bool:
    if a == b:
        return False
    if rel_tol == 0.0 and abs_tol == 0.0:
        return True
    abs_err = abs(float(a - b))
    return _rel_diff(a, b) > rel_tol and abs_err > abs_tol


def audit_deck_numbers(
    metric_ledger: list[dict[str, Any]] | None = None,
    charts: list[dict[str, Any]] | None = None,
    matrices: list[dict[str, Any]] | None = None,
    breakdowns: list[dict[str, Any]] | None = None,
    formulas: list[dict[str, Any]] | None = None,
    conflict_rel_tol: float = 0.015,
    sum_rel_tol: float = 0.01,
    sum_abs_tol: float = 1.0,
    formula_rel_tol: float = 0.02,
    formula_abs_tol: float = 0.55,
) -> dict[str, Any]:
    """Audit cross-slide numeric consistency, unit dimensions, breakdowns, and formulas."""
    ledger = metric_ledger or []
    chart_list = charts or []
    matrix_list = matrices or []
    breakdown_list = breakdowns or []
    formula_list = formulas or []

    issues: list[dict[str, Any]] = []

    # 1 & 2. Cross-slide metric ledger conflicts & unit mismatches
    by_key: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for entry in ledger:
        key = (
            str(entry.get("entity", "")).strip(),
            str(entry.get("metric", "")).strip(),
            str(entry.get("period", "")).strip(),
        )
        dim, canon = normalize_quantity(entry["value"], entry["unit"])
        by_key.setdefault(key, []).append({**entry, "dim": dim, "canon": canon})

    for key, entries in by_key.items():
        if len(entries) < 2:
            continue
        dims = sorted({e["dim"] for e in entries})
        target = "/".join(key)
        if len(dims) > 1:
            issues.append({
                "code": "NUM_UNIT_MISMATCH",
                "severity": "warning",
                "target": target,
                "detail": f"同一指標キーで互換性のない次元が混在しています: {', '.join(dims)}",
            })
            continue
        vals = [e["canon"] for e in entries]
        vmin, vmax = min(vals), max(vals)
        if _exceeds_tol(vmin, vmax, conflict_rel_tol, 0.0):
            slides = sorted({str(e.get("slide", "?")) for e in entries})
            issues.append({
                "code": "NUM_CROSS_SLIDE_CONFLICT",
                "severity": "warning",
                "target": target,
                "detail": (
                    f"頁間で数値が食い違っています ({', '.join(slides)}): "
                    f"{float(vmin):.4g} vs {float(vmax):.4g} ({dims[0]})"
                ),
            })

    # 3a. Chart stacked_bar share sum == 100%
    for ch in chart_list:
        if ch.get("variant") == "stacked_bar" and (ch.get("is_share") or ch.get("unit") == "%"):
            cats = ch.get("categories") or []
            series = ch.get("series") or []
            for ci, cname in enumerate(cats):
                total = sum(_to_fraction(s["values"][ci]) for s in series if ci < len(s.get("values") or []))
                if _exceeds_tol(total, Fraction(100), sum_rel_tol, sum_abs_tol):
                    issues.append({
                        "code": "NUM_BREAKDOWN_SUM_MISMATCH",
                        "severity": "warning",
                        "target": f"{ch.get('id', 'chart')}.{cname}",
                        "detail": f"積み上げ構成比の合計が 100% になりません ({float(total):.2f}%)。",
                    })

    # 3b & 2b. Matrix column dimension consistency & total-row verification
    for mx in matrix_list:
        rows = mx.get("rows") or []
        cols = mx.get("cols") or []
        mx_id = str(mx.get("id", "matrix"))
        for ci in range(len(cols)):
            comp_vals: list[tuple[str, Fraction]] = []
            tot_val: tuple[str, Fraction] | None = None
            for r in rows:
                if ci >= len(r):
                    continue
                lbl = str(r[0]).strip() if r else ""
                parsed = parse_cell_quantity(r[ci])
                if parsed is None:
                    continue
                dim, canon, _ = parsed
                if lbl in TOTAL_ROW_LABELS:
                    tot_val = (dim, canon)
                else:
                    comp_vals.append((dim, canon))
            all_dims = sorted({d for d, _ in comp_vals} | ({tot_val[0]} if tot_val else set()))
            if len(all_dims) > 1:
                issues.append({
                    "code": "NUM_UNIT_MISMATCH",
                    "severity": "warning",
                    "target": f"{mx_id}.col{ci}",
                    "detail": f"表の同一列に異なる単位次元が混在しています: {', '.join(all_dims)}",
                })
            elif tot_val is not None and comp_vals:
                expected = sum((v for _, v in comp_vals), Fraction(0))
                if _exceeds_tol(tot_val[1], expected, sum_rel_tol, sum_abs_tol):
                    issues.append({
                        "code": "NUM_BREAKDOWN_SUM_MISMATCH",
                        "severity": "warning",
                        "target": f"{mx_id}.col{ci}",
                        "detail": f"合計行 ({float(tot_val[1]):.4g}) と構成要素の和 ({float(expected):.4g}) が一致しません。",
                    })

    # 3c. Explicit structured breakdowns
    for bd in breakdown_list:
        label = str(bd.get("label", "breakdown"))
        comps = bd.get("components") or []
        stated = bd.get("stated_total")
        if not comps or not isinstance(stated, dict):
            continue
        norm_comps = [normalize_quantity(c["value"], c["unit"]) for c in comps]
        st_dim, st_val = normalize_quantity(stated["value"], stated["unit"])
        all_dims = sorted({d for d, _ in norm_comps} | {st_dim})
        if len(all_dims) > 1:
            issues.append({
                "code": "NUM_UNIT_MISMATCH",
                "severity": "warning",
                "target": label,
                "detail": f"内訳と合計で単位次元が一致しません: {', '.join(all_dims)}",
            })
        else:
            expected = sum((v for _, v in norm_comps), Fraction(0))
            if _exceeds_tol(st_val, expected, sum_rel_tol, sum_abs_tol):
                issues.append({
                    "code": "NUM_BREAKDOWN_SUM_MISMATCH",
                    "severity": "warning",
                    "target": label,
                    "detail": f"記載合計 ({float(st_val):.4g}) と内訳和 ({float(expected):.4g}) が一致しません。",
                })

    # 4. Exact rational business formula checks
    for fm in formula_list:
        kind = str(fm.get("kind", "")).strip().lower()
        label = str(fm.get("label") or kind)
        st_dim, st_val = normalize_quantity(fm["stated"]["value"], fm["stated"]["unit"])
        expected_dim: str | None = None
        expected_val: Fraction | None = None

        if kind == "payback_months":
            c_dim, c_val = normalize_quantity(fm["initial_cost"]["value"], fm["initial_cost"]["unit"])
            b_dim, b_val = normalize_quantity(fm["annual_benefit"]["value"], fm["annual_benefit"]["unit"])
            if c_dim != b_dim or b_val == 0:
                issues.append({
                    "code": "NUM_UNIT_MISMATCH",
                    "severity": "warning",
                    "target": label,
                    "detail": "回収期間の費用と年間効果の次元不一致またはゼロ除算です。",
                })
                continue
            expected_dim = "duration_month"
            expected_val = c_val / (b_val / Fraction(12))
        elif kind in ("reduction_pct", "growth_pct"):
            b_dim, b_val = normalize_quantity(fm["before"]["value"], fm["before"]["unit"])
            a_dim, a_val = normalize_quantity(fm["after"]["value"], fm["after"]["unit"])
            if b_dim != a_dim or b_val == 0:
                issues.append({
                    "code": "NUM_UNIT_MISMATCH",
                    "severity": "warning",
                    "target": label,
                    "detail": "増減率の前後値の次元不一致またはゼロ除算です。",
                })
                continue
            expected_dim = "pct"
            delta = (b_val - a_val) if kind == "reduction_pct" else (a_val - b_val)
            expected_val = delta / b_val * Fraction(100)
        elif kind == "roi_pct":
            c_dim, c_val = normalize_quantity(fm["cost"]["value"], fm["cost"]["unit"])
            b_dim, b_val = normalize_quantity(fm["benefit"]["value"], fm["benefit"]["unit"])
            if c_dim != b_dim or c_val == 0:
                issues.append({
                    "code": "NUM_UNIT_MISMATCH",
                    "severity": "warning",
                    "target": label,
                    "detail": "ROI の費用と便益の次元不一致またはゼロ除算です。",
                })
                continue
            expected_dim = "pct"
            expected_val = (b_val - c_val) / c_val * Fraction(100)

        if expected_val is not None and expected_dim is not None:
            if st_dim != expected_dim:
                issues.append({
                    "code": "NUM_UNIT_MISMATCH",
                    "severity": "warning",
                    "target": label,
                    "detail": f"検算結果の単位次元不一致: 記載={st_dim}, 期待={expected_dim}",
                })
            elif _exceeds_tol(st_val, expected_val, formula_rel_tol, formula_abs_tol):
                issues.append({
                    "code": "NUM_FORMULA_CONFLICT",
                    "severity": "warning",
                    "target": label,
                    "detail": (
                        f"数式検算が一致しません ({kind}): "
                        f"記載={float(st_val):.2f} vs 検算={float(expected_val):.2f} ({expected_dim})"
                    ),
                })

    return {
        "verdict": "PASS" if not issues else "WARN",
        "issue_count": len(issues),
        "issues": issues,
        "issue_codes": sorted({i["code"] for i in issues}),
        "checked_counts": {
            "ledger_groups": len(by_key),
            "charts": len(chart_list),
            "matrices": len(matrix_list),
            "breakdowns": len(breakdown_list),
            "formulas": len(formula_list),
        },
        "tolerances": {
            "conflict_rel_tol": conflict_rel_tol,
            "sum_rel_tol": sum_rel_tol,
            "sum_abs_tol": sum_abs_tol,
            "formula_rel_tol": formula_rel_tol,
            "formula_abs_tol": formula_abs_tol,
        },
    }
