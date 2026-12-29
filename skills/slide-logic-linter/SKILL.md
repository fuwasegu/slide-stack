---
name: slide-logic-linter
description: >-
  スライド構成・アウトライン・箇条書きの論理構造（抽象度の揃い・包含の混在・MECE・グルーピング）を、
  決定論的な幾何学 Linter（slide-stack MCP（1階ツール群））とプロジェクト用語集を使って検証・改善するスキル。
  ユーザーがスライドの骨子作成、箇条書きメモの構造化、提案書・プレゼン構成のレビュー、
  抽象度や粒度の整理を依頼したときに必ず使用する。
  単なる誤字脱字修正、デザイン・レイアウト調整、文章のトーン変更のみの依頼では使用しない。
---

# Slide Logic Linter（TDD for Slides ワークフロー）

このスキルは、LLM の「それっぽい作文」を封印し、**決定論的な幾何学 Linter（MCP サーバー）** と
**人間との対話（用語集・判断の委譲）** によって、論理的に破綻のないスライド構成を組み立てるための操縦マニュアルである。

## 入力抽出の方針（パーサーは基本 AI 任せ）

入力書類の形式（`MEMO.md`、議事録、提案書ドラフト、表形式など）は案件ごとにバラバラなため、
**固定の正規表現パーサーに頼らず、まず AI 自身が文脈を読んで各スライド・セクションの `parent` と `items` を抽出し、`lint_slide` に渡すこと**。
見出し＋ネスト箇条書きがはっきりしている Markdown 構成を一括確認したい場合のみ `lint_outline` を補助的に使う。

## 絶対原則（AI がやっていいこと / 絶対にやってはいけないこと）

- **原則 1：未知語・多義語を推測で埋めない**
  `scan_unknown_terms` が返した `unknown_cards` / `ambiguous_cards` は、AI の一般知識で勝手に解釈せず、
  必ずユーザーに 1 行定義を確認して `update_glossary` で `./glossary.json` に永続化する。
- **原則 2：並列か包含か曖昧なペアを勝手に統合・削除しない**
  `OVERLAP_CONFIRMATION`（紫の対話確認）が出た場合、勝手に項目を消したり統合したりせず、
  「並列の別論点として残すか、まとめるか」をユーザーに委ねる。
- **原則 3：リライト案・新見出し案は必ず `evaluate_rewrites` で採点し、元の意図を保つ案を優先する**
  言い換え案や上位見出しを思いつきで提示しない。必ず 3〜5 候補を作って `evaluate_rewrites` で幾何空間上の
  エラー数・`spread_off_au`・`target_dev_med_au` を実測し、元のサービス実態からズレない上位 2〜3 案を根拠付きで提案する。
  特に `DEPTH_TOO_ABSTRACT`（抽象すぎ）のときは、言い換え案だけでなく **「別スライド（上位の柱）へ逃がす」「親を 1 段具体化する」** 選択肢も必ず併記する。
- **原則 4：最大 3 イテレーションで一度ユーザーに返す**
  自動修正を無限ループさせない。最大 3 回の検証サイクルを回しても `WARN` / `FAIL` が残る場合は、
  その時点の数値と選択肢を提示して人間の判断を仰ぐ。

---

## 標準ワークフロー（4 ステップ）

詳細な警告コード別の処理・質問テンプレートは [references/playbook.md](references/playbook.md) を参照すること。

### Step 1：未知語・多義語スキャン ＆ 用語集の同期
1. ユーザーから受け取った書類・メモから抽出したテキスト群を `texts` 配列にして `scan_unknown_terms` を実行する（`glossary_path="./glossary.json"` を指定）。
2. `needs_human_clarification == true` の場合：
   - 構造の書き換えに進む前に、まずユーザーへ短い質問リストを提示する（`unknown_cards` と `ambiguous_cards` を分けて聞く）。
   - ユーザーから 1 行定義が返ってきたら、即座に `update_glossary(glossary_path="./glossary.json", entries={...})` を実行して保存する。
   - ユーザーが「一般用語のままでOK」と答えた語は `ignored_terms` として扱う。
3. すでに全語が既知または定義済みであれば、そのまま Step 2 へ進む。

