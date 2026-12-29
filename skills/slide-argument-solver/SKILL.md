---
name: slide-argument-solver
description: >-
  スライドの「主張 C」と手持ちの自由形式データ群 D から、定量的双極論証フレームワーク（DF-QuAD）と
  独立 Pillar 監査（Harrier 0.6B）を用いて最適な論証構造（DAG）・論証強度 σ(C)・
  反事実感度 Δσ(C) 降順の欠損リスト（足りないデータ・未処理の反証・論理の飛躍・根拠の脆さ）を
  数理的に導出するスキル。ユーザーが提案書や意思決定スライドの論拠チェック、手持ちデータからの
  論理構造組み立て、足りないデータや前提の洗い出しを依頼したときに必ず使用する。
  単なる箇条書きの粒度・重複整理のみの場合は slide-logic-linter を使用する。
---

# Slide Argument Solver（2階：縦の論証構造ソルバー ＆ 欠損逆算）

このスキルは、LLM の「今ある材料だけでそれっぽいスライドを捏造する」癖を封印し、
決定論的な数理エンジン（`slide-stack` MCP の 2階ツール群：`solve_argument` / `evaluate_argument_edits` / `export_argument_map` / `solve_deck_argument` / `find_minimal_argument_fix`）と
人間との対話によって、**主張を支えきれる最適な論証構造**と**足りない材料の優先順位**を導き出すための操縦マニュアルである。

## 入力抽出の方針（パーサーは基本 AI 任せ）

入力書類の形式（`MEMO.md`、議事録、調査メモ、提案書ドラフト、表形式など）は固定せず、
**AI 自身が文脈を読んで**以下を切り出して `solve_argument` へ渡すこと：
- `claim`：このスライド・提案で言い切りたい結論（1 文）
- `items`：手持ちのファクト・データ・懸念・対策・仮説のリスト。各要素に `text` と `evidence_type` を付与する
  - `quantitative`（`τ = 0.85`）：実測値、金額、工数、割合、件数、導入実績、試算データ
  - `qualitative`（`τ = 0.65`）：確認済みの運用事実、審査・承認ステータス、構造的制約、法規状況
  - `hypothesis`（`τ = 0.30`）：「〜と考えられる」「〜はずだ」「〜見込みだ」等の未検証仮説・主観
- `scheme`：
  - 意思決定・導入提案型の主張 → `"decision_proposal"`（必須 3 柱：現状課題・施策有効性・コスト実現性を Harrier 0.6B が独立監査）
  - 現状報告・分析共有・原因整理など提案以外の主張 → `"none"`

## 絶対原則（5 箇条）

1. **未知語・多義語を推測で埋めない**
   まず `scan_unknown_terms(texts=..., glossary_path="./glossary.json")` を実行し、未定義語があればユーザーに 1 行定義を確認して `update_glossary` で保存する。
2. **手持ち材料だけで無理やり主張を通さない（誠実な欠損提示）**
   `solve_argument` が `FAIL` を返した場合、架空の数字や都合のいい前提を勝手に捏造しない。反事実感度 `Δσ(C)` が高い順に欠損を提示し、**① 材料を補う（データ収集）** か **② 主張をトーンダウンする（主張キャリブレーション）** かの 2 ルートを `evaluate_argument_edits` で実測比較してユーザーへ委ねる。
3. **小型センサー（2B）の境界 2 領域は必ずハイブリッド監査する**
   `solve_argument` の `audit_hints` を必ず確認する：
   - **`AUDIT_POC_SCOPE`**：主張が「事前検証・PoC・小規模試験」のとき、未解決リスクや未承認状態が「PoC で検証する対象（`support`）」なのか「PoC 着手自体を止めるブロッカー（`attack`）」なのかを精査し、必要ならユーザーに確認して `role_override` で再計算する。
   - **`AUDIT_GENERAL_STAT_WARRANT`**：一般調査・統計の引用が、主張する具体施策と目標の因果を本当に繋いでいるか（Warrant の有無）を監査し、飛躍していれば `role_override="leap"` で再計算する。
4. **修正案・主張調整案は必ず `evaluate_argument_edits` で数値検証してから提示する**
   感覚で「こう直せば通るはずです」と言わない。必ず DF-QuAD で再計算し、`verdict`・`sigma_claim`・`delta_sigma` の実測値を添えて提案する。
5. **最大 3 イテレーションで一度ユーザーに判断を返す**
   事実や意思決定に関わる分岐は最大 3 サイクル以内に必ず人間の判断へ委ねる。

