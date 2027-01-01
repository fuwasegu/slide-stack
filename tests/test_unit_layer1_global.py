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


def test_2pt_calibrated_mece_total_collapse_and_deck_flow_guards():
    from slide_logic.layer1_geometry import CAL_TOPIC_CLUSTERS, SlideLogicEngine

    class _CalibratedStubEmbedder:
        """Deterministic orthogonal-cluster embedder with clean cal_same < cal_cross."""

        model_name = "STUB-CALIBRATED"

        def __init__(self):
            self.dim = 32
            self._map: dict[str, int] = {}
            for cid, (_, grp) in enumerate(CAL_TOPIC_CLUSTERS):
                for s in grp:
                    self._map[s] = cid

        def token_count(self, text: str) -> int:
            return max(1, len(text) // 2)

        def encode_many(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
            out = np.zeros((len(texts), self.dim), dtype=np.float64)
            for i, t in enumerate(texts):
                if t in self._map:
                    cid = self._map[t]
                    # Shared anisotropic mean + cluster component + within-cluster variation
                    # (cal_same ≈ 0.20, cal_cross ≈ 0.30, span ≈ 0.10, matching real embeddings)
                    out[i, 0] = 0.85
                    out[i, 1 + (cid % 8)] = 0.35
                    idx_in = CAL_TOPIC_CLUSTERS[cid][1].index(t)
                    out[i, 10 + idx_in] = 0.45
                elif t.startswith("DUP"):
                    out[i, 20] = 1.0
                    out[i, 21 + (i % 3)] = 0.05
                elif t.startswith("IND"):
                    out[i, 24 + (i % 4)] = 1.0
                elif t.startswith("FLOW_OPEN"):
                    out[i, 28] = 1.0
                elif t.startswith("FLOW_MID1"):
                    out[i, 28] = 0.90
                    out[i, 29] = 0.43
                elif t.startswith("FLOW_NOISE"):
                    out[i, 30] = 1.0
                elif t.startswith("FLOW_CLOSE"):
                    out[i, 28] = 0.99
                    out[i, 31] = 0.10
                else:
                    h = sum(ord(c) for c in t) % 16
                    out[i, h] = 1.0
            norms = np.linalg.norm(out, axis=1, keepdims=True)
            return out / np.where(norms > 1e-12, norms, 1.0)

    # 1. DemoEmbedder gracefully disables 2pt checks when cal_cross - cal_same is not separated
    demo_eng = SlideLogicEngine(DemoEmbedder())
    demo_me = demo_eng.audit_mece_coverage("p", ["a", "b", "c"])
    assert "calibrated_2pt" in demo_me["me"]
    assert demo_me["me"]["collapse_level"] in ("OK", "REVIEW", "WARN")

    # 2. Calibrated stub: Total-Collapse [DUP1, DUP2, DUP3] triggers WARN, independent [IND1, IND2, IND3] stays OK
    cal_eng = SlideLogicEngine(_CalibratedStubEmbedder())
    tc = cal_eng.audit_mece_coverage("p", ["DUP1", "DUP2", "DUP3"])
    assert tc["me"]["calibrated_2pt"] is True
    assert tc["me"]["total_collapse_detected"] is True
    assert tc["me"]["level"] == "WARN"
    assert "全面重複検知" in tc["summary"]

    ind = cal_eng.audit_mece_coverage("p", ["IND1", "IND2", "IND3"])
    assert ind["me"]["calibrated_2pt"] is True
    assert ind["me"]["total_collapse_detected"] is False
    assert ind["me"]["mean_dist_2pt"] > 0.0

    # 3. Calibrated stub: step_dist_2pt catches off-topic jump in a 4-slide deck
    fl_jump = cal_eng.lint_deck_flow(["FLOW_OPEN", "FLOW_MID1", "FLOW_NOISE", "FLOW_CLOSE"])
    assert fl_jump["thresholds"]["calibrated_2pt"] is True
    assert fl_jump["status"] == "WARN"
    assert any(j["step_dist_2pt"] is not None and j["step_dist_2pt"] >= 1.60 for j in fl_jump["jumps"])

    # 4. Bookend echo toggle (closing slide echoing opening slide)
    echo_deck = ["FLOW_OPEN", "FLOW_MID1", "FLOW_NOISE", "FLOW_CLOSE"]
    fl_allow = cal_eng.lint_deck_flow(echo_deck, allow_bookend_echo=True)
    fl_strict = cal_eng.lint_deck_flow(echo_deck, allow_bookend_echo=False)
    bt_allow = [b for b in fl_allow["backtracks"] if b["slide_index"] == 3 and b["returns_to_index"] == 0]
    bt_strict = [b for b in fl_strict["backtracks"] if b["slide_index"] == 3 and b["returns_to_index"] == 0]
    if bt_allow:
        assert bt_allow[0]["bookend_echo"] is True and bt_allow[0]["level"] == "OK"
    if bt_strict:
        assert bt_strict[0]["bookend_echo"] is False


def test_audit_title_body_grounding_invariants_and_thresholds() -> None:
    from slide_logic.layer1_geometry import DemoEmbedder, SlideLogicEngine

    eng = SlideLogicEngine(DemoEmbedder())

    # Empty guards
    assert eng.audit_title_body_grounding("", ["項目1"])["status"] == "EMPTY"
    assert eng.audit_title_body_grounding("見出し", [])["status"] == "EMPTY"

    # Normal multi-bullet check + exact Pythagoras identity + range [0, 1]
    res = eng.audit_title_body_grounding(
        "段階的CRM移行がコストとリスク両面で最適案である",
        ["初期費用1,800万円で予算枠内", "パイロット部署で受注率12%向上", "現場負荷を半分以下に抑制"],
    )
    assert res["status"] in ("OK", "REVIEW", "WARN")
    assert 0.0 <= res["subspace_resid"] <= 1.0
    assert res["pythagoras_err"] < 1e-9
    assert isinstance(res["au_gap_au"], float)
    sims = [b["sim_centered"] for b in res["bullet_coverages"]]
    assert sims == sorted(sims)

    # Duplicate bullets (rank-deficient body matrix) must stay numerically stable
    dup = eng.audit_title_body_grounding("CRM導入効果", ["同じ項目", "同じ項目", "同じ項目"])
    assert 0.0 <= dup["subspace_resid"] <= 1.0
    assert dup["pythagoras_err"] < 1e-9

    # Threshold overrides
    ok_ov = eng.audit_title_body_grounding("CRM", ["項目A"], review_resid=1.1, warn_resid=1.2)
    assert ok_ov["status"] == "OK"
    rev_ov = eng.audit_title_body_grounding("CRM", ["項目A"], review_resid=0.0, warn_resid=1.2)
    assert rev_ov["status"] == "REVIEW"
    wrn_ov = eng.audit_title_body_grounding("CRM", ["項目A"], review_resid=0.0, warn_resid=0.0)
    assert wrn_ov["status"] == "WARN"
