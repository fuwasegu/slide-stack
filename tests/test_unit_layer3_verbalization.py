"""Exhaustive unit, boundary, adversarial, and invariant tests for `layer3_verbalization.py`."""

from __future__ import annotations

import ast
import random
from pathlib import Path

from slide_logic.layer3_verbalization import (
    OPTIONAL_ROLE_PRESETS,
    inspect_sentence_verbalization,
    is_topic_only_heading,
    lint_verbalization,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
VERB_SRC = REPO_ROOT / "mcp" / "slide_logic" / "layer3_verbalization.py"


def test_zero_ml_and_numpy_imports() -> None:
    tree = ast.parse(VERB_SRC.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"numpy", "torch", "transformers", "sentence_transformers", "pptx", "PIL"})


def test_topic_only_heading_labels_vs_propositions_and_exemptions() -> None:
    positives = [
        "現状の課題",
        "A案とB案の比較",
        "2026年度 予算計画",
        "第2四半期 売上実績",
        "Q3 マーケティング施策一覧",
        "Cloud Migration Overview",
        "KPI Dashboard Summary",
        "実施体制について",
        "原因分析",
        "",
        "   ",
        "2026年度",
    ]
    for p in positives:
        assert is_topic_only_heading(p) is True, f"Should flag topic-only: {p!r}"

    negatives = [
        "B案が費用・リスク両面で優位",
        "原因はデータ分断と手動転記の2点",
        "来期Q1より営業2課でPoCを開始",
        "問い合わせ工数を月180時間から半減",
        "2026年度はエンタープライズ比率を20%から45%へ引き上げる",
        "SLA 99.9%達成には冗長構成への切替が必須",
        "現行ベンダーの契約更新はコスト増のため見送り推奨",
        "店舗別粗利の差は値引き承認ルールのばらつきが要因",
        "第2四半期の解約率は1.2%→2.8%へ急悪化した",
    ]
    for n in negatives:
        assert is_topic_only_heading(n) is False, f"False positive on proposition: {n!r}"

    # Structural divider roles are always exempted
    for exempt_role in ("cover", "divider", "agenda", "appendix_cover"):
        assert is_topic_only_heading("アジェンダ", role=exempt_role) is False


def test_anchor_aware_modifiers_and_non_committal_actions() -> None:
    positives = [
        "業務プロセスを大幅に効率化する",
        "柔軟な開発体制を構築する",
        "開発スピードを迅速化する",
        "顧客満足度を向上させる",
        "社内コミュニケーションを活性化する",
        "今後の方向性を議論する",
        "導入費用を精査する",
        "UI改善などを行って利便性を高める",
        "予算配分を関係部門と調整する",
    ]
    for p in positives:
        issues = inspect_sentence_verbalization(p)
        assert issues, f"Should detect unanchored fluff: {p!r}"

    hard_negatives = [
        "問い合わせ対応工数を月180時間→90時間（50%削減）に効率化する",
        "初回設定を自動化し、導入期間を14日から3日へ大幅に短縮する",
        "2026年5月末までに法務・情シスの承認を得て方式を決定する",
        "権限継承と監査ログを実装してセキュリティ審査を完了させ、リスクを軽減する",
        "来月中に運用ルールを確定し、標準化を完了する",
        "第2四半期開始までにAPI認証をOIDC+mTLSへ移行してセキュリティを強化する",
        "今週金曜までにベンダー3社の見積りを提出させ、選定を決定する",
        "2週間以内にセキュリティ診断報告書を作成・承認し、検討を進める",
    ]
    for n in hard_negatives:
        issues = inspect_sentence_verbalization(n)
        assert not issues, f"False positive on anchored bullet: {n!r} -> {issues}"

    # Toggle flags
    assert inspect_sentence_verbalization("業務を大幅に効率化する", check_modifiers=False) == []
    assert inspect_sentence_verbalization("今後検討を進める", check_actions=False) == []


