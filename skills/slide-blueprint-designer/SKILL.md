---
name: slide-blueprint-designer
description: >-
  論証・粒度検証済みのスライドブリーフ（./slide-work/03_briefs/slide_XX.json）を、
  3階 MCP ツール群（0秒起動・純粋決定論的）を使って高密度な Compositional Diagram AST へ変換し、
  17規則 Linter（L3_SPARSE_UNDERFILL 含む）・4種自動修復・SVG/HTML/編集可能 PPTX（add_table 禁止）へ
  コンパイルするスキル。「スライドをSVGやPPTXにコンパイルしたい」「レイアウトASTを設計・最適化したい」
  「スカスカやはみ出しを直して編集可能PPTXを出力したい」ときに使用する。
---

# Slide Blueprint Designer（3階：再帰的 Compositional Slide Compiler）

3 階の 5 ツール（`suggest_slide_topology`, `lint_slide_layout`, `evaluate_layout_edits`, `lint_deck_visual_rhythm`, `compile_slide`）は **ML モデルを一切ロードせず 0 秒起動**する純粋決定論的エンジンである。

主要な入れ子 AST パターンは [references/ast_cookbook.md](references/ast_cookbook.md) を参照すること。

## 出力契約
- AST 中間ファイル：`./slide-work/04_ast/slide_XX.diagram.json`（`verdict != "FAIL"`）
- 最終成果物：`./slide-work/05_output/`（`slide_XX.svg`, `deck_preview.html`, `deck.pptx`）

## 絶対に守るべき品質不変条件
1. **PowerPoint 標準テーブル（`add_table`）不使用**：全 `Matrix`・`TimelineGrid` はガター付き個別長方形タイルとして自動描画される（`pptx_audit.table_count == 0`）。
2. **高密度タイポグラフィ**：タイトル 1 行（20px Bold）、リード文 2 行（13px SemiBold）、本文・表セル・図中文字は上限 12px（9.0pt）・標準 10〜11.5px・下限 8.8px（6.6pt）。
3. **スカスカ防止（`L3_SPARSE_UNDERFILL`）**：占有率 35% 未満の警告が出たら、縦多段スタック（`Split(vertical)`）・`Card.sections`・`Card.footer_bar`・具体タスクや定量補足を追加して **占有率 40% 以上** へ高密度化する。
4. **欠損の誠実な可視化**：2 階で `verdict == "FAIL"` の未解消欠損がある場合は架空数値で埋めず、`emphasis: "risk"` と `[TBD: ...]` を残す。

## 標準ワークフロー（5 ステップ）
1. **トポロジー推薦**：`suggest_slide_topology(primary_logic=..., secondary_logic=..., page_role=..., l2_result=..., l1_result=...)` を呼び、レイアウト Prior × 1階・2階構造に適合した骨格候補を受け取る。
2. **高密度 AST 構築**：推薦骨格を土台に `./slide-work/03_briefs/slide_XX.json` の全内容を詰め込む（`Card.sections` / `footer_bar` / セル結合 `colspan`/`rowspan` / セル内子 AST / Overlay 5 種を積極活用）。比較表（`Matrix`）を組む場合は事前に **`lint_matrix_axes`** で重複列・ズレセル・列内 1 AU 粒度ブレを確認し、文字量過多の削り込みには **`rank_information_contribution`** を利用する。
3. **空間・密度 Lint**：`lint_slide_layout(slide_ast=..., theme_path=...)` を実行し、全 17 規則の `error`（はみ出し・意味ずれ・参照切れ・空スロット）と `L3_SPARSE_UNDERFILL`（スカスカ警告）を確認。
4. **自動修復・比較**：`FAIL` または改善余地がある場合は `evaluate_layout_edits(slide_ast=..., include_auto_repairs=True)` で 4 種自動修復（`rebalance_ratios`, `cross_slide_zoom_extract`, `cross_slide_focus_step`, `cross_slide_carry_over`）を比較し、最良案を採用する。`verdict != "FAIL"` の AST を `./slide-work/04_ast/slide_XX.diagram.json` へ保存。
5. **デッキ視覚リズム監査**：複数スライドの AST が揃ったら `lint_deck_visual_rhythm(slides_ast=[...], suggest_repairs=True)` を実行し、同一骨格 3 頁以上連続（`L3_DECK_TOPOLOGY_MONOTONY`）と強調色過剰（`L3_DECK_EMPHASIS_OVERUSE`）を監査する。単調連続が検知された場合は `monotony_breaker` が提案する代替トポロジーへ中央頁を置換して再検証する。
6. **同期コンパイル ＆ 監査**：全頁揃ったら `compile_slide(slides_ast=[...], output_dir="./slide-work/05_output", formats=["svg","html","pptx"], deck_name="deck", allow_fail=False)` を実行し、`pptx_audit`（`table_count == 0`, `out_of_bounds_count == 0`, `min_body_pt >= 6.6`, `max_body_pt <= 9.0`, タイトル 1 行・リード 2 行）を確認してユーザーへ報告する。
