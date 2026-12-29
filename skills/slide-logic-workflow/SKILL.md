---
name: slide-logic-workflow
description: >-
  雑なメモや企画アイデアから、発想・構成設計・論証検証・欠損調査・粒度整備・高密度Blueprint AST＆
  Layout IR 設計まで全8スキルを自動ルーティングする統合オーケストレータースキル（最終スライド描画は
  Claude Code 等のホストエージェントへ委譲）。
---

# Slide Logic Workflow（全 8 スキル・3 階建て統合オーケストレーター）

`slide-stack` MCP サーバー（全 24 ツール）と 7 つの専門スキルを `./slide-work/` 共通中間データ契約で疎結合に連携させ、
**発想 → 構成 → 根拠整備 → 2階 論証・欠損調査 → 1階 粒度 → 3階 Blueprint AST / Layout IR 検証** を一気通貫で回し、最終描画（PPTX / Slides / HTML）はホストエージェントへ委譲する統合ガイドである。

## ルーティング表（ユーザーの現在地から最短ルートを選ぶ）

| 依頼内容・現在地 | 起動スキル | 入出力 |
|---|---|---|
| 目的/手段の整理・アイデア出し・前提疑い | `slide-ideation` | → `./slide-work/01_ideation.md` |
| デッキ構成・主張連鎖 `C1→C2→C3`・頁設計・時間/枚数配分 | `slide-outline-architect` | `01_ideation.md` → `02_outline.md`（`lint_outline`・必要時 `allocate_deck_budget`） |
| 雑多メモを1項目1命題＋事実/仮説分離・用語同期 | `slide-evidence-framer` | → `./glossary.json`, `03_briefs/slide_XX.json` |
| 主張を支えきれるか検証・足りない穴の逆算・多段連鎖監査・最小修正集合 | `slide-argument-solver`（2階） | `03_briefs/slide_XX.json` 更新（`l2_result`）＋ `solve_deck_argument` ＋ `find_minimal_argument_fix` |
| `Δσ(C)` 最大の欠損を狙い撃ちで調査 | `slide-gap-research` | `deficiencies` → `evaluate_argument_edits` 検証 |
| 並列箇条書きの粒度（AU）・包含・重複整理 | `slide-logic-linter`（1階） | `03_briefs/slide_XX.json` 更新（`l1_result`） |
| 論理検証済みブリーフから AST / Layout IR 設計・検証（描画はホスト側） | `slide-blueprint-designer`（3階） | → `04_ast/slide_XX.diagram.json` |
| 最初から最後まで一気通貫 | 本フルコース（Phase 0 → 5） | 全中間ファイルを順次生成 |

## 共通中間データ契約（`./slide-work/`）
- `./glossary.json`：`{"用語": "1行定義"}`
- `./slide-work/01_ideation.md`：5 セクション（打ち手・見込みは全件 `[hypothesis]`）
- `./slide-work/02_outline.md`：各頁の `slide_id`, `claim`, `scheme`, `primary_logic`, `secondary_logic`, `page_role`（`lint_outline` PASS）
- `./slide-work/03_briefs/slide_XX.json`：`claim`, `scheme`, `items[]`, `l2_result`, `l1_result`
- `./slide-work/04_ast/slide_XX.diagram.json`：検証済み Compositional Slide AST ＋ 確定座標 `layout_ir`（`verdict != "FAIL"`、描画はホストエージェント担当）

## フルコース実行手順

### Phase 0：発想 ＆ デッキ構成設計（`slide-ideation` → `slide-outline-architect`）
1. 要件が曖昧なら `slide-ideation` で目的/手段分離・前提疑い・想定反論を `./slide-work/01_ideation.md` に出力（全件 `[hypothesis]`）。
2. `slide-outline-architect` で 6 種の話の組み立て型から選び、`./slide-work/02_outline.md` を作成して `lint_outline` を通す。

### Phase 1：根拠整備 ＆ 用語同期（`slide-evidence-framer`）
1. 各頁のメモを 1 項目 1 命題・`quantitative`/`qualitative`/`hypothesis` に分解。
2. `scan_unknown_terms(glossary_path="./glossary.json")` で未知語・多義語を確認し、`update_glossary` で保存。
3. `./slide-work/03_briefs/slide_XX.json` を書き出す。

### Phase 2：2階 論証ソルバー ＆ 欠損駆動調査（`slide-argument-solver` ⇄ `slide-gap-research`）
1. `solve_argument` を実行し、`audit_hints` を確認・必要なら `role_override` で再評価。
2. `verdict == "FAIL"` の場合、架空値を捏造せず、`deficiencies` 上位の穴を `slide-gap-research` で調査するか、`evaluate_argument_edits` で「データ補完 vs 主張トーンダウン」を比較してユーザーに決定を委ねる。
3. 結果を `03_briefs/slide_XX.json` の `l2_result` へ保存。複数スライドの主張連鎖が揃った段階で `solve_deck_argument`（既定 0 秒起動、`check_edge_semantics=True` で誤配線監査可）を実行し、循環・孤立・極性矛盾・仮説ロンダリングと大域ボトルネックを確認する。`FAIL` 時は `find_minimal_argument_fix`（0 秒起動・厳密 Branch-and-Bound）で最小コスト修正集合または `UNFIXABLE` を確定する。

### Phase 3：1階 横の幾何学 Linter（`slide-logic-linter`）
1. 各スライド・階層の並列要素に対して `lint_slide`（または `lint_outline`）を実行。
2. 段差・包含・重複があれば `evaluate_rewrites` で実測採点して解消し、`l1_result` へ保存。数値・単位・算術の頁横断整合性は `audit_deck_numbers`（0 秒起動）で確認する。

### Phase 4：3階 Blueprint AST ＆ Layout IR 設計（`slide-blueprint-designer`）
1. `suggest_slide_topology`（0秒起動）でレイアウト Prior × `l2_result` × `l1_result` から骨格候補を取得（未解消欠損は `[TBD: ...]` を誠実に保持）。
2. 高密度入れ子 AST を構築し、`lint_slide_layout` で 17 規則と `L3_SPARSE_UNDERFILL`（占有率 ≥ 35%〜40% 目安）を検証。
3. 必要に応じ `evaluate_layout_edits(include_auto_repairs=True)` で 4 種自動修復を評価。
4. 全頁の AST が揃ったら `lint_deck_visual_rhythm`（0 秒起動）でデッキ全体の骨格単調さ・強調色過剰を監査し、必要なら `monotony_breaker` 候補で中央頁を置換する。テーマ変更時は `audit_deck_accessibility`（0 秒起動）で WCAG 2.1・P/D/T 型色覚多様性を検査し、提出直前に `audit_deck_integrity`（0 秒起動）で未解決プレースホルダ・参照切れ・孤立 Appendix・出典欠落・用語未登録を一括ゲートする。
5. `./slide-work/04_ast/slide_XX.diagram.json` に保存した検証済み AST / `layout_ir` をホストエージェント（例：Claude Code）へ渡し、社内テンプレート／ネイティブ PPTX／Google Slides 等で描画する。

### Phase 5：最終メトリクス報告
1. 各層の定量メトリクス（2階 `σ(C)`・残存欠損、1階 `spread_off_au`、3階 `occupancy`・`layout_ir` 境界）と出力 AST パスを簡潔に報告する。