---

## 標準ワークフロー（4 ステップ）

詳細な欠損コード別対処・質問テンプレートは [references/playbook.md](references/playbook.md) を参照すること。

### Step 1：未知語・多義語スキャン（共通入口）
1. 資料の全テキストを `scan_unknown_terms(texts=..., glossary_path="./glossary.json")` にかける。
2. `needs_human_clarification == true` なら、論証解析の前に 1 行定義をユーザーへ確認し、`update_glossary` で保存する。

### Step 2：論証構造の解析 ＆ ハイブリッド監査
1. 抽出した `claim`・`items`・`scheme` を `solve_argument` へ渡す。
   - ※ MCP サーバーが `--no-llm-sensor` 超軽量モードの場合は、AI が初期の `role_override` / `rebuts_override` を付与して渡す。
2. 返却された `audit_hints`（PoC スコープ / 一般統計の Warrant 飛躍）を精査し、補正が必要なら `role_override` を付けて `solve_argument` を再実行する。

### Step 3：欠損の優先度整理 ＆ 2 ルートのシミュレーション
`verdict == "FAIL"` の場合、`deficiencies`（`Δσ(C)` 降順）をもとに以下の 2 ルートのシナリオを作り、`evaluate_argument_edits` で一括採点する：
- **ルート A（材料補完）**：
  - `UNDEFEATED_ATTACK` への緩和策・試算追加
  - `MISSING_PILLAR` の不足柱（現状課題 / 有効性 / コスト実現性）へのファクト追加
  - `MISSING_WARRANT` の因果ブリッジ前提の補完
  - `WEAK_EVIDENCE` の仮説から定量データ・実績への差し替え
- **ルート B（主張キャリブレーション）**：
  - いま手元にある材料だけで誠実に言い切れる範囲へ主張をトーンダウンする案（例：全社一斉導入 → 検証 PoC 実施）

### Step 4：合意形成 ＆ 可視化マップ出力
1. ユーザーが選んだ方針（追加データの提供 or 主張のトーンダウン）を反映し、`solve_argument` で最終の `PASS`（または残存欠損の明確化）を確認する。
2. 結果を `./slide-work/03_briefs/slide_XX.json` の `l2_result` フィールドへ保存する。
3. 未解消の `critical` 欠損があり追加調査が必要な場合は **`slide-gap-research`** へ渡す。
4. 構造を視覚確認したい場合は `export_argument_map` で QBAF 論証構造 DAG の HTML を書き出してパスを案内する。
5. **論証が固まったスライド群の Deck 大域検証は `solve_deck_argument` を使う**
   複数スライドの主張連鎖 `S1 → S2 → S_final` を組んだら、`solve_deck_argument(slides=..., edges=..., target_slide_id=..., check_edge_semantics=...)`（既定は純粋決定論・0秒起動）で以下を必ず監査する：
   - 構造パラドックス：`CIRCULAR_ARGUMENT`（循環論法）、`DISCONNECTED_ARGUMENT`（孤立スライド）、`SIGN_CONFLICT_PATH`（正負経路の極性矛盾）、`EPISTEMIC_LAUNDERING`（多段仮説ロンダリング防止：仮説のみでは任意段数でも `σ ≤ 0.65 < 0.70`）
   - 中心化双極伝播（`Δ = 2σ - 1`）：棄却された前提スライドが下流を押し上げることを防ぎ、大域的反事実ボトルネック（`global_delta_sigma`）順に補強すべきスライドを特定する。
   - `check_edge_semantics=True` を指定すると、2 点アフィン較正済み距離（`edge_dist_2pt`）で無関係スライド間の誤配線も検出できる（Layer 1 埋め込みのみロード）。
   - `solve_deck_argument` が `FAIL` だった場合は、**`find_minimal_argument_fix`**（0 秒起動・厳密 Branch-and-Bound）を呼び出し、最小コスト・最小手数で `PASS` へ反転させる修正集合（`OPTIMAL`）を算出する。構造矛盾なら `STRUCTURALLY_BLOCKED`、全修正しても到達不能／予算不足なら `UNFIXABLE` を厳密に返すため、架空データを捏造せず主張キャリブレーションへ切り替えられる。
6. 論証が固まったスライドの箇条書き粒度をさらに整える場合は **`slide-logic-linter`** へ、最終的な Blueprint AST・Layout IR 設計へ進む場合は **`slide-blueprint-designer`** へ引き継ぐ。
