"""Layer 3 comprehensive tests: Cases L3-01..05, new 4 primitives, Matrix tile/merge/nesting,
Shrink-to-Fit, 17-rule Linter (incl. L3_SPARSE_UNDERFILL), 4 auto-repairs, allow_fail gate,
and PPTX structural/bounds/font audit (table_count == 0).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from slide_logic.layer3_priors import load_layout_priors, suggest_slide_topology
from slide_logic.layer3_render_pptx import audit_pptx, compile_slides
from slide_logic.layer3_solver import evaluate_layout_edits, lint_and_solve_slide


def _case_l3_01_four_chevron_dense() -> dict:
    """Case L3-01: 4-slot Sequence(chevron) with 4 heterogeneous nested high-density bodies."""
    return {
        "id": "L3_01",
        "title": "全社変革プログラムは4フェーズで段階的に実行し定着させる",
        "lead_message": "要件定義からPoC検証・全社展開まで各フェーズの成果物とKPIを明確化し、現場負荷を抑えながら推進する。",
        "intent": {"primary_logic": "sequence", "page_role": "process"},
        "body": {
            "id": "seq01",
            "type": "Sequence",
            "variant": "chevron",
            "slots": [
                {
                    "id": "s0",
                    "title": "1. 現状診断",
                    "emphasis": "none",
                    "body": {
                        "id": "s0_sp",
                        "type": "Split",
                        "direction": "vertical",
                        "ratios": [0.44, 0.56],
                        "children": [
                            {
                                "id": "s0_m",
                                "type": "Matrix",
                                "variant": "text_table",
                                "cols": ["観点", "現状課題"],
                                "col_ratios": [0.34, 0.66],
                                "rows": [
                                    ["業務", "手作業転記で月40h消費"],
                                    ["データ", "部門別Excelに分散"],
                                    ["統制", "承認履歴が非構造化"],
                                ],
                            },
                            {
                                "id": "s0_c",
                                "type": "Card",
                                "title": "診断タスク・成果物",
                                "sections": [
                                    {"heading": "ヒアリング", "detail": "主要5部門の現場リーダーへ業務課題を実態調査。", "metric": "15名"},
                                    {"heading": "定量計測", "detail": "処理時間・手戻り件数・失注要因を集計可視化。", "metric": "2週間"},
                                ],
                                "footer_bar": {"label": "成果物", "text": "現状課題マップ・優先度一覧", "emphasis": "primary"},
                            },
                        ],
                    },
                },
                {
                    "id": "s1",
                    "title": "2. 仕組み設計",
                    "emphasis": "primary",
                    "body": {
                        "id": "s1_sp",
                        "type": "Split",
                        "direction": "vertical",
                        "ratios": [0.48, 0.52],
                        "children": [
                            {
                                "id": "s1_cy",
                                "type": "Cycle",
                                "directed": True,
                                "center_label": "改善ループ",
                                "nodes": [
                                    {"id": "cy_a", "label": "収集"},
                                    {"id": "cy_b", "label": "分析"},
                                    {"id": "cy_c", "label": "反映"},
                                ],
                            },
                            {
                                "id": "s1_c",
                                "type": "Card",
                                "title": "設計タスク",
                                "emphasis": "primary",
                                "sections": [
                                    {"heading": "業務標準化", "detail": "承認フローとデータ入力項目を共通定義。", "metric": "3週間"},
                                    {"heading": "権限設計", "detail": "セキュリティ要件準拠のロール定義を策定。", "metric": "承認済"},
                                ],
                                "footer_bar": {"label": "成果物", "text": "To-Be業務・基盤設計書", "emphasis": "primary"},
                            },
                        ],
                    },
                },
                {
                    "id": "s2",
                    "title": "3. 試験検証 (PoC)",
                    "emphasis": "recommendation",
                    "body": {
                        "id": "s2_sp",
                        "type": "Split",
                        "direction": "vertical",
                        "ratios": [0.44, 0.56],
                        "children": [
                            {
                                "id": "s2_c1",
                                "type": "Card",
                                "title": "検証スコープ",
                                "emphasis": "recommendation",
                                "kpi": "工数 ▲35% 目標",
                                "lead": "営業1部（30名）で限定検証し定量効果を実測する。",
                                "bullets": ["週次KPIレビュー実施", "現場定着率80%以上を確認", "例外手順の運用負荷検証"],
                            },
                            {
                                "id": "s2_c2",
                                "type": "Card",
                                "title": "判断ゲート",
                                "emphasis": "recommendation",
                                "sections": [
                                    {"heading": "ROI試算更新", "detail": "実測工数に基づき年間回収額を再計算。", "metric": "14ヶ月"},
                                    {"heading": "移行判定", "detail": "経営会議で全社展開のGo/No-Goを決裁。", "metric": "M4末"},
                                ],
                                "footer_bar": {"label": "成果物", "text": "PoC検証レポート・投資決裁資料", "emphasis": "recommendation"},
                            },
                        ],
                    },
                },
                {
                    "id": "s3",
                    "title": "4. 本格展開",
                    "emphasis": "none",
                    "body": {
                        "id": "s3_sp",
                        "type": "Split",
                        "direction": "vertical",
                        "ratios": [0.44, 0.56],
                        "children": [
                            {
                                "id": "s3_ch",
                                "type": "Chart",
                                "variant": "bar",
                                "title": "展開対象率",
                                "unit": "%",
                                "categories": ["M4", "M5", "M6"],
                                "series": [{"name": "展開率", "values": [20, 60, 100]}],
                            },
                            {
                                "id": "s3_c",
                                "type": "Card",
                                "title": "定着・運用体制",
                                "sections": [
                                    {"heading": "教育・研修", "detail": "職種別ハンズオンとFAQ集を整備し定着支援。", "metric": "全社員"},
                                    {"heading": "継続改善", "detail": "月次利用ログを監視し運用ルールを更新。", "metric": "月次"},
                                ],
                                "footer_bar": {"label": "成果物", "text": "運用マニュアル・KPIダッシュボード", "emphasis": "primary"},
                            },
                        ],
                    },
                },
            ],
        },
        "overlays": [
            {"id": "ov_idx", "type": "index_badge", "target_id": "s2", "index": 1, "semantic_role": "recommendation"},
        ],
    }


def _case_l3_02_eval_matrix_and_rec() -> dict:
    """Case L3-02: Non-symmetric contrast split with eval_mark Matrix + recommendation Card."""
    return {
        "id": "L3_02",
        "title": "推奨案Bは投資対効果とリスク統制の両面で他案を上回る",
        "lead_message": "初期コスト・効果・セキュリティ統制の3軸比較により、段階導入と補助金活用を組み合わせた案Bを最優先推奨する。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": {
            "id": "sp02",
            "type": "Split",
            "direction": "horizontal",
            "ratios": [0.60, 0.40],
            "connector": "triangle",
            "children": [
                {
                    "id": "m02",
                    "type": "Matrix",
                    "variant": "eval_mark",
                    "title": "3案の総合比較マトリクス",
                    "cols": ["評価項目", "現状維持", "案A: 一括刷新", "案B: 段階導入（推奨）"],
                    "col_ratios": [0.28, 0.22, 0.24, 0.26],
                    "col_emphasis": ["none", "dim", "none", "recommendation"],
                    "rows": [
                        ["受注率・売上効果", {"mark": "×", "text": "改善なし"}, {"mark": "○", "text": "+8%見込"}, {"mark": "◎", "text": "+12%見込", "emphasis": "recommendation"}],
                        ["年間工数削減", {"mark": "×", "text": "月120h残存"}, {"mark": "○", "text": "▲60h削減"}, {"mark": "◎", "text": "▲95h削減", "emphasis": "recommendation"}],
                        ["初年度支出", {"mark": "○", "text": "追加なし"}, {"mark": "×", "text": "4,500万円", "emphasis": "risk"}, {"mark": "◎", "text": "1,200万円（補助金後）", "emphasis": "recommendation"}],
                        ["移行・障害リスク", {"mark": "△", "text": "属人化継続"}, {"mark": "×", "text": "一斉切替リスク", "emphasis": "risk"}, {"mark": "○", "text": "段階切替で極小化", "emphasis": "recommendation"}],
                        ["セキュリティ承認", {"mark": "○", "text": "現行準拠"}, {"mark": "△", "text": "審査長期化"}, {"mark": "◎", "text": "事前監査クリア見込", "emphasis": "recommendation"}],
                        ["投資回収期間", {"mark": "—", "text": "対象外"}, {"mark": "△", "text": "36ヶ月"}, {"mark": "◎", "text": "14ヶ月", "emphasis": "recommendation"}],
                    ],
                    "footer_note": "※ 補助金適用後の初年度キャッシュアウト基準で算出",
                },
                {
                    "id": "rec02",
                    "type": "Card",
                    "title": "推奨方針：案Bの段階導入",
                    "badge": "推奨",
                    "emphasis": "recommendation",
                    "kpi": "投資回収 14ヶ月",
                    "lead": "予算超過と承認リスクを同時に解消し、確実な効果創出を実現する。",
                    "sections": [
                        {"heading": "① 予算制約のクリア", "detail": "DX補助金と分割契約を活用し初年度支出を1,200万円へ圧縮。今期予算枠内に収まる。", "metric": "▲73%", "emphasis": "recommendation"},
                        {"heading": "② リスク統制の確保", "detail": "営業1部でPoCを実施し、セキュリティ審査承認後に全社展開へ移行。", "metric": "段階移行", "emphasis": "primary"},
                        {"heading": "③ 導入後の運用定着", "detail": "専任事務局を設置し、週次KPIレビューで入力率90%以上を維持。", "metric": "週次管理", "emphasis": "none"},
                    ],
                    "footer_bar": {"label": "次アクション", "text": "今月中に補助金申請およびPoC対象部署の合意を完了する。", "emphasis": "recommendation"},
                },
            ],
        },
        "overlays": [
            {"id": "ov_f02", "type": "focus_frame", "target_ids": ["m02.c3"], "label": "推奨案", "semantic_role": "recommendation"},
        ],
    }


def _case_l3_03_hierarchy_iceberg_dense() -> dict:
    """Case L3-03: 3-tier Hierarchy(box_stack) with nested Matrix at bottom level."""
    return {
        "id": "L3_03",
        "title": "内製化支援は3層構造で戦略・仕組み・現場施策を連動させる",
        "lead_message": "上層の目的から中層の基盤設計、下層の個別実行施策まで一気通貫で紐付け、施策の粒度を統一する。",
        "intent": {"primary_logic": "layers", "page_role": "architecture"},
        "body": {
            "id": "h03",
            "type": "Hierarchy",
            "variant": "box_stack",
            "title": "内製化支援の3層アーキテクチャ",
            "levels": [
                {
                    "id": "h03_top",
                    "label": "戦略レイヤー：事業スピードを支える自社開発力の確立",
                    "sublabel": "経営KPI：リリース頻度3倍 / 外注依存率▲40%",
                    "emphasis": "primary",
                },
                {
                    "id": "h03_mid",
                    "label": "仕組みレイヤー：採用・開発基盤・人材育成の統合",
                    "sublabel": "組織設計・AI駆動開発アセット・評価制度の共通化",
                    "emphasis": "scope",
                },
                {
                    "id": "h03_bot",
                    "label": "実行レイヤー（重点施策と担当・目標指標）",
                    "emphasis": "recommendation",
                    "body": {
                        "id": "h03_mat",
                        "type": "Matrix",
                        "variant": "text_table",
                        "cols": ["領域", "主要施策", "実行手順・ポイント", "担当", "目標指標"],
                        "col_ratios": [0.13, 0.22, 0.37, 0.12, 0.16],
                        "rows": [
                            ["採用・組織", "エンジニア採用強化", "スキル要件再定義と技術面接プロセス刷新", "人事部", "年6名採用"],
                            ["開発基盤", {"text": "AI駆動開発アセット整備", "emphasis": "recommendation"}, "要件定義・レビュー自動化の標準ハーネス導入", "開発基盤", "工数▲30%"],
                            ["品質統制", "CI/CD・自動テスト構築", "PR毎の自動Lint・単体テスト通過を必須化", "QAチーム", "障害率▲50%"],
                            ["人材育成", "実践ハンズオン講座", "Git・アーキテクチャ設計を実案件ベースで指導", "TechLead", "定着率85%"],
                        ],
                    },
                },
            ],
        },
        "overlays": [
            {"id": "ov_side", "type": "side_arrow", "side": "left", "direction": "down", "target_id": "h03", "label": "抽象→具体", "semantic_role": "primary"},
        ],
    }


def _case_l3_04_pyramid_apex_overflow() -> dict:
    """Case L3-04: Wide Matrix nested inside narrow pyramid apex -> FAIL -> zoom_extract -> PASS."""
    return {
        "id": "L3_04",
        "title": "ピラミッド頂点への過密テーブル配置はズーム展開で解消する",
        "lead_message": "上段の狭幅領域に多列テーブルを入れ子にすると最小可読幅を超えるため、全体図と拡大図の2頁構成へ展開する。",
        "intent": {"primary_logic": "layers", "page_role": "architecture"},
        "body": {
            "id": "pyr04",
            "type": "Hierarchy",
            "variant": "pyramid",
            "levels": [
                {
                    "id": "pyr_apex",
                    "label": "経営戦略",
                    "emphasis": "primary",
                    "body": {
                        "id": "apex_mat",
                        "type": "Matrix",
                        "variant": "text_table",
                        "cols": ["指標名", "現状実績", "短期目標", "中期目標", "責任部門", "測定頻度", "確認会議"],
                        "rows": [
                            ["売上成長率", "5.2%", "12.0%", "20.0%", "経営企画", "月次", "経営会議"],
                            ["営業利益率", "8.1%", "11.5%", "15.0%", "財務経理", "月次", "取締役会"],
                        ],
                    },
                },
                {"id": "pyr_mid", "label": "事業・業務プロセス設計", "sublabel": "部門横断連携と標準化", "emphasis": "scope"},
                {"id": "pyr_base", "label": "現場オペレーション・IT基盤", "sublabel": "データ統合と定着支援", "emphasis": "none"},
            ],
        },
        "overlays": [],
    }


def test_layout_priors_loaded():
    priors = load_layout_priors()
    assert priors["schema_version"] == "2.0"
    assert len(priors["by_primary_logic"]) == 19
    meta = priors.get("meta", {})
    for forbidden in ("valid_pages", "total_decks", "total_raw_pages", "source", "source_mode"):
        assert forbidden not in meta, f"Private provenance key leaked in layout_priors.json: {forbidden}"


def test_cases_l3_01_to_03_pass_high_density():
    for slide in [_case_l3_01_four_chevron_dense(), _case_l3_02_eval_matrix_and_rec(), _case_l3_03_hierarchy_iceberg_dense()]:
        res = lint_and_solve_slide(slide)
        assert res["verdict"] == "PASS", f"{slide['id']} failed: {res['issues']}"
        assert res["metrics"]["avg_occupancy"] >= 0.40, f"{slide['id']} low occupancy: {res['metrics']}"
        assert not any(i["code"] == "L3_SPARSE_UNDERFILL" for i in res["issues"])
        assert 8.8 <= res["metrics"]["min_body_font_px"] <= res["metrics"]["max_body_font_px"] <= 12.0


def test_matrix_shrink_to_fit_cap():
    """A 2-row Matrix in a full-height slide must Shrink-to-Fit (row_h <= 68px), not stretch vertically."""
    slide = {
        "id": "shrink_test",
        "title": "Shrink-to-Fit により少ない行数の表でも縦に間延びしない",
        "lead_message": "行高キャップを適用することでタイル型マトリクスの自然な密度を維持し、余剰余白をLinterで検知する。",
        "intent": {"primary_logic": "enumeration", "page_role": "list"},
        "body": {
            "id": "m_short",
            "type": "Matrix",
            "variant": "text_table",
            "cols": ["項目", "内容"],
            "rows": [
                ["施策A", "入力規則の標準化"],
                ["施策B", "ログ監査の自動化"],
            ],
        },
        "overlays": [],
    }
    res = lint_and_solve_slide(slide)
    row_hs = res["layout_ir"]["root"]["row_hs"]
    assert all(rh <= 68.01 for rh in row_hs), f"Rows stretched beyond cap: {row_hs}"
    # Sparse underfill should warn since 2 tiny rows leave most of 582px empty
    assert any(i["code"] == "L3_SPARSE_UNDERFILL" for i in res["issues"])


def test_new_four_primitives_and_matrix_merge_nesting(tmp_path: Path):
    """Test TimelineGrid, Tree, Chart (stacked_bar + line + scatter_2x2), AssetSlot, and Matrix colspan/rowspan/nesting."""
    slides = [
        {
            "id": "p_timeline",
            "title": "実行ロードマップは6ヶ月のマイルストーンと並行レーンで管理する",
            "lead_message": "企画・開発検証・展開定着の3レーンを月次タイルグリッドで可視化し、主要判断ゲートを明示する。",
            "intent": {"primary_logic": "schedule", "page_role": "roadmap"},
            "body": {
                "id": "tl01",
                "type": "TimelineGrid",
                "title": "月次実行スケジュール",
                "periods": ["M1", "M2", "M3", "M4", "M5", "M6"],
                "lanes": [
                    {"label": "企画・要件", "bars": [{"start_col": 0, "end_col": 1, "text": "現状分析・KPI策定", "emphasis": "primary"}], "milestones": [{"col": 1, "label": "要件確定"}]},
                    {"label": "構築・PoC", "bars": [{"start_col": 1, "end_col": 3, "text": "MVP構築・検証", "emphasis": "recommendation"}, {"start_col": 2, "end_col": 3, "text": "セキュリティ審査", "emphasis": "scope"}], "milestones": [{"col": 3, "label": "Go判定"}]},
                    {"label": "展開・教育", "bars": [{"start_col": 3, "end_col": 5, "text": "段階展開・研修実施", "emphasis": "primary"}], "milestones": [{"col": 5, "label": "全社稼働"}]},
                ],
            },
            "overlays": [{"id": "ov_tl", "type": "index_badge", "target_id": "tl01.lane1.b0", "index": 1, "semantic_role": "recommendation"}],
        },
        {
            "id": "p_tree",
            "title": "推進体制は経営承認層から現場WGまで直交指揮系統で定義する",
            "lead_message": "意思決定・統制・実行の責任境界を明確にし、各WGの担当領域と連携ラインを一目で把握可能にする。",
            "intent": {"primary_logic": "hierarchy", "page_role": "team"},
            "body": {
                "id": "tr01",
                "type": "Tree",
                "orientation": "top_down",
                "title": "プロジェクト推進体制図",
                "root": {
                    "id": "t_root",
                    "label": "ステアリングコミッティ",
                    "sublabel": "経営承認・予算決裁",
                    "emphasis": "primary",
                    "children": [
                        {"id": "t_pmo", "label": "PMO事務局", "sublabel": "進捗・リスク管理", "emphasis": "recommendation", "children": [
                            {"id": "t_biz", "label": "業務改革WG", "sublabel": "要件・運用設計"},
                            {"id": "t_it", "label": "IT基盤WG", "sublabel": "実装・セキュリティ"},
                        ]},
                        {"id": "t_ops", "label": "現場展開チーム", "sublabel": "研修・定着支援", "children": [
                            {"id": "t_qa", "label": "品質保証", "sublabel": "KPI監視"},
                        ]},
                    ],
                },
            },
            "overlays": [],
        },
        {
            "id": "p_charts_and_asset",
            "title": "統一スケールの定量比較と運用画面イメージで効果根拠を補強する",
            "lead_message": "同単位グラフの縦軸上限を揃えて錯覚を防ぎ、モックアップ予約枠と併置して完成像を具体化する。",
            "intent": {"primary_logic": "quantitative_share", "page_role": "evidence"},
            "body": {
                "id": "sp_ca",
                "type": "Split",
                "direction": "horizontal",
                "ratios": [0.36, 0.34, 0.30],
                "children": [
                    {
                        "id": "ch_stk",
                        "type": "Chart",
                        "variant": "stacked_bar",
                        "title": "年間削減効果内訳",
                        "unit": "百万円",
                        "shared_y_max": 60,
                        "categories": ["Y1", "Y2", "Y3"],
                        "series": [
                            {"name": "工数削減", "values": [18, 28, 34]},
                            {"name": "失注防止", "values": [10, 18, 22]},
                        ],
                    },
                    {
                        "id": "ch_ln",
                        "type": "Chart",
                        "variant": "line",
                        "title": "定着率推移",
                        "unit": "%",
                        "shared_y_max": 100,
                        "categories": ["M1", "M2", "M3", "M4"],
                        "series": [{"name": "利用率", "values": [25, 52, 74, 88]}],
                        "callout_point": {"series_idx": 0, "index": 3, "label": "目標達成 88%"},
                    },
                    {
                        "id": "as_01",
                        "type": "AssetSlot",
                        "asset_kind": "mockup",
                        "aspect_ratio": "16:9",
                        "title": "管理画面イメージ",
                        "caption": "図1：主要KPI一覧ダッシュボード案",
                    },
                ],
            },
            "overlays": [],
        },
        {
            "id": "p_matrix_merge_nest",
            "title": "結合セルとセル内入れ子ASTを個別長方形タイルで描画する",
            "lead_message": "colspan/rowspan およびテーブル内 Card・Chart の入れ子を標準テーブル不使用の長方形集合で再現する。",
            "intent": {"primary_logic": "mapping", "page_role": "detail"},
            "body": {
                "id": "m_nest",
                "type": "Matrix",
                "variant": "text_table",
                "title": "統合マトリクス（セル結合＋入れ子AST）",
                "cols": ["大分類", "現状課題", "施策・構造", "定量目標"],
                "col_ratios": [0.14, 0.26, 0.36, 0.24],
                "rows": [
                    [
                        {"text": "営業基盤", "rowspan": 2, "emphasis": "primary"},
                        {"text": "情報が分散し引き継ぎ漏れが発生", "colspan": 2, "emphasis": "warn"},
                        {"text": "失注 ▲50%", "emphasis": "recommendation"},
                    ],
                    [
                        {"text": "集計に週次で6時間を消費"},
                        {
                            "emphasis": "recommendation",
                            "body": {
                                "id": "cell_card_01",
                                "type": "Card",
                                "title": "自動化モジュール",
                                "emphasis": "recommendation",
                                "sections": [
                                    {"heading": "日次自動同期", "detail": "各部門の更新データを深夜バッチで自動集約し整合検証を実行。", "metric": "自動"},
                                    {"heading": "異常アラート通知", "detail": "欠損値や滞留案件を検知し担当リーダーへ即時通知。"},
                                ],
                                "footer_bar": {"label": "効果", "text": "集計工数を週次6h→0.5hへ圧縮", "emphasis": "recommendation"},
                            },
                        },
                        {
                            "body": {
                                "id": "cell_chart_01",
                                "type": "Chart",
                                "variant": "scatter_2x2",
                                "title": "優先度",
                                "series": [{"name": "案", "points": [{"x": 1, "y": 2, "label": "A"}, {"x": 4, "y": 4, "label": "推奨B", "emphasis": "recommendation"}]}],
                            },
                        },
                    ],
                ],
            },
            "overlays": [],
        },
    ]

    for s in slides:
        res = lint_and_solve_slide(s)
        assert res["verdict"] == "PASS", f"{s['id']} failed: {res['issues']}"

    # Compile all to SVG/HTML/PPTX and run strict PPTX audit (table_count == 0!)
    out = compile_slides(slides, output_dir=str(tmp_path / "out"), formats=["svg", "html", "pptx"], deck_name="primitives_test", allow_fail=False)
    assert len(out["svg_paths"]) == len(slides)
    assert Path(out["html_path"]).exists()
    assert Path(out["pptx_path"]).exists()
    audit = out["pptx_audit"]
    assert audit["table_count"] == 0, f"Forbidden native tables found: {audit}"
    assert audit["out_of_bounds_count"] == 0, f"Out of bounds shapes: {audit['out_of_bounds']}"
    assert 6.59 <= audit["min_body_pt"] <= audit["max_body_pt"] <= 9.01, f"Font out of range: {audit}"
    assert audit["title_max_lines"] <= 1
    assert audit["lead_max_lines"] <= 2


def test_case_l3_04_auto_repair_zoom_extract():
    """Case L3-04: pyramid apex overflow FAIL -> cross_slide_zoom_extract -> both pages PASS."""
    s04 = _case_l3_04_pyramid_apex_overflow()
    base = lint_and_solve_slide(s04)
    assert base["verdict"] == "FAIL"
    assert any(i["code"] == "L3_PYRAMID_NEST_OVERFLOW" for i in base["issues"])

    ed = evaluate_layout_edits(s04, include_auto_repairs=True)
    zoom = next((r for r in ed["ranked_scenarios"] if r["name"] == "cross_slide_zoom_extract"), None)
    assert zoom is not None
    assert zoom["page_count"] == 2
    assert zoom["error_count"] == 0
    assert all(v in ("PASS", "WARN") for v in zoom["page_verdicts"])


def test_other_auto_repair_strategies():
    """Verify rebalance_ratios, cross_slide_focus_step, and cross_slide_carry_over trigger cleanly."""
    seq = _case_l3_01_four_chevron_dense()
    ed_seq = evaluate_layout_edits(seq, include_auto_repairs=True)
    names_seq = {r["name"] for r in ed_seq["ranked_scenarios"]}
    assert "rebalance_ratios" in names_seq
    assert "cross_slide_focus_step" in names_seq

    sp3 = {
        "id": "co_test",
        "title": "3領域分割の継続ページ展開テスト",
        "lead_message": "横3分割の資料を前頁右から次頁左へ引き継ぐ自動修復を検証する。",
        "intent": {"primary_logic": "enumeration", "page_role": "list"},
        "body": {
            "id": "sp3",
            "type": "Split",
            "direction": "horizontal",
            "ratios": [0.33, 0.34, 0.33],
            "children": [
                {"id": "c1", "type": "Card", "title": "領域1", "sections": [{"heading": "要点", "detail": "詳細説明1"}]},
                {"id": "c2", "type": "Card", "title": "領域2", "sections": [{"heading": "要点", "detail": "詳細説明2"}]},
                {"id": "c3", "type": "Card", "title": "領域3", "sections": [{"heading": "要点", "detail": "詳細説明3"}]},
            ],
        },
        "overlays": [],
    }
    ed_co = evaluate_layout_edits(sp3, include_auto_repairs=True)
    names_co = {r["name"] for r in ed_co["ranked_scenarios"]}
    assert "cross_slide_carry_over" in names_co


def test_case_l3_05_all_linter_rules_detected():
    """Case L3-05: verify all 17+ Linter violation codes are deterministically detected."""
    detected: set[str] = set()

    bad1 = {
        "id": "bad1",
        "title": "このタイトルは意図的に非常に長く設計されており1行20pxの上限幅を確実に超えて2行以上へ折り返すように書かれていますああああああああああああああああああああ",
        "lead_message": "これは最大強調したい推奨案ですが、図中に一切の強調がない状態を再現します。さらにリード文も意図的に非常に長く書いて3行以上にオーバーフローさせるためのテスト文章です。" * 3,
        "intent": {"primary_logic": "enumeration", "page_role": "team"},
        "color_role_map": {"risk": "#B91C1C", "recommendation": "#B91C1C"},
        "body": {
            "id": "seq_bad",
            "type": "Sequence",
            "variant": "chevron",
            "slots": [
                {
                    "id": "sb0",
                    "title": "並列A",
                    "body": {
                        "id": "cy_bad",
                        "type": "Cycle",
                        "directed": False,
                        "flow_direction": "rtl",
                        "font_px": 15.0,
                        "nodes": [{"id": "n0", "label": "A"}, {"id": "n1", "label": "B"}],
                    },
                },
            ],
        },
        "overlays": [
            {"id": "ov_bad_ref", "type": "focus_frame", "target_ids": ["NO_SUCH_NODE"], "label": "破損"},
            {"id": "ov_occ", "type": "callout", "text": "被覆テスト", "box": {"x": 40, "y": 140, "w": 600, "h": 300}},
        ],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad1)["issues"])

    bad_no_emph = {
        "id": "bad_no_emph",
        "title": "強調なしテスト",
        "lead_message": "今回対象となる最優先の推奨案を整理する。",
        "intent": {"primary_logic": "enumeration", "page_role": "list"},
        "body": {"id": "c_plain", "type": "Card", "title": "無強調", "sections": [{"heading": "項目", "detail": "強調なしの本文説明テキスト"}]},
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad_no_emph)["issues"])

    bad2 = {
        "id": "bad2",
        "title": "順序・導出・対称・過多図・チャート単位・複雑図のテスト",
        "lead_message": "複数の意味-視覚不整合ルールをまとめて検知できることを確認する。",
        "intent": {"primary_logic": "contrast", "page_role": "decision"},
        "body": {
            "id": "sp_bad",
            "type": "Split",
            "direction": "horizontal",
            "children": [
                {"id": "f1", "type": "Matrix", "cols": ["A", "B", "C"], "rows": [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["10", "11", "12"]]},
                {"id": "f2", "type": "Chart", "variant": "bar", "unit": "万円", "categories": ["A"], "series": [{"name": "S", "values": [10]}]},
                {"id": "f3", "type": "Chart", "variant": "bar", "unit": "万円", "categories": ["A"], "series": [{"name": "S", "values": [90]}]},
                {"id": "f4", "type": "Tree", "root": {}},
            ],
        },
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad2)["issues"])

    bad3 = {
        "id": "bad3",
        "title": "順序矢印なしテスト",
        "lead_message": "順序ロジックで矢印も番号もない。",
        "intent": {"primary_logic": "sequence", "page_role": "process"},
        "body": {
            "id": "sp_seq",
            "type": "Split",
            "direction": "horizontal",
            "connector": "none",
            "children": [
                {"id": "ca", "type": "Card", "title": "要件整理", "bullets": ["x"]},
                {"id": "cb", "type": "Card", "title": "開発実装", "bullets": ["y"]},
            ],
        },
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad3)["issues"])

    bad4 = {
        "id": "bad4",
        "title": "導出等幅2列テスト",
        "lead_message": "導出ロジックで等幅かつ導出三角なし。",
        "intent": {"primary_logic": "derivation", "page_role": "proposal"},
        "body": {
            "id": "sp_der",
            "type": "Split",
            "direction": "horizontal",
            "ratios": [0.5, 0.5],
            "connector": "none",
            "children": [
                {"id": "da", "type": "Card", "title": "根拠", "bullets": ["x"]},
                {"id": "db", "type": "Card", "title": "結論", "bullets": ["y"]},
            ],
        },
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad4)["issues"])

    bad5 = {
        "id": "bad5",
        "title": "体制図に循環図を使ったテスト",
        "lead_message": "指揮系統にCycleは不適切。",
        "intent": {"primary_logic": "hierarchy", "page_role": "team"},
        "body": {"id": "cy_org", "type": "Cycle", "directed": True, "nodes": [{"label": "A"}, {"label": "B"}, {"label": "C"}]},
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad5)["issues"])

    bad6 = {
        "id": "bad6",
        "title": "過度な入れ子テスト",
        "lead_message": "入れ子深度が4段以上。",
        "intent": {"primary_logic": "enumeration", "page_role": "detail"},
        "body": {
            "id": "d0", "type": "Split", "children": [
                {"id": "d1", "type": "Split", "children": [
                    {"id": "d2", "type": "Split", "children": [
                        {"id": "d3", "type": "Split", "children": [
                            {"id": "d4", "type": "Card", "title": "深層", "bullets": ["z"]}
                        ]}
                    ]}
                ]}
            ]
        },
        "overlays": [],
    }
    detected.update(i["code"] for i in lint_and_solve_slide(bad6)["issues"])

    expected = {
        "L3_TITLE_OVERFLOW",
        "L3_LEAD_OVERFLOW",
        "L3_PARALLEL_CHEVRON",
        "L3_ORDER_WITHOUT_FLOW",
        "L3_DERIVATION_FLAT_SPLIT",
        "L3_SYMMETRIC_CONTRAST",
        "L3_NO_EMPHASIS_ON_FOCUS",
        "L3_UNDIRECTED_CYCLE",
        "L3_REVERSE_FLOW",
        "L3_COLOR_ROLE_COLLISION",
        "L3_TOO_MANY_MAJOR_FIGS",
        "L3_FONT_TOO_LARGE",
        "L3_RING_ORG_CHART",
        "L3_EXCESSIVE_NESTING",
        "L3_SPARSE_UNDERFILL",
        "L3_UNIFIED_CHART_SCALE",
        "L3_COMPLEX_WITHOUT_CALLOUT",
        "L3_BROKEN_OVERLAY_REF",
        "L3_EMPTY_NESTED_SLOT",
        "L3_OVERLAY_OCCLUSION",
    }
    missing = expected - detected
    assert not missing, f"Missing detected codes: {sorted(missing)}"


def test_compile_blocks_fail_and_supports_custom_theme(tmp_path: Path):
    bad = _case_l3_04_pyramid_apex_overflow()
    with pytest.raises(ValueError, match="allow_fail=False"):
        compile_slides([bad], output_dir=str(tmp_path / "blocked"), formats=["pptx"], allow_fail=False)

    theme_path = Path(__file__).resolve().parent.parent / "examples" / "theme.example.json"
    good = _case_l3_02_eval_matrix_and_rec()
    out = compile_slides([good], output_dir=str(tmp_path / "themed"), formats=["svg", "html", "pptx"], theme_path=str(theme_path), allow_fail=False)
    svg_txt = Path(out["svg_paths"][0]).read_text(encoding="utf-8")
    assert "#0F3D5E" in svg_txt
    assert out["pptx_audit"]["table_count"] == 0
    assert out["pptx_audit"]["passed"] is True
    assert out["pptx_audit"]["out_of_bounds_count"] == 0


def test_suggest_topology_boosts_and_tbd_no_fabrication():
    # L2 FAIL with attack+rebuttal -> boost eval_matrix + inject [TBD: ...]
    l2_fail = {
        "verdict": "FAIL",
        "sigma_claim": 0.58,
        "items": [
            {"id": "d0", "role": "support"},
            {"id": "d1", "role": "attack"},
            {"id": "d2", "role": "rebuttal"},
        ],
        "deficiencies": [{"type": "MISSING_PILLAR", "severity": "critical", "delta_sigma": 0.14, "detail": "ROI試算が未取得"}],
    }
    s1 = suggest_slide_topology("contrast", page_role="decision", l2_result=l2_fail)
    assert s1["candidates"][0]["name"] == "eval_matrix_with_recommendation"
    assert s1["has_tbd_placeholders"] is True
    assert "[TBD:" in str(s1["candidates"][0]["ast_skeleton"])

    # L1 3-tier AU ladder -> boost hierarchy_with_nested_matrix
    l1_ladder = {
        "spread_off_au": 0.72,
        "layers": [
            {"key": "abstract", "items": [{"text": "採用強化"}]},
            {"key": "middle", "items": [{"text": "開発基盤整備"}]},
            {"key": "concrete", "items": [{"text": "Git講座"}]},
        ],
    }
    s2 = suggest_slide_topology("enumeration", l1_result=l1_ladder)
    assert s2["candidates"][0]["name"] == "hierarchy_with_nested_matrix"

    # sequence -> chevron with vertical Split slots
    s3 = suggest_slide_topology("sequence", page_role="process")
    assert s3["candidates"][0]["name"] == "sequence_chevron_vertical_stack"
    assert s3["candidates"][0]["ast_skeleton"]["slots"][0]["body"]["type"] == "Split"
    assert s3["candidates"][0]["ast_skeleton"]["slots"][0]["body"]["direction"] == "vertical"
