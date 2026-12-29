# Layer 3 AST Cookbook（高密度 Compositional Slide AST パターン集）

キャンバスは `1280 × 720 px`（`13.333 × 7.5 in`）。本文フォントは **8.8〜12.0 px（6.6〜9.0 pt）厳守**。

## 1. 比較評価＋推奨結論（`eval_mark` Matrix × 導出三角 × 高密度 Card）

2 階で `attack` + `rebuttal` がある場合の第 1 候補。`Matrix` は標準テーブルを使わず、ガター（列間 4px・行間 4px・見出し下 6px）付きの個別長方形タイル領域として座標確定される。

```json
{
  "id": "split_decision",
  "type": "Split",
  "direction": "horizontal",
  "ratios": [0.60, 0.40],
  "connector": "triangle",
  "children": [
    {
      "id": "eval_matrix",
      "type": "Matrix",
      "variant": "eval_mark",
      "title": "3案の総合比較マトリクス",
      "cols": ["評価軸", "現状維持", "案A", "案B（推奨）"],
      "col_ratios": [0.28, 0.22, 0.24, 0.26],
      "col_emphasis": ["none", "dim", "none", "recommendation"],
      "rows": [
        ["投資回収", {"mark": "—", "text": "対象外"}, {"mark": "△", "text": "36ヶ月"}, {"mark": "◎", "text": "14ヶ月", "emphasis": "recommendation"}],
        ["リスク統制", {"mark": "△", "text": "属人化"}, {"mark": "×", "text": "予算超過", "emphasis": "risk"}, {"mark": "◎", "text": "補助金後適正", "emphasis": "recommendation"}]
      ],
      "footer_note": "※ 補助金適用後の初年度支出基準"
    },
    {
      "id": "rec_card",
      "type": "Card",
      "title": "推奨方針：案Bの段階導入",
      "badge": "推奨",
      "emphasis": "recommendation",
      "kpi": "投資回収 14ヶ月",
      "sections": [
        {"heading": "① 予算制約のクリア", "detail": "補助金と分割契約で初年度支出を1,200万円へ圧縮。", "metric": "▲73%", "emphasis": "recommendation"},
        {"heading": "② リスク統制", "detail": "営業1部PoCと事前セキュリティ監査を先行実施。", "metric": "段階移行", "emphasis": "primary"}
      ],
      "footer_bar": {"label": "次アクション", "text": "今月中に補助金申請とPoC合意を完了する。", "emphasis": "recommendation"}
    }
  ]
}
```

## 2. 4 矢羽根 × 縦多段スタック（`Sequence` → `Split(vertical)`）

工程スライドのスカスカ（`L3_SPARSE_UNDERFILL`）を防ぎ、上段＝要点/図解・下段＝タスク/成果物帯に整理するパターン。

```json
{
  "id": "seq_main",
  "type": "Sequence",
  "variant": "chevron",
  "slots": [
    {
      "id": "s0",
      "title": "1. 現状診断",
      "body": {
        "id": "s0_v",
        "type": "Split",
        "direction": "vertical",
        "ratios": [0.46, 0.54],
        "children": [
          {"id": "s0_top", "type": "Matrix", "variant": "text_table", "cols": ["観点", "課題"], "rows": [["業務", "転記負荷"], ["データ", "Excel分散"]]},
          {
            "id": "s0_bot",
            "type": "Card",
            "title": "タスク・成果物",
            "sections": [{"heading": "現場調査", "detail": "主要5部門へのヒアリングを実施。", "metric": "2週間"}],
            "footer_bar": {"label": "成果物", "text": "課題一覧マップ", "emphasis": "primary"}
          }
        ]
      }
    }
  ]
}
```

## 3. セル結合（`colspan`/`rowspan`）＆ セル内入れ子（`table_embedded`）

```json
{
  "id": "m_embed",
  "type": "Matrix",
  "variant": "text_table",
  "cols": ["大分類", "現状課題", "解決モジュール", "KPI"],
  "rows": [
    [
      {"text": "営業基盤", "rowspan": 2, "emphasis": "primary"},
      {"text": "情報分散による失注", "colspan": 2, "emphasis": "warn"},
      {"text": "失注 ▲50%", "emphasis": "recommendation"}
    ],
    [
      "週6時間の集計工数",
      {
        "emphasis": "recommendation",
        "body": {
          "id": "inner_card",
          "type": "Card",
          "title": "自動同期",
          "sections": [{"heading": "バッチ集約", "detail": "深夜自動取込と異常通知。", "metric": "自動"}],
          "footer_bar": {"label": "効果", "text": "週6h→0.5h", "emphasis": "recommendation"}
        }
      },
      {
        "body": {
          "id": "inner_chart",
          "type": "Chart",
          "variant": "scatter_2x2",
          "title": "優先度",
          "series": [{"name": "案", "points": [{"x": 1, "y": 2, "label": "A"}, {"x": 4, "y": 4, "label": "推奨B", "emphasis": "recommendation"}]}]
        }
      }
    ]
  ]
}
```

## 4. 新規 3 プリミティブ（`TimelineGrid`, `Tree`, `AssetSlot`）

- **`TimelineGrid`**: `periods: ["M1", ...]`, `lanes: [{label, bars:[{start_col, end_col, text, emphasis}], milestones:[{col, label}]}]`（すべて長方形タイル領域として配置）
- **`Tree`**: `orientation: "top_down" | "left_right"`, `root: {id, label, sublabel, emphasis, children:[...]}`（直交コネクタ線配置）
- **`AssetSlot`**: `asset_kind: "mockup" | "photo" | "doc_sample"`, `aspect_ratio: "16:9"`, `caption`, `image_path?`

## 5. Overlay 5 種

- `focus_frame`: `{"id": "ov1", "type": "focus_frame", "target_ids": ["eval_matrix.c3"], "label": "推奨案", "semantic_role": "recommendation"}`
- `return_arrow`: `{"id": "ov2", "type": "return_arrow", "from": "s3", "to": "s0", "label": "改善反映"}`
- `side_arrow`: `{"id": "ov3", "type": "side_arrow", "side": "left", "direction": "down", "target_id": "h03", "label": "抽象→具体"}`
- `callout`: `{"id": "ov4", "type": "callout", "text": "要確認ポイント", "box": {"x": 860, "y": 540, "w": 220, "h": 42}, "semantic_role": "risk"}`
- `index_badge`: `{"id": "ov5", "type": "index_badge", "target_id": "s2", "index": 1, "semantic_role": "recommendation"}`
