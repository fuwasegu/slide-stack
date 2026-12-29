# 論証検証・欠損調査・最小修正マニュアル

> 既定では `σ(C)` / `DF-QuAD` / `Δσ(C)` 等の内部語を出さず、「説得力 64/100（目安 70）」「一番効く補強ポイント」のように業務言語で伝える（数理詳細を求められたときだけ開示）。

## 1. 入力の切り出し（パーサーは AI 任せ）

自由形式メモ・議事録・提案書ドラフトから AI が文脈を読んで以下を切り出す：
- `claim`：言い切りたい結論（1 文）
- `items`：**1 項目 1 命題**へ分解（課題＋コスト＋効果が混ざっていたら分割）し、誠実に `evidence_type` を付与する：
  - `quantitative`（`τ = 0.85`）：実測値・金額・工数・割合・件数・導入実績・根拠ある試算
  - `qualitative`（`τ = 0.65`）：確認済みの運用事実・審査/承認状況・構造制約・法規状況
  - `hypothesis`（`τ = 0.30`）：「〜はず」「〜見込み」・`[hypothesis]` 付き未検証推測
- `scheme`：意思決定・導入提案型なら `"decision_proposal"`（必須 3 柱：現状課題・施策有効性・コスト実現性を独立監査）、それ以外なら `"none"`。

伴走モード時の任意保存形式：`./slide-work/03_briefs/slide_XX.json`（`slide_id`, `claim`, `scheme`, `primary_logic`, `page_role`, `items[]`, `l2_result`, `l1_result`）。

---

## 2. 内部メトリクスの読み方（翻訳表）

- **`sigma_claim`（`[0, 1]`）**：中立 `0.50`、合格目安 `0.70` 以上かつ致命的欠損 0 件 → ユーザーには **「説得力 XX/100（目安 70）」** と表現。
- **仮説上限**：未検証仮説（`τ = 0.30`）だけ並べても `0.65`（65/100）で頭打ち。
- **`delta_sigma`（`Δσ(C)`）**：その穴を確かなファクトで埋めたときに回復する説得力の伸び幅（優先度付けの根拠）。

---

## 3. 単一スライドの検証・2 ルート比較・欠損調査

1. 未知語・多義語がありそうなら先に **`scan_unknown_terms`** を実行し、必要なら 1 行定義を確認して **`update_glossary`** で保存。
2. **`solve_argument(claim=..., items=..., scheme=...)`** を実行。
   - `--no-llm-sensor` 軽量モード時は、AI が各 item に `role_override`（`support` / `attack` / `rebuttal` / `leap` / `noise`）と反撃時の `rebuts_override` を明示する。
3. **`audit_hints` を必ず精査**：
   - `AUDIT_POC_SCOPE`：「小規模 PoC・検証」が主張のとき、未解決懸念が「PoC で検証する前提課題（`support`）」か「着手自体を止めるブロッカー（`attack`）」か確認し、必要なら `role_override` で再計算。
   - `AUDIT_GENERAL_STAT_WARRANT`：一般調査・統計が具体施策との因果を本当に繋ぐか確認し、飛躍していれば `role_override="leap"` で再計算。
4. `verdict == "FAIL"` の場合、**架空値を捏造せず** 欠損（優先度順）ごとに 2 ルートを作って **`evaluate_argument_edits`** で必ず実測比較する：
   - **ルート A（材料補完）**：欠損コード別に対策・ファクトを追加
     - `UNDEFEATED_ATTACK`：反証を打ち消す試算・緩和策を追加
     - `MISSING_PILLAR`：抜けた必須柱（現状課題・施策有効性・コスト実現性）のファクト追加
     - `MISSING_WARRANT`：事実と施策を繋ぐ中間前提（なぜ効くか）の補完
     - `WEAK_EVIDENCE`：仮説を定量データ・実績へ差し替え
   - **ルート B（主張を弱める）**：手元の材料だけで誠実に言い切れる範囲へトーンダウン（例：全社一斉導入 → 検証 PoC）。
5. **欠損駆動の狙い撃ち調査**：`delta_sigma` が最大の `critical` 欠損 1〜3 件だけに絞って社内資料・ヒアリング・Web 検索で裏付けを探し、出典付きで **`evaluate_argument_edits`** に再投入する。見つからない場合は「未取得・要社内確認」と正直に報告する。
6. 視覚確認が欲しいときは **`export_argument_map`**（HTML）または **`export_logic_mermaid(data=..., mode="argument")`**（0 秒起動・チャット内 Mermaid 図＋平易な「つまり何？」要約）で出力する。

※ 反撃済みの攻撃ノードは `UNDEFEATED_ATTACK` にならず、全体が閾値未満のときのみ `PARTIALLY_MITIGATED_ATTACK`（`info`）として表示される。

---

## 4. 複数スライドの論証連鎖 ＆ 最短修正ルート（0 秒起動）

1. **`solve_deck_argument(slides=..., edges=..., target_slide_id=..., check_edge_semantics=...)`**（既定は 0 秒・ML 不要）：
   - 構造パラドックス検知：`CIRCULAR_ARGUMENT`（循環論法）、`DISCONNECTED_ARGUMENT`（結論に届かない孤立頁）、`SIGN_CONFLICT_PATH`（正負経路の極性矛盾）、`EPISTEMIC_LAUNDERING`（多段仮説ロンダリング防止：仮説のみなら任意段数でも `σ ≤ 0.65 < 0.70`）。
   - 中心化双極伝播（`Δ = 2σ - 1`）により棄却前提の押し上げを防ぎ、最終結論に一番効く大域ボトルネック（`global_delta_sigma`）を特定。
   - 無関係スライド間の誤配線も調べたいときだけ `check_edge_semantics=True`（1 階埋め込みのみロード）。
2. `FAIL` 時は **`find_minimal_argument_fix`**（0 秒・厳密 Branch-and-Bound）を実行：
   - `OPTIMAL`：最小コスト・最小手数で合格水準へ届く修正組み合わせを提示。
   - `STRUCTURALLY_BLOCKED`：循環や極性矛盾など構造の問題を先に解消すべきと伝える。
   - `UNFIXABLE`：全修正でも届かない／予算不足を厳密証明で伝え、主張トーンダウンへ切り替える。

## 5. アンチパターン
- ある材料だけで無理やり合格にしようと架空数値や都合のよい前提を書かない。
- 未検証仮説を `quantitative` と偽らない。
- `evaluate_argument_edits` を通さずに「こう直せば通る」と言わない。
- `audit_hints` を無視しない。
