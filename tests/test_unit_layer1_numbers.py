"""Unit tests for exact rational cross-slide numeric auditor (`audit_deck_numbers`)."""

from __future__ import annotations

from fractions import Fraction

from slide_logic.layer1_numbers import (
    audit_deck_numbers,
    normalize_quantity,
    parse_cell_quantity,
)


def test_unit_normalization_and_cell_parsing():
    assert normalize_quantity(1200, "万円") == normalize_quantity(0.12, "億円")
    assert normalize_quantity(1.5, "年") == normalize_quantity(18, "ヶ月")
    assert normalize_quantity(60, "分") == normalize_quantity(1, "時間")
    assert normalize_quantity(10, "%")[0] != normalize_quantity(10, "pt")[0]
    dim, canon, unit = parse_cell_quantity("1,200万円")
    assert dim == "JPY" and canon == Fraction(12_000_000) and unit == "万円"
    assert parse_cell_quantity("要確認") is None


def test_clean_deck_with_conversions_periods_and_rounding_passes():
    res = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "CRM", "metric": "初期費用", "period": "導入時", "value": 1200, "unit": "万円"},
            {"slide": "S3", "entity": "CRM", "metric": "初期費用", "period": "導入時", "value": 0.12, "unit": "億円"},
            {"slide": "S1", "entity": "全社", "metric": "売上", "period": "FY2025", "value": 100, "unit": "億円"},
            {"slide": "S2", "entity": "全社", "metric": "売上", "period": "FY2026目標", "value": 150, "unit": "億円"},
            {"slide": "S1", "entity": "単独", "metric": "単発値", "period": "FY2026", "value": 5, "unit": "件"},
        ],
        charts=[
            {
                "id": "share1",
                "variant": "stacked_bar",
                "unit": "%",
                "is_share": True,
                "categories": ["Q1", "Q2"],
                "series": [{"name": "A", "values": [33, 40]}, {"name": "B", "values": [67, 60]}],
            }
        ],
        matrices=[
            {
                "id": "m1",
                "cols": ["項目", "金額"],
                "rows": [["本体", "800万円"], ["改修", "400万円"], ["合計", "1,200万円"]],
            }
        ],
        breakdowns=[
            {
                "label": "予算内訳",
                "components": [{"value": 600, "unit": "万円"}, {"value": 0.06, "unit": "億円"}],
                "stated_total": {"value": 1200, "unit": "万円"},
            }
        ],
        formulas=[
            {
                "kind": "payback_months",
                "label": "回収",
                "initial_cost": {"value": 1200, "unit": "万円"},
                "annual_benefit": {"value": 2400, "unit": "万円"},
                "stated": {"value": 6, "unit": "ヶ月"},
            },
            {
                "kind": "reduction_pct",
                "label": "短縮率",
                "before": {"value": 38, "unit": "分"},
                "after": {"value": 14, "unit": "分"},
                "stated": {"value": 63, "unit": "%"},
            },
            {
                "kind": "growth_pct",
                "label": "成長率",
                "before": {"value": 100, "unit": "万円"},
                "after": {"value": 150, "unit": "万円"},
                "stated": {"value": 50, "unit": "%"},
            },
            {
                "kind": "roi_pct",
                "label": "ROI",
                "cost": {"value": 1000, "unit": "万円"},
                "benefit": {"value": 1500, "unit": "万円"},
                "stated": {"value": 50, "unit": "%"},
            },
        ],
    )
    assert res["verdict"] == "PASS"
    assert res["issues"] == []


