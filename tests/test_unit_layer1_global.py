"""Unit tests for Layer 1 v2 global & structural math tools (4 new tools)."""

from __future__ import annotations

import numpy as np
import pytest

from slide_logic.layer1_geometry import DemoEmbedder, SlideLogicEngine


@pytest.fixture(scope="module")
def l1() -> SlideLogicEngine:
    return SlideLogicEngine(DemoEmbedder())


def test_rank_information_contribution_basic_and_duplicate(l1: SlideLogicEngine):
    # Short input (<2 items)
    short = l1.rank_information_contribution(["単一項目"])
    assert short["status"] == "OK" and short["item_count"] == 1 and short["duplicate_pairs"] == []

    # Exact duplicate item must yield delta_f == 0 and WARN
    res = l1.rank_information_contribution(
        [
            "顧客接触履歴を一元化して属人化を解消する",
            "売上予測精度を向上させて四半期計画を安定化する",
            "顧客接触履歴を一元化して属人化を解消する",
            "導入コストを圧縮し初年度黒字化を達成する",
        ],
        parent="CRM導入効果",
    )
    assert res["status"] == "WARN"
    assert res["ranking_low_to_high"][0]["delta_f"] == pytest.approx(0.0, abs=1e-4)
    assert any(set(p["pair"]) == {0, 2} for p in res["duplicate_pairs"])


def test_audit_mece_coverage_with_and_without_refs(l1: SlideLogicEngine):
    short = l1.audit_mece_coverage("親", ["一つだけ"])
    assert short["status"] == "OK" and short["ce"]["available"] is False

    no_ref = l1.audit_mece_coverage(
        "CRM導入評価",
        ["営業負荷の軽減", "データ一元化", "コスト回収", "セキュリティ確保"],
    )
    assert no_ref["ce"]["available"] is False
    assert no_ref["ce"]["level"] == "INFO"
    assert 0.0 <= no_ref["me"]["effective_rank_ratio"] <= 1.01

    with_ref = l1.audit_mece_coverage(
        "CRM導入評価",
        ["営業負荷の軽減", "データ一元化", "コスト回収", "セキュリティ確保"],
        ref_aspects=["入力負荷", "予測精度", "初期費用", "権限管理"],
    )
    assert with_ref["ce"]["available"] is True
    assert len(with_ref["ce"]["aspect_gaps"]) == 4
    assert with_ref["status"] in ("OK", "REVIEW", "WARN")


def test_lint_deck_flow_invariants_and_mutual_exclusion(l1: SlideLogicEngine):
    short = l1.lint_deck_flow(["頁1", "頁2"])
    assert short["status"] == "OK" and short["tortuosity"] == 1.0

    slides = [
        "現行業務で商談管理が属人化し失注リスクが高い",
        "スプレッドシート分断により進捗確認が遅れている",
        "クラウドCRM導入で顧客データと進捗を一元化する",
        "現行業務で商談管理が属人化し失注リスクが高い",  # exact non-adjacent repeat of slide 0
        "段階展開スケジュールと移行研修を完了して定着させる",
    ]
    res = l1.lint_deck_flow(slides)
    assert res["tortuosity"] >= 1.0 - 1e-6
    assert len(res["redundancies"]) >= 1
    assert res["redundancies"][0]["pair"] == [0, 3]
    # Mutual exclusion: slide 3 flagged as WARN redundancy must not appear in Tier 2 backtracks
    warn_red_targets = {r["pair"][1] for r in res["redundancies"] if r["level"] == "WARN"}
    bt_indices = {b["slide_index"] for b in res["backtracks"]}
    assert warn_red_targets.isdisjoint(bt_indices)


def test_lint_matrix_axes_validation_dedup_and_anova(l1: SlideLogicEngine):
    with pytest.raises(ValueError):
        l1.lint_matrix_axes(["A"], [["1"], ["2"]])
    with pytest.raises(ValueError):
        l1.lint_matrix_axes(["A", "B"], [["1", "2"], ["3"]])

    # Duplicate columns trigger deduped ANOVA without breaking identity SST = SS_row + SS_col + SS_resid
    res = l1.lint_matrix_axes(
        headers=["案", "効果", "効果（重複）", "費用"],
        rows=[
            ["標準案", "工数20%削減", "工数20%削減", "初期100万円"],
            ["拡張案", "工数40%削減", "工数40%削減", "初期250万円"],
            ["軽量案", "工数10%削減", "工数10%削減", "初期50万円"],
        ],
    )
    assert res["shape"] == [3, 4]
    assert res["anova_energy_balance_err"] < 1e-9
    assert len(res["duplicate_columns"]) >= 1
    assert res["duplicate_columns"][0]["col_indices"] == [1, 2]
    assert res["duplicate_columns"][0]["level"] == "WARN"
    assert "効果（重複）" in res["anova_deduped_columns"]
    assert len(res["column_granularity"]) == 4


def test_scale_free_helpers_ratio_invariance():
    # Direct numerical sanity check matching Lean 4 Layer1Global theorems
    a, b, alpha = 3.2, 1.6, 7.5
    assert (alpha * a) / (alpha * b) == pytest.approx(a / b)
    mat = np.array([
        [[1.0, 2.0], [3.0, 1.0], [0.5, 4.0]],
        [[2.0, 0.0], [1.0, 5.0], [3.0, 2.0]],
        [[0.0, 3.0], [4.0, 2.0], [2.0, 1.0]],
    ])
    mu = np.mean(mat, axis=(0, 1), keepdims=True)
    alpha_r = np.mean(mat, axis=1, keepdims=True) - mu
    beta_c = np.mean(mat, axis=0, keepdims=True) - mu
    eps = mat - mu - alpha_r - beta_c
    sst = float(np.sum((mat - mu) ** 2))
    ss_decomp = float(3 * np.sum(alpha_r ** 2) + 3 * np.sum(beta_c ** 2) + np.sum(eps ** 2))
    assert sst == pytest.approx(ss_decomp, abs=1e-12)


def test_mcp_layer1_global_tool_wrappers():
    import asyncio
    import json
    import slide_logic_mcp as srv

    holder = srv.DualLazyEngineHolder("demo", "demo", demo=True)
    mcp = srv.build_mcp_server(holder)

    def call(name: str, args: dict):
        res = asyncio.run(mcp.call_tool(name, args))
        if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], dict):
            return res[1]
        return json.loads(res[0].text)

    r1 = call("rank_information_contribution", {"items": ["a", "b", "a"], "parent": "p"})
    assert r1["status"] == "WARN"
    r2 = call("audit_mece_coverage", {"parent": "p", "items": ["a", "b", "c"], "ref_aspects": ["x", "y"]})
    assert r2["ce"]["available"] is True
    r3 = call("lint_deck_flow", {"slides": ["課題", "原因", "解決", "展開"]})
    assert r3["slide_count"] == 4
    r4 = call("lint_matrix_axes", {"headers": ["案", "効果", "費用"], "rows": [["A", "高", "100万"], ["B", "中", "50万"]]})
    assert r4["shape"] == [2, 3]
    assert holder._l2 is None, "Layer 1 global tools must never load Layer 2"