### Step 2：構造の静的解析（Lint）
- AI が抽出した `parent` と `items` を軸に `lint_slide` を実行する（複数階層の Markdown 構成をまとめて見る場合は `lint_outline` を併用）。
- 返却された `status`（`PASS` / `WARN` / `FAIL`）と `warnings` を確認する。

### Step 3：警告コード別の対処 ＆ `evaluate_rewrites` による数値検証
各警告コードへの具体的なアクションは `references/playbook.md` に従うこと。要約：

| 警告コード | 深刻度 | 基本アクション |
|---|---|---|
| `CONTAINMENT_CONFLICT` | error | 子要素を親候補の下位階層へ移動する案、または別軸へリライトする案を作成し、リライトなら `evaluate_rewrites` で検証 |
| `OVERLAP_CONFIRMATION` | question | 勝手に統合せず、ユーザーに「並列の別論点として残すか / 1つに束ねるか」を確認 |
| `DEPTH_TOO_CONCRETE` | error | 中央値 AU に揃うよう 3〜5 個の言い換え候補を作り、`evaluate_rewrites` で採点して上位案を提案 |
| `DEPTH_TOO_ABSTRACT` | error | 「具体化・分解して `evaluate_rewrites` で採点」と併せて、「別スライド（上位の柱）へ逃がす」「親を 1 段具体化する」選択肢を提示 |
| `GRANULARITY_WIDE_SPREAD` | warning | `clustering` の推奨 $k$ をベースに 2 階層化案を作成。`needs_new_umbrella_heading == true` のグループには新しい上位見出しを命名し、`evaluate_rewrites` で検証 |

### Step 4：再 Lint ＆ ユーザー提示
1. 修正した構成（特に 2 階層化した場合は第 1 階層＝親どうし・第 2 階層＝各グループの子どうしの両方）に対して、再度 `lint_slide`（または `lint_outline`）を実行する。
2. 全親ノードが `PASS`（またはユーザー合意済みの `WARN`）になったら、変更前後のメトリクス（`spread_off_au` や警告数の変化）を簡潔に添えてユーザーへ提案する。
3. `./slide-work/03_briefs/slide_XX.json` が存在する場合は、最新の `lint_slide` 結果を `l1_result` フィールドへ保存する（3 階の `suggest_slide_topology` が AU ラダー自動ブーストに利用する）。
4. ユーザーが視覚的な確認を望む場合、または項目数が多く構造変化が大きい場合は、`export_visual_map` で HTML を書き出してパスを案内する。
5. Blueprint AST / Layout IR 設計へ進む場合は **`slide-blueprint-designer`** へ引き継ぐ。

## 補助ツール（大域・情報寄与・MECE・比較表）

必要に応じて以下の無次元・決定論的ツール（`OK` / `REVIEW` / `WARN`）を併用する。

- **`rank_information_contribution`**：文字量削減時に「削っても意味情報が落ちにくい項目」を Facility Location 相対寄与比でランキングし、対称な重複ペアは `duplicate_pairs` として人間へ選択を委ねる。
- **`audit_mece_coverage`**：再正規化しない中心化 Gram 行列の有効ランク比（ME：言い換え水増し）と、参照観点 `ref_aspects` に対する被覆ギャップ比（CE：抜け漏れ Top-k 観点）を監査する。
- **`lint_deck_flow`**：スライド全体の主張列に対し、飛躍比（`jump_ratio_q25`）・局所迂回比（`local_detours`）・頁横断重複・逆戻り（2層排他）・蛇行度を診断する。
- **`lint_matrix_axes`**：3 階 `Matrix` を組む前に、重複列軸・重複列除去後 Two-Way ANOVA ズレセル・列内 1 AU 粒度ブレを事前検査する。
- **`audit_deck_numbers`（0 秒起動・厳密有理数 `Fraction`）**：エージェントが文脈付きで抽出した `metric_ledger`（`entity`, `metric`, `period`, `value`, `unit`）・`charts`・`matrices`・`breakdowns`・`formulas` に対し、単位換算（`万円`/`億円`、`年`/`ヶ月` 等）・異次元混在・構成比 100% / 合計行・回収期間/増減率/ROI を厳密検算する（許容誤差は全引数で `0.0` まで調整可）。
