"""Layer 3: Empirical corpus priors & deterministic slide topology recommendation.

Pure deterministic Python — NO torch/transformers/sentence_transformers imports.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


PRIORS_PATH = Path(__file__).resolve().parent / "data" / "layout_priors.json"


@lru_cache(maxsize=1)
def load_layout_priors() -> dict[str, Any]:
    if not PRIORS_PATH.exists():
        return {"meta": {}, "by_primary_logic": {}, "by_logic_combo": {}}
    return json.loads(PRIORS_PATH.read_text(encoding="utf-8"))


def _extract_tbd_items(l2_result: dict[str, Any] | None) -> list[dict[str, str]]:
    if not isinstance(l2_result, dict):
        return []
    if l2_result.get("verdict") != "FAIL":
        return []
    defs = l2_result.get("deficiencies") or []
    out: list[dict[str, str]] = []
    for d in defs[:3]:
        if isinstance(d, dict):
            detail = str(d.get("detail") or d.get("type") or "未解消欠損")
            out.append({
                "heading": f"要確認欠損 ({d.get('type', 'GAP')})",
                "detail": f"[TBD: {detail}]",
                "metric": f"Δσ={float(d.get('delta_sigma', 0.0)):+.2f}",
                "emphasis": "risk",
            })
    if not out:
        out.append({
            "heading": "要確認欠損",
            "detail": "[TBD: 論証強度が基準未満のため追加根拠の収集または主張調整が必要]",
            "metric": f"σ={float(l2_result.get('sigma_claim', 0.5)):.2f}",
            "emphasis": "risk",
        })
    return out


def _has_attack_and_rebuttal(l2_result: dict[str, Any] | None) -> bool:
    if not isinstance(l2_result, dict):
        return False
    items = l2_result.get("items") or []
    roles = {str(it.get("role", "")).lower() for it in items if isinstance(it, dict)}
    return "attack" in roles and "rebuttal" in roles


def _has_three_tier_au_ladder(l1_result: dict[str, Any] | None) -> bool:
    if not isinstance(l1_result, dict):
        return False
    layers = l1_result.get("layers") or []
    spread = float(l1_result.get("spread_off_au", 0.0))
    return len(layers) >= 3 and spread >= 0.45


def _inject_tbd_into_skeleton(skeleton: dict[str, Any], tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    """Attach risk-highlighted [TBD: ...] sections without fabricating passing claims."""
    if not tbd_sections:
        return skeleton
    if skeleton.get("type") == "Card":
        secs = list(skeleton.get("sections") or [])
        secs.extend(tbd_sections)
        skeleton["sections"] = secs
        skeleton["footer_bar"] = {
            "label": "未解決リスク",
            "text": tbd_sections[0]["detail"],
            "emphasis": "risk",
        }
        return skeleton
    if skeleton.get("type") == "Split" and skeleton.get("children"):
        last = skeleton["children"][-1]
        if last.get("type") == "Card":
            _inject_tbd_into_skeleton(last, tbd_sections)
            return skeleton
    # Wrap cleanly in vertical Split with a risk TBD card at bottom
    return {
        "id": f"{skeleton.get('id', 'root')}_wrap",
        "type": "Split",
        "direction": "vertical",
        "ratios": [0.76, 0.24],
        "connector": "none",
        "children": [
            skeleton,
            {
                "id": "tbd_risk_card",
                "type": "Card",
                "title": "未解消の論証欠損（要調査・確認）",
                "badge": "TBD",
                "emphasis": "risk",
                "sections": tbd_sections,
                "footer_bar": {
                    "label": "方針",
                    "text": "架空値を捏造せず、追加データ回収または主張のトーンダウンで解消する。",
                    "emphasis": "risk",
                },
            },
        ],
    }


def _skeleton_eval_matrix_vs_rec(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sections = [
        {
            "heading": "推奨理由",
            "detail": "評価軸全体で致命的リスクを制御しつつ最も高い期待効果と回収効率を両立。",
            "metric": "最優先",
            "emphasis": "recommendation",
        },
        {
            "heading": "リスク緩和・統制",
            "detail": "検知された反証・懸念点に対し、段階移行と具体的対策で残存リスクを低減。",
            "metric": "対策済",
            "emphasis": "primary",
        },
        {
            "heading": "次アクション",
            "detail": "承認後2週間以内にキックオフし、KPI計測基盤と定例レビュー体制を稼働。",
            "metric": "2週間",
            "emphasis": "none",
        },
    ]
    sk = {
        "id": "split_decision",
        "type": "Split",
        "direction": "horizontal",
        "ratios": [0.62, 0.38],
        "connector": "triangle",
        "children": [
            {
                "id": "eval_matrix",
                "type": "Matrix",
                "variant": "eval_mark",
                "title": "比較評価マトリクス",
                "cols": ["評価軸", "現行案", "推奨案"],
                "col_ratios": [0.40, 0.30, 0.30],
                "col_emphasis": ["none", "dim", "recommendation"],
                "rows": [
                    ["効果・ROI", {"mark": "△", "text": "限定的・部分改善"}, {"mark": "◎", "text": "高効果・KPI達成", "emphasis": "recommendation"}],
                    ["初期コスト", {"mark": "○", "text": "低負荷だが停滞"}, {"mark": "○", "text": "対策後予算内適正", "emphasis": "recommendation"}],
                    ["リスク統制", {"mark": "×", "text": "未対策・課題残存", "emphasis": "risk"}, {"mark": "◎", "text": "緩和策を事前組込", "emphasis": "recommendation"}],
                    ["導入速度", {"mark": "○", "text": "現状維持"}, {"mark": "○", "text": "段階適用で早期開始", "emphasis": "recommendation"}],
                    ["運用定着", {"mark": "△", "text": "属人化が継続"}, {"mark": "◎", "text": "週次レビューで定着", "emphasis": "recommendation"}],
                    ["投資回収", {"mark": "—", "text": "対象外"}, {"mark": "◎", "text": "短期回収見込み", "emphasis": "recommendation"}],
                ],
                "footer_note": "※ 反証・懸念事項を対策反映後に再評価した結果",
            },
            {
                "id": "rec_card",
                "type": "Card",
                "title": "結論・推奨方針",
                "badge": "推奨",
                "emphasis": "recommendation",
                "kpi": "推奨案を採用",
                "lead": "効果・コスト・統制のバランスが最も優れ、段階展開で確実に成果を創出できる。",
                "sections": sections,
                "footer_bar": {
                    "label": "期待成果",
                    "text": "主要KPI目標の達成とリスク統制の両立を実現する。",
                    "emphasis": "recommendation",
                },
            },
        ],
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_hierarchy_nested_matrix(l1_result: dict[str, Any] | None, tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    layers = (l1_result or {}).get("layers") or []
    top_items = [x["text"] for x in layers[0]["items"]] if len(layers) >= 1 and layers[0].get("items") else ["上位方針・目的"]
    mid_items = [x["text"] for x in layers[1]["items"]] if len(layers) >= 2 and layers[1].get("items") else ["仕組み・領域設計"]
    bot_items = [x["text"] for x in layers[2]["items"]] if len(layers) >= 3 and layers[2].get("items") else ["現場施策A", "現場施策B"]

    rows = [[txt, "主要担当", "マイルストーン"] for txt in bot_items[:3]]
    sk = {
        "id": "hier_au",
        "type": "Hierarchy",
        "variant": "box_stack",
        "title": "3層構造（抽象→中間→具体）",
        "levels": [
            {
                "id": "lv_top",
                "label": f"戦略レイヤー：{top_items[0]}",
                "sublabel": "全社目的・意思決定軸",
                "emphasis": "primary",
            },
            {
                "id": "lv_mid",
                "label": f"仕組みレイヤー：{' / '.join(mid_items[:3])}",
                "sublabel": "プロセス・組織・基盤の統合設計",
                "emphasis": "scope",
            },
            {
                "id": "lv_bot",
                "label": "実行レイヤー（具体施策一覧）",
                "emphasis": "none",
                "body": {
                    "id": "lv_bot_matrix",
                    "type": "Matrix",
                    "variant": "text_table",
                    "cols": ["具体施策", "担当", "確認指標"],
                    "col_ratios": [0.54, 0.22, 0.24],
                    "rows": rows,
                },
            },
        ],
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_sequence_dense(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    slots = []
    for i, (title, focus_desc, metric, emph) in enumerate([
        ("1. 現状診断", "業務ログと現場ヒアリングから主要ボトルネックを特定。", "2週間", "none"),
        ("2. 方針・設計", "解決アーキテクチャと投資対効果モデルを確定。", "3週間", "primary"),
        ("3. 試験検証", "限定スコープでPoCを実行し定量効果を実測検証。", "4週間", "recommendation"),
        ("4. 本格展開", "標準化・教育・ガバナンス整備を完了し全社展開。", "継続", "none"),
    ]):
        slots.append({
            "id": f"seq_s{i}",
            "title": title,
            "emphasis": emph,
            "body": {
                "id": f"seq_split_{i}",
                "type": "Split",
                "direction": "vertical",
                "ratios": [0.46, 0.54],
                "connector": "none",
                "children": [
                    {
                        "id": f"seq_top_{i}",
                        "type": "Card",
                        "title": "要点・アプローチ",
                        "emphasis": emph,
                        "lead": focus_desc,
                        "bullets": ["関係部門と週次合意", "定量指標ベースで判断"],
                    },
                    {
                        "id": f"seq_bot_{i}",
                        "type": "Card",
                        "title": "タスク・成果物",
                        "emphasis": "none",
                        "sections": [
                            {"heading": "主要タスク", "detail": "調査・設計・レビューを段階的に実行し次工程の前提を確定。", "metric": metric},
                            {"heading": "検収基準", "detail": "関係者承認および数値基準クリアを確認。"},
                        ],
                        "footer_bar": {"label": "成果物", "text": f"Phase {i+1} 完了レポート", "emphasis": emph},
                    },
                ],
            },
        })
    sk = {
        "id": "seq_main",
        "type": "Sequence",
        "variant": "chevron",
        "slots": slots,
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_timeline(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sk = {
        "id": "tl_main",
        "type": "TimelineGrid",
        "title": "実行ロードマップ（月次計画）",
        "periods": ["M1", "M2", "M3", "M4", "M5", "M6"],
        "lanes": [
            {
                "label": "企画・要件",
                "bars": [{"start_col": 0, "end_col": 1, "text": "現状分析・KPI定義", "emphasis": "primary"}],
                "milestones": [{"col": 1, "label": "要件凍結"}],
            },
            {
                "label": "開発・検証",
                "bars": [
                    {"start_col": 1, "end_col": 3, "text": "プロトタイプ構築・PoC", "emphasis": "recommendation"},
                    {"start_col": 3, "end_col": 4, "text": "受入テスト", "emphasis": "scope"},
                ],
                "milestones": [{"col": 4, "label": "Go/No-Go"}],
            },
            {
                "label": "展開・定着",
                "bars": [{"start_col": 4, "end_col": 5, "text": "段階展開・教育", "emphasis": "primary"}],
                "milestones": [{"col": 5, "label": "本稼働"}],
            },
        ],
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_tree(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sk = {
        "id": "tree_main",
        "type": "Tree",
        "orientation": "top_down",
        "title": "推進体制・指揮系統",
        "root": {
            "id": "tr_root",
            "label": "ステアリングコミッティ",
            "sublabel": "経営承認・予算判断",
            "emphasis": "primary",
            "children": [
                {
                    "id": "tr_pmo",
                    "label": "プロジェクト事務局",
                    "sublabel": "進捗・リスク統制",
                    "emphasis": "recommendation",
                    "children": [
                        {"id": "tr_biz", "label": "業務改革WG", "sublabel": "要件・運用設計"},
                        {"id": "tr_tech", "label": "技術基盤WG", "sublabel": "実装・セキュリティ"},
                    ],
                },
                {
                    "id": "tr_field",
                    "label": "現場展開チーム",
                    "sublabel": "教育・定着支援",
                    "children": [
                        {"id": "tr_qa", "label": "品質保証", "sublabel": "KPIモニタリング"},
                    ],
                },
            ],
        },
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_chart_and_card(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sk = {
        "id": "split_chart",
        "type": "Split",
        "direction": "horizontal",
        "ratios": [0.64, 0.36],
        "connector": "triangle",
        "children": [
            {
                "id": "chart_main",
                "type": "Chart",
                "variant": "bar",
                "title": "施策別インパクト比較（試算）",
                "unit": "百万円",
                "categories": ["現状維持", "案A: 部分改善", "案B: 推奨案"],
                "series": [{"name": "年間効果", "values": [0, 18, 42]}],
                "callout_point": {"series_idx": 0, "index": 2, "label": "最大効果 +42百万円"},
            },
            {
                "id": "chart_insight",
                "type": "Card",
                "title": "定量示唆",
                "badge": "示唆",
                "emphasis": "recommendation",
                "sections": [
                    {"heading": "トップライン寄与", "detail": "推奨案は部分改善の2.3倍の年間創出効果を見込む。", "metric": "2.3x", "emphasis": "recommendation"},
                    {"heading": "前提条件", "detail": "導入後6ヶ月以内に定着率85%到達を想定。"},
                ],
                "footer_bar": {"label": "結論", "text": "ROI優位性の高い案Bを採用する。", "emphasis": "recommendation"},
            },
        ],
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_asset_and_card(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sk = {
        "id": "split_asset",
        "type": "Split",
        "direction": "horizontal",
        "ratios": [0.58, 0.42],
        "connector": "none",
        "children": [
            {
                "id": "asset_main",
                "type": "AssetSlot",
                "asset_kind": "mockup",
                "aspect_ratio": "16:9",
                "title": "画面・運用イメージ（実物例）",
                "caption": "図1：主要KPIを一画面で把握できる管理ダッシュボード案",
            },
            {
                "id": "asset_desc",
                "type": "Card",
                "title": "具体ポイント",
                "emphasis": "primary",
                "sections": [
                    {"heading": "① 可視化対象", "detail": "案件滞留・失注要因・承認リードタイムを日次更新で表示。"},
                    {"heading": "② 現場オペレーション", "detail": "入力項目を最小化し既存業務フローにそのまま組み込み。"},
                ],
                "footer_bar": {"label": "期待効果", "text": "週次報告資料の作成工数を大幅に削減する。", "emphasis": "primary"},
            },
        ],
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_parallel_cards(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    cards = []
    for i, (t, d, m, e) in enumerate([
        ("論点1：業務標準化", "属人化した判断基準をルール化し再現性を確保。", "優先A", "primary"),
        ("論点2：データ統合", "分散した記録を一元管理し集計コストを削減。", "優先A", "recommendation"),
        ("論点3：統制・教育", "権限設計と定着トレーニングで運用リスクを抑制。", "優先B", "none"),
    ]):
        cards.append({
            "id": f"enum_c{i}",
            "type": "Card",
            "title": t,
            "emphasis": e,
            "sections": [
                {"heading": "背景・狙い", "detail": d, "metric": m, "emphasis": e},
                {"heading": "具体施策", "detail": "主要関係者を巻き込み2ヶ月スパンで実行・定着を確認。"},
            ],
            "footer_bar": {"label": "管理指標", "text": "月次KPIレビューで進捗を追跡", "emphasis": e},
        })
    sk = {
        "id": "enum_split",
        "type": "Split",
        "direction": "horizontal",
        "connector": "none",
        "children": cards,
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def _skeleton_matrix_table(tbd_sections: list[dict[str, str]]) -> dict[str, Any]:
    sk = {
        "id": "matrix_main",
        "type": "Matrix",
        "variant": "text_table",
        "title": "課題・施策対応マトリクス",
        "cols": ["領域", "現状課題", "対応策", "期待効果", "担当"],
        "col_ratios": [0.14, 0.25, 0.27, 0.22, 0.12],
        "rows": [
            ["業務", "手作業の転記が多くミスが発生", "入力テンプレート統一と自動検証", "工数40%削減", "業務部"],
            ["データ", "部門別に情報が分断され集計遅延", "共通マスター基盤への集約", "週次報告自動化", "IT部"],
            ["統制", "承認状況が追跡できず監査対応が煩雑", "ワークフローログの標準保持", "監査負荷低減", "法務部"],
        ],
        "footer_note": "※ 優先度高の3領域から段階適用",
    }
    return _inject_tbd_into_skeleton(sk, tbd_sections)


def suggest_slide_topology(
    primary_logic: str,
    secondary_logic: str | None = None,
    page_role: str | None = None,
    l2_result: dict[str, Any] | None = None,
    l1_result: dict[str, Any] | None = None,
    top_k: int = 3,
) -> dict[str, Any]:
    """Deterministically recommend top_k slide layout topologies from empirical priors x L1/L2 signals."""
    priors = load_layout_priors()
    by_logic = priors.get("by_primary_logic", {})
    by_combo = priors.get("by_logic_combo", {})

    p_key = (primary_logic or "").strip().lower()
    s_key = (secondary_logic or "").strip().lower() or "*"
    r_key = (page_role or "").strip().lower() or "*"

    combo_entry = (
        by_combo.get(f"{p_key}|{s_key}|{r_key}")
        or by_combo.get(f"{p_key}|*|{r_key}")
        or by_combo.get(f"{p_key}|{s_key}|*")
    )
    logic_entry = by_logic.get(p_key) or {
        "logic_id": p_key or "enumeration",
        "label": p_key or "汎用",
        "top2_concentration": 0.40,
        "entropy_h": 1.5,
        "entropy_tier": "context_2_3",
        "recommended_shell": "Split",
        "shell_distribution": {"Split": 0.355, "Single": 0.236},
        "primary_primitives": [{"primitive": "Card", "prob": 0.40}, {"primitive": "Matrix(text_table)", "prob": 0.35}],
        "recommended_combinators": ["claim_evidence"],
        "conclusion_placement": "top_lead",
        "cross_slide_rate": 0.511,
    }

    tbd_sections = _extract_tbd_items(l2_result)
    has_l2_contrast = _has_attack_and_rebuttal(l2_result)
    has_l1_ladder = _has_three_tier_au_ladder(l1_result)

    candidates: list[dict[str, Any]] = []

    def add_candidate(name: str, score: float, rationale: str, skeleton: dict[str, Any], overlays: list[dict[str, Any]] | None = None) -> None:
        candidates.append({
            "name": name,
            "score": round(score, 3),
            "rationale": rationale,
            "ast_skeleton": skeleton,
            "recommended_overlays": overlays or [],
        })

    # Boost 1: L2 attack + rebuttal (or contrast logic)
    if has_l2_contrast or p_key in ("contrast", "derivation"):
        boost = 0.98 if has_l2_contrast else 0.86
        reason = (
            "2階 DF-QuAD 結果に反証 (attack) と再反論 (rebuttal) が存在するため、左に比較評価マトリクス・右に推奨カード＋導出三角・成立行フォーカス枠を第1候補にブースト。"
            if has_l2_contrast
            else "比較・導出ロジックのレイアウト Prior に基づき、非対称 Split + eval_mark マトリクス + 推奨カードを優先。"
        )
        add_candidate(
            "eval_matrix_with_recommendation",
            boost,
            reason,
            _skeleton_eval_matrix_vs_rec(tbd_sections),
            overlays=[{"id": "ov_focus", "type": "focus_frame", "target_ids": ["eval_matrix.r0"], "label": "成立ポイント", "semantic_role": "recommendation"}],
        )

    # Boost 2: L1 >= 3-tier AU ladder (spread >= 0.45)
    if has_l1_ladder or p_key == "layers":
        boost = 0.96 if has_l1_ladder else 0.84
        reason = (
            "1階 Geometry Linter で 3段以上の AU 階層 (spread_off_au >= 0.45) を検知したため、Hierarchy 積み上げ＋下段 Matrix 入れ子を第1候補にブースト。"
            if has_l1_ladder
            else "層構造 (layers) の低エントロピー標準 Prior に基づき、Hierarchy + 入れ子 Matrix を優先。"
        )
        add_candidate(
            "hierarchy_with_nested_matrix",
            boost,
            reason,
            _skeleton_hierarchy_nested_matrix(l1_result, tbd_sections),
        )

    # Boost 3: Sequence with high-density vertical Split inside chevron slots
    if p_key == "sequence":
        add_candidate(
            "sequence_chevron_vertical_stack",
            0.94,
            "手順ロジック (sequence) のレイアウト Prior に基づき、矢羽根 (chevron) 各スロット内を縦 Split（上：要点 / 下：タスク・成果物帯）にした高密度構成を提案。",
            _skeleton_sequence_dense(tbd_sections),
        )

    # Logic-specific high-density candidates
    if p_key == "schedule" or r_key == "roadmap":
        add_candidate(
            "timeline_grid_roadmap",
            0.92,
            "時間配置 (schedule) のレイアウト Prior（AxisTable 主流）に基づき、長方形バー構成の TimelineGrid を提案。",
            _skeleton_timeline(tbd_sections),
        )
    if p_key == "hierarchy" and r_key == "team":
        add_candidate(
            "tree_org_chart",
            0.93,
            "体制・指揮系統 (hierarchy + team) のため、循環図ではなく直交コネクタ付き Tree(top_down) を第1候補に指定。",
            _skeleton_tree(tbd_sections),
        )
    if p_key == "quantitative_share":
        add_candidate(
            "chart_with_insight_card",
            0.90,
            "定量構成 (quantitative_share) のため、ネイティブ Chart + 導出三角 + 定量示唆カードを優先。",
            _skeleton_chart_and_card(tbd_sections),
        )
    if p_key == "concretize":
        add_candidate(
            "asset_slot_with_points",
            0.89,
            "実物具体化 (concretize) のため、アスペクト比予約済み AssetSlot + 右側解説カードの2列構成を提案。",
            _skeleton_asset_and_card(tbd_sections),
        )
    if p_key in ("response", "mapping", "translation", "role_assignment", "matrix"):
        add_candidate(
            "tile_matrix_table",
            0.85,
            "対応・一覧・役割分担系ロジックのレイアウト Prior に基づき、セル間ガター付きタイル型 Matrix（長方形シェイプ集合）を提案。",
            _skeleton_matrix_table(tbd_sections),
        )
    if p_key in ("enumeration", "typology") or not candidates:
        add_candidate(
            "parallel_dense_cards",
            0.82,
            "並列系ロジックには順序矢羽根を避け、高密度 Card（sections + footer_bar）の並列 Split を提案。",
            _skeleton_parallel_cards(tbd_sections),
        )

    # Ensure we always have enough diverse fallback options up to top_k
    existing_names = {c["name"] for c in candidates}
    fallbacks = [
        ("tile_matrix_table", 0.72, "汎用高密度のタイル型 Matrix（長方形セル集合・Shrink-to-Fit）。", _skeleton_matrix_table(tbd_sections)),
        ("parallel_dense_cards", 0.68, "汎用並列カード構成（sections + footer_bar）。", _skeleton_parallel_cards(tbd_sections)),
        ("eval_matrix_with_recommendation", 0.65, "根拠評価→推奨結論の非対称2列構成。", _skeleton_eval_matrix_vs_rec(tbd_sections)),
    ]
    for nm, sc, rat, sk in fallbacks:
        if nm not in existing_names:
            add_candidate(nm, sc, rat, sk)
            existing_names.add(nm)

    candidates.sort(key=lambda c: -c["score"])
    selected = candidates[: max(1, int(top_k))]

    return {
        "primary_logic": p_key,
        "secondary_logic": secondary_logic,
        "page_role": page_role,
        "has_tbd_placeholders": bool(tbd_sections),
        "boost_signals": {
            "l2_attack_rebuttal": has_l2_contrast,
            "l1_three_tier_au_ladder": has_l1_ladder,
            "l2_fail_tbd_injected": bool(tbd_sections),
        },
        "prior_stats": combo_entry or logic_entry,
        "logic_prior": logic_entry,
        "candidates": selected,
    }