def test_all_four_defect_codes_and_strict_zero_tolerance():
    res = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "案件A", "metric": "費用", "period": "導入時", "value": 1200, "unit": "万円"},
            {"slide": "S2", "entity": "案件A", "metric": "費用", "period": "導入時", "value": 0.18, "unit": "億円"},
            {"slide": "S1", "entity": "案件B", "metric": "率", "period": "FY26", "value": 12, "unit": "%"},
            {"slide": "S2", "entity": "案件B", "metric": "率", "period": "FY26", "value": 12, "unit": "pt"},
        ],
        charts=[
            {
                "id": "bad_ch",
                "variant": "stacked_bar",
                "unit": "%",
                "is_share": True,
                "categories": ["FY26"],
                "series": [{"name": "X", "values": [60]}, {"name": "Y", "values": [55]}],
            }
        ],
        matrices=[
            {
                "id": "bad_mx",
                "cols": ["項目", "値"],
                "rows": [["A", "100万円"], ["B", "20%"]],
            },
            {
                "id": "bad_tot",
                "cols": ["項目", "額"],
                "rows": [["A", "500万円"], ["B", "400万円"], ["合計", "1,200万円"]],
            },
        ],
        breakdowns=[
            {
                "label": "bad_bd",
                "components": [{"value": 100, "unit": "万円"}, {"value": 10, "unit": "%"}],
                "stated_total": {"value": 110, "unit": "万円"},
            },
            {
                "label": "bad_bd_sum",
                "components": [{"value": 100, "unit": "万円"}, {"value": 200, "unit": "万円"}],
                "stated_total": {"value": 500, "unit": "万円"},
            },
        ],
        formulas=[
            {
                "kind": "payback_months",
                "label": "bad_pb",
                "initial_cost": {"value": 1200, "unit": "万円"},
                "annual_benefit": {"value": 2400, "unit": "万円"},
                "stated": {"value": 18, "unit": "ヶ月"},
            },
            {
                "kind": "payback_months",
                "label": "bad_pb_dim",
                "initial_cost": {"value": 1200, "unit": "万円"},
                "annual_benefit": {"value": 24, "unit": "名"},
                "stated": {"value": 6, "unit": "ヶ月"},
            },
            {
                "kind": "reduction_pct",
                "label": "bad_red_dim",
                "before": {"value": 10, "unit": "分"},
                "after": {"value": 5, "unit": "件"},
                "stated": {"value": 50, "unit": "%"},
            },
            {
                "kind": "roi_pct",
                "label": "bad_roi_dim",
                "cost": {"value": 100, "unit": "万円"},
                "benefit": {"value": 50, "unit": "社"},
                "stated": {"value": 50, "unit": "%"},
            },
            {
                "kind": "roi_pct",
                "label": "bad_roi_unit",
                "cost": {"value": 100, "unit": "万円"},
                "benefit": {"value": 150, "unit": "万円"},
                "stated": {"value": 50, "unit": "pt"},
            },
        ],
    )
    assert res["verdict"] == "WARN"
    assert set(res["issue_codes"]) == {
        "NUM_CROSS_SLIDE_CONFLICT",
        "NUM_UNIT_MISMATCH",
        "NUM_BREAKDOWN_SUM_MISMATCH",
        "NUM_FORMULA_CONFLICT",
    }

    # Exact zero-tolerance catches even 0.16% rounding difference (38->14 is 63.16%, not 63%)
    strict = audit_deck_numbers(
        formulas=[
            {
                "kind": "reduction_pct",
                "label": "exact_check",
                "before": {"value": 38, "unit": "分"},
                "after": {"value": 14, "unit": "分"},
                "stated": {"value": 63, "unit": "%"},
            }
        ],
        formula_rel_tol=0.0,
        formula_abs_tol=0.0,
    )
    assert strict["verdict"] == "WARN"
    assert strict["issue_codes"] == ["NUM_FORMULA_CONFLICT"]


def test_unit_aliases_longest_match_and_tol_boundaries():
    from fractions import Fraction
    from slide_logic.layer1_numbers import UNIT_TABLE, parse_cell_quantity

    # Verify exact base multipliers for commonly aliased units
    assert UNIT_TABLE["円"] == ("JPY", Fraction(1))
    assert UNIT_TABLE["か月"] == ("duration_month", Fraction(1))
    assert UNIT_TABLE["月"] == ("duration_month", Fraction(1))
    assert UNIT_TABLE["ポイント"] == ("pct_point", Fraction(1))

    # Longest-match regex must parse "万円" before "円"
    q = parse_cell_quantity("1,200万円")
    assert q is not None and q[0] == "JPY" and q[1] == Fraction(12_000_000)

    # Tolerance uses AND (both rel_err > rel_tol AND abs_err > abs_tol):
    # 100 -> 100.5 has rel_err=0.5% (> 0.1%) but abs_err=0.5 (<= 1.0) -> MUST PASS!
    small_abs_ok = audit_deck_numbers(
        formulas=[
            {
                "kind": "reduction_pct",
                "label": "small_abs_tol",
                "before": {"value": 100, "unit": "ポイント"},
                "after": {"value": 50, "unit": "ポイント"},
                "stated": {"value": 50.5, "unit": "%"},
            }
        ],
        formula_rel_tol=0.001,
        formula_abs_tol=1.0,
    )
    assert small_abs_ok["verdict"] == "PASS"

    # Exact zero-tol with identical values MUST PASS
    zero_tol_eq = audit_deck_numbers(
        metric_ledger=[
            {"slide": "S1", "entity": "X", "metric": "期間", "period": "Q1", "value": 3, "unit": "か月"},
            {"slide": "S2", "entity": "X", "metric": "期間", "period": "Q1", "value": 3, "unit": "月"},
        ],
        conflict_rel_tol=0.0,
    )
    assert zero_tol_eq["verdict"] == "PASS"

    # Exact zero-tol on formulas with identical values MUST PASS
    exact_zero_pass = audit_deck_numbers(
        formulas=[
            {
                "kind": "reduction_pct",
                "label": "exact_ok",
                "before": {"value": 100, "unit": "円"},
                "after": {"value": 40, "unit": "円"},
                "stated": {"value": 60, "unit": "%"},
            }
        ],
        formula_rel_tol=0.0,
        formula_abs_tol=0.0,
    )
    assert exact_zero_pass["verdict"] == "PASS"

    # Partial zero-tol: abs_tol=0.0, rel_tol=0.02 allows 1% relative error
    partial_zero = audit_deck_numbers(
        formulas=[
            {
                "kind": "reduction_pct",
                "label": "partial_zero",
                "before": {"value": 100, "unit": "円"},
                "after": {"value": 40, "unit": "円"},
                "stated": {"value": 60.5, "unit": "%"},
            }
        ],
        formula_rel_tol=0.02,
        formula_abs_tol=0.0,
    )
    assert partial_zero["verdict"] == "PASS"
