# レイアウト設計図・アクセシビリティ・提出前リリースゲートマニュアル

> 本レイヤーの全 7 ツールは **ML モデル・`numpy`・`python-pptx` を一切使わず 0 秒起動**する純粋決定論的エンジン。
> `slide-stack` は論理・数値・空間制約を満たした設計図（AST + 確定座標 Layout IR）の提供に専念し、最終描画（PowerPoint / Google Slides / HTML 等）はホストエージェント側が担う。

## 1. レイアウト設計・17規則検査・視覚リズム

主要な入れ子 AST パターンは [ast-cookbook.md](ast-cookbook.md) を参照。

### 守るべき品質不変条件
- **タイル型マトリクス**：`Matrix` / `TimelineGrid` のセル・結合（`colspan`/`rowspan`）・バーはガター付き個別矩形領域として座標確定。描画時もこの配置と重なり禁止を守る。
- **高密度タイポグラフィ**：キャンバス `1280 × 720 px`。タイトル 1 行（20px Bold）、リード文 2 行（13px SemiBold）、本文・表セル・図中文字は上限 12px（9.0pt）・標準 10〜11.5px・下限 8.8px（6.6pt）。
- **スカスカ防止（`L3_SPARSE_UNDERFILL`）**：占有率 35% 未満警告が出たら、`Split(vertical)` / `Card.sections` / `Card.footer_bar` / 具体補足で **40% 以上** へ高密度化。
- **欠損の誠実な可視化**：未解消欠損がある箇所は架空数値で埋めず、`emphasis: "risk"` と `[TBD: ...]` を残す。

### ツール使い分け
1. **`suggest_slide_topology(primary_logic=..., secondary_logic=..., page_role=..., l2_result=..., l1_result=...)`**：レイアウト Prior × 1階/2階結果から骨格候補を推薦。
2. **`lint_slide_layout(slide_ast=..., theme_path=...)`**：全 17 規則（はみ出し・意味ずれ・参照切れ・空スロット・スカスカ等）を検証し確定座標 `layout_ir` を返却。
3. **`evaluate_layout_edits(slide_ast=..., include_auto_repairs=True)`**：4 種自動修復（`rebalance_ratios`, `cross_slide_zoom_extract`, `cross_slide_focus_step`, `cross_slide_carry_over`）とカスタム案を比較ランキング。
4. **`lint_deck_visual_rhythm(slides_ast=[...], suggest_repairs=True)`**：同一骨格の 3 頁以上連続（`L3_DECK_TOPOLOGY_MONOTONY`）と強調色・警告赤の使いすぎ（`L3_DECK_EMPHASIS_OVERUSE`）を監査し、単調打破の代替トポロジーを提案。

---

## 2. 配色コントラスト・色覚多様性監査（`audit_deck_accessibility`）

テーマ配色や明示的な `(fg, bg)` ペアを変更・検証するときに使用：
- `aa_normal_ratio`（既定 `4.5`）：通常文字の WCAG 2.1 AA 基準。
- `aa_large_ratio`（既定 `3.0`）：UI 境界・全 `chart_series_*`・大文字（`is_large_text=True`）基準。
- `cvd_method`（既定 `"vienot_lms_lab"`、`"machado_lab"` 選択可）・`cvd_min_delta_e`（既定 `10.0`）：意味対立ペア（`risk`/`recommendation`, `risk`/`primary`, `warn`/`recommendation`）およびグラフ系列ペアの P/D/T 型識別性チェック。
- 違反時は色相保存の二分探索による最小補正色（8-bit `#RRGGBB` 保証）を `fix.fixed_hex` としてそのまま案内する（中間グレー上の AAA `7.0:1` など数学的に不能な場合は正直に `fixable=False` と返す）。
- 既定テーマに独自配色をマージせず単体検査したい場合は `merge_default_theme=False`。

---

## 3. 提出前リリースゲート（`audit_deck_integrity`）

資料提出・共有前の最終検品として 6 規則を一括チェックする：
1. **`INT_DUPLICATE_SLIDE_ID`**：空白・`None`・重複した `slide_id`。
2. **`INT_UNRESOLVED_PLACEHOLDER`**：`[TBD: ...]`・独立 `TBD`/`FIXME`/`XXX`/`TODO`・`未定`・`要確認`・`仮値`・`20XX年`/`XX万円`/`XX%`・`??%`/`???`・`Lorem ipsum`（`未定義`・`未定着`・`重要確認`・`TODOリスト管理機能`・`XXXL` 等の通常語は誤検知しない）。
3. **`INT_BROKEN_REFERENCE`**：空白・`None`・自己参照・存在しない ID への `references[]`。
4. **`INT_ORPHAN_APPENDIX`**：循環対応 BFS で本編（`role == "main"`）から到達できない迷子 Appendix。
5. **`INT_MISSING_DATA_PROVENANCE`**：`Chart` の単位・出典欠落（`[""]` や空白・仮値出典も欠落扱い）、`AssetSlot` 未設定（`require_matrix_source=True` で `Matrix` 出典も必須化可能）。
6. **`INT_UNDEFINED_GLOSSARY_TERM`**：`terms_used[]` に含まれる `glossary` 未登録語（`list`/`dict`/`aliases`/NFKC/全角空白対応）。

`FAIL` が出たら、修正漏れリストを簡潔な箇条書きにまとめて提示する。