def test_universal_mode_vs_custom_slots_vs_opt_in_preset() -> None:
    # Empty & invalid inputs
    assert lint_verbalization()["verdict"] == "EMPTY"
    assert lint_verbalization(title="案", role_preset="nonexistent")["verdict"] == "INVALID_INPUT"

    # Universal mode: ZERO forced slot checks!
    uni = lint_verbalization(
        title="B案が費用・リスク両面で優位",
        lead="評価軸3点での比較結果。",
        items=["工数を月180時間→90時間へ50%削減する"],
    )
    assert uni["verdict"] == "PASS"
    assert uni["verbalization_score_pct"] == 100
    assert uni["slot_audit"]["enabled"] is False
    assert uni["slot_audit"]["mode"] == "universal"

    # Custom caller-defined slots with explicit `filled_slots` -> exact set-difference warning
    cust = lint_verbalization(
        title="障害再発防止策を来月完了する",
        items=["監視閾値を30秒へ短縮する"],
        required_slots={"rca": "根本原因", "owner": "担当チーム", "rollback": "切り戻し手順"},
        filled_slots=["rca", "owner"],
    )
    assert cust["verdict"] == "WARN"
    assert cust["slot_audit"]["mode"] == "custom"
    assert cust["slot_audit"]["missing_slots"] == [{"id": "rollback", "label": "切り戻し手順"}]
    assert "VERB_MISSING_SLOT" in cust["issue_codes"]

    # Dict form of filled_slots (all filled -> PASS)
    cust_ok = lint_verbalization(
        title="障害再発防止策を来月完了する",
        items=["監視閾値を30秒へ短縮する"],
        required_slots=["rca", "owner"],
        filled_slots={"rca": True, "owner": True},
    )
    assert cust_ok["verdict"] == "PASS"
    assert cust_ok["slot_audit"]["missing_slots"] == []

    # Custom slots WITHOUT filled_slots -> info hint only (never hard false-warning)
    cust_hint = lint_verbalization(
        title="障害再発防止策を来月完了する",
        required_slots=["法務承認"],
    )
    assert cust_hint["verdict"] == "PASS"
    assert cust_hint["hint_count"] == 1
    assert cust_hint["issue_codes"] == ["VERB_MISSING_SLOT_HINT"]

    # Strictly opt-in convenience preset (text heuristic -> info hints only)
    assert set(OPTIONAL_ROLE_PRESETS.keys()) == {"roadmap", "decision", "problem", "proposal", "risk"}
    pre = lint_verbalization(
        title="来月中に移行手順書を確定し、標準化を完了する",
        items=["情シス担当が手順書を提出する"],
        role_preset="roadmap",
    )
    assert pre["verdict"] == "PASS"
    assert pre["slot_audit"]["mode"] == "preset:roadmap"
    assert pre["slot_audit"]["hint_slots"] == []

    # Custom override extending a preset uses preset regex when slot ID matches
    pre_ext = lint_verbalization(
        title="来月中に移行手順書を確定し、標準化を完了する",
        required_slots={"owner": "owner", "custom_gate": "社内稟議番号"},
        role_preset="roadmap",
    )
    assert pre_ext["slot_audit"]["mode"] == "custom+roadmap"
    assert any(s["id"] == "custom_gate" for s in pre_ext["slot_audit"]["hint_slots"])


def test_score_cap_and_permutation_invariance() -> None:
    # 200 clean bullets + 1 unanchored bullet -> MUST cap score at 99 (never fake 100)
    items = [f"項目{i}の工数を月10時間→5時間へ50%削減する" for i in range(200)] + ["運用を大幅に改善する"]
    res = lint_verbalization(title="B案が費用・リスク両面で優位", items=items)
    assert res["verdict"] == "WARN"
    assert res["warning_count"] == 1
    assert res["verbalization_score_pct"] == 99

    # Permutation invariance across items
    rng = random.Random(7)
    base_items = [
        "業務を大幅に効率化する",
        "工数を月180時間→90時間へ50%削減する",
        "今後検討を進める",
        "5月末までに移行方式を決定する",
    ]
    r1 = lint_verbalization(title="現状の課題", items=base_items, required_slots=["a", "b"], filled_slots=["a"])
    shuf = list(base_items)
    rng.shuffle(shuf)
    r2 = lint_verbalization(title="現状の課題", items=shuf, required_slots=["a", "b"], filled_slots=["a"])
    assert (r1["verdict"], r1["warning_count"], r1["verbalization_score_pct"], r1["issue_codes"]) == (
        r2["verdict"],
        r2["warning_count"],
        r2["verbalization_score_pct"],
        r2["issue_codes"],
    )


