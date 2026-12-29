---
name: slide-blueprint-designer
description: >-
  論証・粒度検証済みのスライドブリーフ（./slide-work/03_briefs/slide_XX.json）を、
  3階 MCP ツール群（0秒起動・純粋決定論的）を使って高密度な Compositional Diagram AST ＆
  確定座標 Layout IR へ変換・検証するスキル（17規則 Linter・4種自動修復・Deck 視覚リズム監査）。
  最終的なスライド描画（PowerPoint / Google Slides / HTML 等）はホストエージェント（例：Claude Code）が
  本スキルの出力 AST / Layout IR を受け取って実行する。
---

# Slide Blueprint Designer（3階：検証済み Blueprint AST ＆ Layout IR 設計）

3 階の 7 ツール（`suggest_slide_topology`, `lint_slide_layout`, `evaluate_layout_edits`, `lint_deck_visual_rhythm`, `allocate_deck_budget`, `audit_deck_accessibility`, `audit_deck_integrity`）は **ML モデルを一切ロードせず 0 秒起動**する純粋決定論的エンジンである。

> **責務分離**：`slide-stack` は **論理・数値・空間制約を満たした Blueprint AST と確定座標 Layout IR の提供** に専念し、実際のスライドファイル生成（ネイティブ PowerPoint / 社内 `.pptx` テンプレート適用 / Google Slides / HTML 等）はホストエージェント側（例：Claude Code）が担う。

主要な入れ子 AST パターンは [references/ast_cookbook.md](references/ast_cookbook.md) を参照すること。

## 出力契約
- AST / Layout IR 中間ファイル：`./slide-work/04_ast/slide_XX.diagram.json`（`verdict != "FAIL"`、`layout_ir` 座標・フォント範囲・占有率・`[TBD: ...]` を含む）

## 絶対に守るべき品質不変条件
1. **タイル型マトリクス設計**：`Matrix`・`TimelineGrid` のセル・結合（`colspan`/`rowspan`）・ガントバーはガター付き個別矩形領域として座標確定される。ホスト側で描画する際もこの配置と重なり禁止を守る。
2. **高密度タイポグラフィ**：タイトル 1 行（20px Bold）、リード文 2 行（13px SemiBold）、本文・表セル・図中文字は上限 12px（9.0pt）・標準 10〜11.5px・下限 8.8px（6.6pt）。
3. **スカスカ防止（`L3_SPARSE_UNDERFILL`）**：占有率 35% 未満の警告が出たら、縦多段スタック（`Split(vertical)`）・`Card.sections`・`Card.footer_bar`・具体タスクや定量補足を追加して **占有率 40% 以上** へ高密度化する。
4. **欠損の誠実な可視化**：2 階で `verdict == "FAIL"` の未解消欠損がある場合は架空数値で埋めず、`emphasis: "risk"` と `[TBD: ...]` を残す。

## 標準ワークフロー（5 ステップ）
1. **トポロジー推薦**：`suggest_slide_topology(primary_logic=..., secondary_logic=..., page_role=..., l2_result=..., l1_result=...)` を呼び、レイアウト Prior × 1階・2階構造に適合した骨格候補を受け取る。
2. **高密度 AST 構築**：推薦骨格を土台に `./slide-work/03_briefs/slide_XX.json` の全内容を詰め込む（`Card.sections` / `footer_bar` / セル結合 `colspan`/`rowspan` / セル内子 AST / Overlay 5 種を積極活用）。比較表（`Matrix`）を組む場合は事前に **`lint_matrix_axes`** で重複列・ズレセル・列内 1 AU 粒度ブレを確認し、文字量過多の削り込みには **`rank_information_contribution`** を利用する。
3. **空間・密度 Lint**：`lint_slide_layout(slide_ast=..., theme_path=...)` を実行し、全 17 規則の `error`（はみ出し・意味ずれ・参照切れ・空スロット）と `L3_SPARSE_UNDERFILL`（スカスカ警告）を確認。
4. **自動修復・比較**：`FAIL` または改善余地がある場合は `evaluate_layout_edits(slide_ast=..., include_auto_repairs=True)` で 4 種自動修復（`rebalance_ratios`, `cross_slide_zoom_extract`, `cross_slide_focus_step`, `cross_slide_carry_over`）を比較し、最良案を採用する。`verdict != "FAIL"` の AST を `./slide-work/04_ast/slide_XX.diagram.json` へ保存。
5. **デッキ視覚リズム監査・配色アクセシビリティ・出荷前整合ゲート**：複数スライドの AST が揃ったら `lint_deck_visual_rhythm(slides_ast=[...], suggest_repairs=True)` で単調連続と強調色過剰を監査し、配色カスタマイズ時は `audit_deck_accessibility(theme=..., theme_path=...)` で WCAG 2.1 と P/D/T 型色覚多様性（違反時は色相保存の最小補正色を適用）を検証する。提出直前には `audit_deck_integrity(slides=[...], glossary_path=...)` で ID 重複・未解決 `[TBD]`・参照切れ・孤立 Appendix・単位/出典欠落・用語未登録をゼロにする。
6. **ホストエージェントへ受け渡し（描画委譲）**：`./slide-work/04_ast/slide_XX.diagram.json` に保存した検証済み AST と `layout_ir`（確定ボックス座標・`[8.8, 12.0] px` フォント上限・占有率・強調ロール・`[TBD: ...]`）をホストエージェント（例：Claude Code）へ渡し、社内テンプレート／ネイティブ PowerPoint／Google Slides／HTML 等で最終スライドへ描画する。