def test_adversarial_linguistics_traps_and_contract_assertions() -> None:
    # A1 traps: embedded predicate words inside topic-only noun labels MUST still be caught
    for p in (
        "コスト削減に向けた今後の検討方針",
        "営業効率化の現状と課題",
        "システム移行の進め方について",
        "売上向上施策の一覧",
        "AI導入のメリット・デメリット",
        "セキュリティ強化の方向性",
        "障害発生時の対応フロー",
        "新サービス開始に向けたスケジュール",
        "業務改善アプローチの整理",
        "品質向上に向けた取り組み概要",
    ):
        assert is_topic_only_heading(p) is True, f"Missed topic label trap: {p!r}"

    # A1 concise noun-ending assertions MUST NOT false-positive
    for n in (
        "Q3の売上は前年比120%と過去最高",
        "最大のリスクは移行時のダウンタイム",
        "B社は初期費用ゼロ・月額5万円",
        "結論：A案を採用",
        "導入効果は年間1,200万円",
        "課題は3点（属人化・手作業・検索性）",
        "2026年4月に全社ローンチ",
        "最重要ボトルネックは承認待ちの3日間",
    ):
        assert is_topic_only_heading(n) is False, f"False positive on assertion: {n!r}"

    # A2 traps: calendar years MUST NOT count as quantitative effect anchors; progressive & buzzword fluff caught
    for p in (
        "2026年度に業務を大幅に改善する",
        "2027年に向けて運用を効率化する",
        "いろいろと調整を進めていく",
        "順次対応していく予定です",
        "関係者間で議論を進めていきます",
        "コスト面も含めて総合的に検討していきたい",
        "スピード感を持って進める",
        "シナジーを創出する",
        "付加価値を高める",
        "生産性を高める",
    ):
        assert inspect_sentence_verbalization(p), f"Missed fluff trap: {p!r}"

    for n in (
        "顧客からの問い合わせに24時間365日対応する体制を4月に稼働する",
        "障害発生から15分以内に対応するSLAを来月締結する",
        "改善前後の比較表を右に示す",
        "2026年6月末までに全12拠点への展開を完了し、対応する",
    ):
        assert not inspect_sentence_verbalization(n), f"False positive on anchored trap: {n!r}"

    # Detailed contract assertions (kills remaining mutation survivors)
    inv = lint_verbalization(title="案", role_preset="invalid")
    assert inv["verbalization_score_pct"] == 0
    assert inv["checked_counts"] == {"heading": 0, "sentences": 0, "slots": 0}

    emp = lint_verbalization()
    assert emp["hint_count"] == 0 and emp["checked_counts"] == {"heading": 0, "sentences": 0, "slots": 0}

    no_hd = lint_verbalization(title="現状の課題", check_heading=False)
    assert no_hd["verdict"] == "PASS" and no_hd["checked_counts"]["heading"] == 0
    assert no_hd["checked_counts"]["sentences"] == 1

    div = lint_verbalization(title="現状の課題", slide_role="divider")
    assert div["verdict"] == "PASS" and div["checked_counts"]["heading"] == 0

    hint_only = lint_verbalization(title="B案が優位", required_slots=["x"])
    assert hint_only["verdict"] == "PASS" and "確認ヒント 1 件" in hint_only["summary_ja"]

    # Non-committal action missing ONLY decision (has deadline) vs missing ONLY deadline (has decision)
    miss_dec = inspect_sentence_verbalization("来月中に検討を進める")
    assert miss_dec[0]["missing_anchors"] == ["完了定義・決めること（決定/承認/提出等）"]
    miss_dl = inspect_sentence_verbalization("方針決定に向けて検討を進める")
    assert miss_dl[0]["missing_anchors"] == ["期限・時期"]

    # All-fluff score boundary (>= 0 and < 100) + exact checked_counts
    bad_all = lint_verbalization(title="現状の課題", lead="業務を大幅に効率化する", items=["今後検討を進める"])
    assert bad_all["checked_counts"] == {"heading": 1, "sentences": 3, "slots": 0}
    assert bad_all["warning_count"] == 3
    assert bad_all["verbalization_score_pct"] == 25

    # Preset label preserved when custom dict value == slot id
    pre_lbl = lint_verbalization(title="B案が優位", required_slots={"owner": "owner"}, role_preset="roadmap")
    assert pre_lbl["issues"][0]["text"] == "担当・実行主体"


def test_seeded_property_fuzz_100_trials() -> None:
    rng = random.Random(20270101)
    titles = ["", "現状の課題", "B案が優位", "2026年度 予算計画", "2026年4月に全社ローンチ"]
    pool = ["", "業務を大幅に効率化する", "2026年度に業務を大幅に改善する", "工数を月180時間→90時間へ50%削減する", "5月末までに方式を決定する"]
    slots = ["owner", "deadline", "custom_a", "custom_b"]
    for _ in range(100):
        t = rng.choice(titles)
        ld = rng.choice(pool)
        its = [rng.choice(pool) for _ in range(rng.randint(0, 8))]
        req = rng.sample(slots, rng.randint(1, 3)) if rng.random() < 0.5 else None
        fil = rng.sample(req, rng.randint(0, len(req))) if (req and rng.random() < 0.6) else None
        res = lint_verbalization(t, ld, its, required_slots=req, filled_slots=fil)
        if res["verdict"] == "EMPTY":
            continue
        assert (res["verdict"] == "PASS") == (res["warning_count"] == 0) == (res["verbalization_score_pct"] == 100)
        assert 0 <= res["verbalization_score_pct"] <= 100
        if req is None:
            assert res["slot_audit"]["enabled"] is False
        if req is not None and fil is not None:
            res_full = lint_verbalization(t, ld, its, required_slots=req, filled_slots=req)
            assert res_full["warning_count"] <= res["warning_count"]
            assert res_full["verbalization_score_pct"] >= res["verbalization_score_pct"]
