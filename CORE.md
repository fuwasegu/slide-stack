# CORE.md — `slide-stack` 数理モデル・アルゴリズム・制約仕様

本ドキュメントは、`slide-stack` の 3 層 MCP サーバー（`mcp/slide_logic_mcp.py` および `mcp/slide_logic/`）を構成する数理モデル、キャリブレーション手法、形式論証理論、および空間制約ソルバー（Blueprint AST / Layout IR）の技術仕様書である。

---

## 目次

1. [設計哲学：Neuro-Symbolic Hybrid と 3 層独立 Lazy Load](#1-設計哲学neuro-symbolic-hybrid-と-3-層独立-lazy-load)
2. [1階（横の整合性）：埋め込み幾何学とモデル非依存座標系](#2-1階横の整合性埋め込み幾何学とモデル非依存座標系)
3. [2階（縦の論証構造）：QBAF / DF-QuAD と反事実欠損逆算](#3-2階縦の論証構造qbaf--df-quad-と反事実欠損逆算)
4. [関係センサー設計：1-Token Logit 抽出と Prior Mean-Centering](#4-関係センサー設計1-token-logit-抽出と-prior-mean-centering)
5. [3階（Blueprint AST ＆ 空間制約ソルバー）：Layout IR & Deck Optimization](#5-3階blueprint-ast--空間制約ソルバーlayout-ir--deck-optimization)
6. [参考文献（References）](#6-参考文献references)

---

## 1. 設計哲学：Neuro-Symbolic Hybrid と 3 層独立 Lazy Load

### 1.1 LLM 単独生成の構造的リスク

企画メモや箇条書きを LLM に直接渡してスライドを生成すると、以下の 2 つの系統的破綻が起きやすい。

1. **強引な整合化・捏造（Coherence-at-all-costs）**：手持ち根拠の欠落や未処理の反証が存在しても、ある材料だけで説得力のあるスライドを組み立ててしまい、「何をどれだけ補うべきか」の逆算が行われない。
2. **概念階層の崩壊（Granularity & Containment Collapse）**：抽象度の異なる項目や包含関係にある項目が、計量的な不変条件なしで並列箇条書きとして混在する。

### 1.2 責務分離アーキテクチャ

`slide-stack` は **意味抽出・言い換え・対話・最終描画** をエージェント LLM と人間に委ね、**計量・グラフ伝播・欠損逆算・レイアウト制約・空間設計（Blueprint AST / Layout IR）** をローカルの決定論的 MCP サーバーへ分離する。

```text
[メモ / 企画ドラフト]
        │
        ▼  (上流スキル: 発想 → 構成設計 → 1項目1命題・事実/仮説分離 → 用語同期)
┌──────────────────────────────────────────────────────────┐
│ Layer 2 (縦の論証): Harrier Pillar監査 × Qwen 1-Token Logit│
│   → DF-QuAD QBAF 伝播 → σ(C) 判定 ＆ 反事実欠損逆算 Δσ(C) │
│   → 不成立時は「データ補完」vs「主張トーンダウン」を数値比較 │
└──────────────────────────┬───────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────┐
│ Layer 1 (横の整合): Harrier 0.6B 幾何空間 (OFF × ON)      │
│   → 1 AU 抽象度段差・包含・重複・凝集クラスタリング監査    │
│   → evaluate_rewrites でリライト案・新見出しを採点         │
└──────────────────────────┬───────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────┐
│ Layer 3 (Blueprint AST & Layout IR / 0秒起動・ML非依存)   │
│   → レイアウト Prior × L1/L2 構造ブーストによる骨格推薦    │
│   → 10プリミティブ + 5 Overlay AST & 17規則 Linter        │
│   → 2-Pass Shrink-to-Fit + 4種自動修復                    │
│   → 検証済み Blueprint AST & 確定座標 Layout IR            │
│      （最終描画はホストエージェントへ委譲）                │
└──────────────────────────────────────────────────────────┘
```

### 1.3 固定しきい値ゼロ（Anchor-Calibrated Normalization）

生スコア（コサイン類似度・LLM ロジット等）に絶対的な固定しきい値を埋め込むと、モデルやドメインの変化に弱くなる。本サーバーは全計量箇所で **非重複の内部アンカー集合** による正規化を採用する。

| 対象計器 | 正規化方式 |
|---|---|
| 抽象度（Layer 1） | 汎用 16 対照ペアの平均ギャップを **1.00 AU** としてスケール化 |
| 未知語・多義語（Layer 1） | 30 語の基準母集団に対する **z-score 正規化** |
| 論証エッジ極性（Layer 2） | 4 クラス均等 20 例（5×4）アンカーによる **Prior Mean-Centering** |

### 1.4 3 層独立 Lazy Load

| 層 | 初回呼出時のロード対象 | 特徴 |
|---|---|---|
| **Layer 3（10 ツール）** | なし | 純粋決定論的 Python＋JSON Prior のみで **0 秒起動**（最終描画はホストエージェントへ委譲） |
| **Layer 1（13 ツール）** | `Harrier 0.6B` のみ（`audit_deck_numbers` は 0 秒起動） | Layer 2 の LLM センサーをロードしない |
| **Layer 2（5 ツール）** | `Harrier 0.6B` ＋ `Qwen3.5-2B`（`solve_deck_argument` 既定・`find_minimal_argument_fix` は 0 秒起動） | `--no-llm-sensor` 指定時は LLM をロードしない。`solve_deck_argument` は `check_edge_semantics=True` 時のみ `Harrier 0.6B` をロード。`find_minimal_argument_fix` は符号付き到達可能性と極性単調性に基づく厳密 Branch-and-Bound で最小コスト修正集合（または `UNFIXABLE` / `STRUCTURALLY_BLOCKED`）を 0 秒で算出 |

---

## 2. 1階（横の整合性）：埋め込み幾何学とモデル非依存座標系

### 2.1 異方性除去（Mean-Centering）

事前学習済みテキスト埋め込み空間は、全ベクトルが狭い円錐領域に偏在する異方性（Anisotropy）を持つ（Ethayarajh, 2019; Mu & Viswanath, 2018）。参照アンカー集合 $\mathcal{R}$ の重心 $\mu = \frac{1}{|\mathcal{R}|}\sum_{r \in \mathcal{R}} \mathbf{e}(r)$ を差し引いて再正規化することで、意味コントラストを回復する。

$$\tilde{\mathbf{v}} = \frac{\mathbf{v} - \mu}{\|\mathbf{v} - \mu\|_2}, \qquad \tilde{s}(x, y) = \tilde{\mathbf{v}}_x^\top \tilde{\mathbf{v}}_y$$

タスク目的に応じて、抽象度アンカー重心・16 領域アンカー重心・8 ビジネス背景重心の 3 種を使い分ける。

### 2.2 線形表現仮説に基づく抽象度軸と 1 AU

16 ドメインにわたる「上位抽象概念 $a_k$」と「同領域の具体タスク $c_k$」の対照アンカーペア $\mathcal{A} = \{(a_k, c_k)\}_{k=1}^{16}$ から、差分 $\mathbf{\Delta}_k = \mathbf{e}(c_k) - \mathbf{e}(a_k)$ の平均方向ベクトル $\mathbf{u}_{\text{abs}}$ と単位スケール **1 AU（Anchor Unit）** を定義する。

$$\mathbf{u}_{\text{abs}} = \frac{\sum_{k=1}^{16} \mathbf{\Delta}_k}{\left\|\sum_{k=1}^{16} \mathbf{\Delta}_k\right\|_2}, \qquad U_{\text{AU}} = \frac{1}{16}\sum_{k=1}^{16} \mathbf{\Delta}_k^\top \mathbf{u}_{\text{abs}}$$

親テーマ $p$ に対する子要素 $x_i$ の相対抽象度深度は次式で与えられる（負寄り＝抽象的、正寄り＝具体的）。

$$\text{depth}_{\text{AU}}(x_i \mid p) = \frac{(\mathbf{e}(x_i) - \mathbf{e}(p))^\top \mathbf{u}_{\text{abs}}}{U_{\text{AU}}}$$

軸の汎化性は Leave-One-Out 交差検証（LOO-CV）で起動時に自動計測する。兄弟要素群に対しては中央値乖離 $\Delta_{\text{med}}(x_i)$ と全体幅 $\text{spread}_{\text{AU}}$ を算出し、段差（`DEPTH_TOO_CONCRETE` / `DEPTH_TOO_ABSTRACT`）と混在（`GRANULARITY_WIDE_SPREAD`）を診断する。

### 2.3 Glossary OFF × ON ハイブリッド設計

用語集（`glossary.json`）から 1 行定義を展開すると類似度の解像度は上がるが、文長・情報量の増加により抽象度軸上で具体側へシフトする副作用が生じる。そこで以下の 2 表現を併用する。

- **抽象度計測（$\text{depth}_{\text{AU}}$）**：**Glossary OFF**（元ラベルそのまま）で計測し、説明文長バイアスを排除。
- **包含・重複・クラスタリング（$\tilde{s}_{\text{ON}}$）**：**Glossary ON**（定義展開文）の中心化コサイン類似度で計測し、固有語の包含関係を鮮明化。

近接ペアが検知された場合は、OFF 空間の抽象度差に応じて `CONTAINMENT_CONFLICT`（有向包含エラー）と `OVERLAP_CONFIRMATION`（人間確認クエスチョン）へ分岐する。

### 2.4 未知語・多義語の 2 軸自己診断

外部辞書なしで未知語と文脈多義語を分離するため、3 特徴量を 30 語母集団で z-score 正規化する。

1. **領域アンカー平坦度（Flatness）**：16 領域アンカーとの中心化類似度における Peak Contrast（$\max - \operatorname{median}$）の符号反転。
2. **プローブ文脈硬直度 / 可変度（Rigidity / Instability）**：4 種の汎用プローブ文フレームへ埋め込んだ際の平均ペアワイズ類似度とその補数。
   - 未知語（社内固有語・造語）：**高 Flatness × 高 Rigidity**（文脈を変えても表現が動かない）
   - 文脈多義語：**高 Flatness × 高 Instability**（文脈ごとに参照先が揺れ動く）
3. **トークン分割率（Fertility）**：サブワードトークン数 / 文字数（補助指標）。

### 2.5 直交補空間射影・SVD 展開・凝集型クラスタリング

親方向成分を除去した直交補空間 $\mathbf{v}_i^\perp$ に対し SVD 上位 2 主成分から角度（トピック方向）を求め、半径に OFF 空間の $\Delta_{\text{med}}$ を割り当てたポアンカレ風マップを生成する（`export_visual_map`）。また $\tilde{S}_{\text{ON}}$ 上の平均連結法（UPGMA）クラスタリングとシルエット係数最大化で推奨分割数 $k^*$ を提示し、既存項目だけでは上位見出しが成立しないクラスタへ `needs_new_umbrella_heading = true` を立てる。

### 2.6 大域・構造解析ツール群（無次元比・スケール不変設計）

単一親ノードの局所的粒度診断に加え、モデル間の埋め込み距離スケール差に影響されにくい無次元比（`OK` / `REVIEW` / `WARN`）による 4 つの決定論的ツールを備える。

1. **`rank_information_contribution`（情報寄与度 $\Delta I$）**：非負類似度 $S_{ij} = \max(0, \mathrm{sim}(v_i, v_j))$ 上の Facility Location 目的関数 $F(T) = \sum_m \max_{i \in T} S_{im}$ による Leave-One-Out 限界寄与 $\Delta F_i = 1 - \max_{j \neq i} S_{ij}$ を中央値で正規化（$\tilde{\Delta F}_i = \Delta F_i / \operatorname{median}(\Delta F)$）。対称な言い換えペアは `duplicate_pairs` として束ね、残す一方を人間・エージェントに委ねる。
2. **`audit_mece_coverage`（MECE 独立性・網羅性）**：
   - **ME（独立性）**：再正規化しない中心化共分散 Gram 行列 $\tilde{G} = \tilde{V}\tilde{V}^\top$ の固有値分布からエントロピー有効ランク比 $r_{\mathrm{eff}} / \max(k - 1, 1)$ を算出し、言い換え水増しによる分散崩壊を検知。
   - **CE（網羅性）**：参照観点集合 $Q$ に対する最小距離平均をスライド内項目間距離中央値で無次元化した被覆ギャップ比と、最も遠い欠落観点ランキングを返す。
3. **`lint_deck_flow`（Deck 全体軌跡）**：各頁主張ベクトル列に対し、$Q_{25}$ 基準の隣接飛躍比 `jump_ratio_q25`、局所迂回比 `(D[i-1,i] + D[i,i+1]) / (2 * D[i-1,i+1])`（異話題挿入の特定）、蛇行度（三角不等式により $\ge 1$）、および 2 層排他分割（Tier 1: 中心化類似度による頁横断重複 `RED` / Tier 2: 重複除外後の逆戻り `BT`）を算出する。
4. **`lint_matrix_axes`（比較表の構造整合性）**：列平均距離圧縮比で重複列軸を検知し、重複列を仮除外したうえで Two-Way ANOVA 二重中心化残差 $\varepsilon_{rc} = X_{rc} - \mu - \alpha_r - \beta_c$ のエネルギー集中比 $E_{rc} = \|\varepsilon_{rc}\|_2^2 / (\mathrm{SS}_{\mathrm{resid}} / RC')$（平均値 `1.0`）を算出する。併せて各列の 1 AU 抽象度幅で列内粒度ブレを検査する。
5. **`audit_deck_numbers`（厳密有理数・頁横断数値監査 / 0 秒起動）**：`fractions.Fraction` による単位換算（`JPY`/`USD`/`duration_month`/`work_hour`/`pct`/`pct_point`/`multiple`/個別カウント次元）を用い、①同一 `(entity, metric, period)` 間の数値矛盾、②異次元混在、③`Chart(stacked_bar)` 100% 検算・`Matrix` 合計行検算・`breakdowns` 検算、④ビジネス数式（`payback_months` / `reduction_pct` / `growth_pct` / `roi_pct`）を監査する。全許容誤差パラメータは `0.0`（厳密一致）まで調整可能。

---

## 3. 2階（縦の論証構造）：QBAF / DF-QuAD と反事実欠損逆算

### 3.1 Topicality ≠ Polarity

主張 $C$ とデータ $d$ の話題類似度が高くても、論理的極性が「支持（$+$）」か「反証（$-$）」かは埋め込み類似度だけでは分離できない。そのため、2 階では有向双極エッジと再反論（攻撃への攻撃）を扱う形式論証モデルを採用する。

### 3.2 定量的双極論証（QBAF）と DF-QuAD 意味論

スライド 1 枚の論証構造を有向非巡回グラフ（DAG）$\mathcal{G} = (V, E^+, E^-, \tau, w)$ としてモデル化する（Baroni et al., 2015; Rago et al., 2016）。基礎強度 $\tau$ は主張事前値 `0.50`、定量根拠（`quantitative`）`0.85`、定性事実（`qualitative`）`0.65`、未検証仮説（`hypothesis`）`0.30`、仮想欠損ノード（Ghost Attack）`0.70` とする。

各ノードの支持集約 $S(v)$ と攻撃集約 $A(v)$ は Noisy-OR 型乗算飽和で算出する。

$$S(v) = 1 - \prod_{u \in \text{Sup}(v)} \bigl(1 - w(u \to v)\,\sigma(u)\bigr), \qquad A(v) = 1 - \prod_{u \in \text{Att}(v)} \bigl(1 - w(u \to v)\,\sigma(u)\bigr)$$

最終論証強度 $\sigma(v)$ は DF-QuAD の連続更新式で計算する。

$$\sigma_{\text{raw}}(v) = \begin{cases} \tau(v) + \bigl(1 - \tau(v)\bigr)\bigl(S(v) - A(v)\bigr) & \text{if } S(v) \ge A(v) \\ \tau(v) - \tau(v)\bigl(A(v) - S(v)\bigr) & \text{if } S(v) < A(v) \end{cases}$$

### 3.3 認識論的確信度上限（Epistemic Grounding Ceiling）

未検証の仮説（$\tau = 0.30$）のみを多数並列に積んでも乗算飽和で合格閾値 `0.70` を突破するのを防ぐため、$S(C) \ge A(C)$ かつ実データ支持集合 $\text{Sup}_{\text{real}}(C) \neq \emptyset$ のときに上限制約を課す。

$$\sigma_{\text{ceil}}(C) = \tau(C) + \bigl(1 - \tau(C)\bigr)\max_{u \in \text{Sup}_{\text{real}}(C)} \tau(u), \qquad \sigma(C) = \min\bigl(\sigma_{\text{raw}}(C),\, \sigma_{\text{ceil}}(C)\bigr)$$

支持根拠がすべて仮説のみの場合、$\sigma(C) \le 0.50 + 0.50 \times 0.30 = 0.65 < 0.70$ で厳格に頭打ちとなる。

### 3.4 Walton スキーム・排他 Pillar 監査・Ghost Attack

意思決定・導入提案型（`scheme = "decision_proposal"`）では Walton（1996）の実践的推論スキームに基づき、4 論点スロット（必須 3 柱：`problem_urgency`, `solution_efficacy`, `feasibility_cost`／任意：`risk_mitigation`）を定義する。

各データのスロット割り当ては、LLM センサーとは独立した `Harrier 0.6B` による重心コントラスト強調プロトタイプ $\hat{\mathbf{p}}_k = \text{norm}(\tilde{\mathbf{p}}_k - 0.5\,\bar{\mathbf{p}})$ で判定する。必須柱に有効根拠（`support`、`rebuttal`、または反撃済み `attack`）が 0 件の場合、仮想攻撃ノード `GHOST_<pillar>`（$\tau=0.70, w=0.35$）を注入する。論理飛躍（`leap`）は必須柱を充足できない。

### 3.5 Toulmin モデル × 反事実感度 $\Delta\sigma(C)$

Toulmin（1958）の構造に対応づけて 4 種の欠損（`UNDEFEATED_ATTACK`, `MISSING_PILLAR`, `MISSING_WARRANT`, `WEAK_EVIDENCE`）を抽出し、標準介入 $\text{do}(\text{fix}_j)$ 時の回復幅 $\Delta\sigma(C \mid \text{fix}_j) = \sigma_{\text{do}(\text{fix}_j)}(C) - \sigma(C)$ の降順で優先順位付けする。

不成立（`FAIL`）時は `evaluate_argument_edits` により **ルート A（材料補完）** と **ルート B（主張のトーンダウン：例「一斉導入 → 検証 PoC」）** を同一エンジン上で数値比較する。

### 3.6 Deck 全体・多段 QBAF DAG ソルバー（`solve_deck_argument`）

単一スライド論証を超え、複数スライドの主張連鎖 $G = (V, E)$ を Kahn のトポロジカルソート順に評価する純粋決定論的エンジンである（`mcp/slide_logic/layer2_deck_argument.py`）。

1. **中心化双極伝播（Centered Bipolar Claim Transmission）**：生の $\sigma(u) < 0.50$ をそのまま `support` エッジへ流すと棄却前提が下流を押し上げる「ゾンビ押し上げ」が生じるため、中立事前値 `0.50` からの符号付き純強度 $\Delta(u) = 2\sigma(u) - 1 \in [-1, +1]$ を伝播する。
   - 空スライド（$\sigma = 0.50$）：$\Delta(u) = 0$（偽の確信度加算なし）。
   - `support` エッジ：$\Delta(u) \ge 0$ なら $w\Delta(u)$ を支持集合と推移根拠集合へ加え、$\Delta(u) < 0$（棄却前提）なら $w|\Delta(u)|$ を攻撃集合へ回す（根拠集合には入れない）。
   - `attack` エッジ：$\Delta(u) > 0$ のときのみ $w\Delta(u)$ を攻撃集合へ加える（棄却された反証スライドからの攻撃は `0` に消滅）。
2. **推移的葉根拠上限（Transitive Leaf-Ground Epistemic Ceiling）**：各ノードが支持元から引き継ぐ葉根拠値 $E_{\sup}(v) = \max_{u \in P_{\sup}^{\text{active}}(v)} E(u)$ により $\sigma(v) = \min(\sigma_{\text{raw}}(v),\, \tau_v + (1-\tau_v)E_{\sup}(v))$ を課す。これにより葉が仮説（$\tau = 0.30$）のみであれば、任意の深さ・ファンインの DAG でも $\sigma(S_{\text{final}}) \le 0.65 < 0.70$ を厳密に維持する（`EPISTEMIC_LAUNDERING` 防止）。
3. **構造パラドックス検知**：`CIRCULAR_ARGUMENT`（循環論法）、`DISCONNECTED_ARGUMENT`（到達不能な孤立スライド）、`SIGN_CONFLICT_PATH`（正負両パリティで結論へ届く極性矛盾）、`EPISTEMIC_LAUNDERING`。
4. **大域的反事実ボトルネック特定**：各スライドの未処理反証・仮説根拠群を修正して **DAG 全体を再伝播** し、`global_delta_sigma` 降順で本当に最終結論へ効くスライドを順位付けする。
5. **任意オプション：2 点アフィン較正済み誤配線監査（`check_edge_semantics=True`）**：外部固定クラスタ（同一トピック中央値 $\delta_{\text{same}}$ / 異トピック中央値 $\delta_{\text{cross}}$）で $\tilde{d} = (d - \delta_{\text{same}}) / (\delta_{\text{cross}} - \delta_{\text{same}})$ を算出し、正アフィン変換不変（モデル非依存）に無関係スライド間の誤配線候補を `OK` / `REVIEW` / `WARN` で検出する。

---

## 4. 関係センサー設計：1-Token Logit 抽出と Prior Mean-Centering

### 4.1 Zero-Generation 1-Token Logit 抽出

自己回帰生成を一切行わず、Non-Thinking 形式の 4 択プロンプトを 1 回 `forward()` に通し、最終トークン位置の対象語彙ロジット $\mathbf{z} = [z_{\text{A}}, z_{\text{B}}, z_{\text{C}}, z_{\text{D}}]^\top$（支持 / 反証 / 飛躍 / 無関係）および反撃判定の $m = z_{\text{Y}} - z_{\text{N}}$ を直接抽出する。これにより完全決定論的・高速・連続重み直結の判定を実現する。

### 4.2 Prior Mean-Centering

LLM の選択肢ラベル選好バイアス（Zhao et al., 2021）を除去するため、起動時に 4 クラス均等 20 例（5×4）の汎用アンカーを評価し、平均中心化残差 $\mathbf{b}_{\text{prior}}$ を差し引いた校正確率を算出する。

$$\mathbf{z}_i^{\text{cent}} = \mathbf{z}_i - \frac{1}{4}\sum_{k=1}^{4} z_{i,k}, \qquad \mathbf{p}_{\text{cal}}(C, d) = \operatorname{softmax}\!\Big(\mathbf{z}^{\text{cent}}(C, d) - \mathbf{b}_{\text{prior}}\Big)$$

### 4.3 処理順序の不変条件とハイブリッド監査ヒント

反撃ノードは主張よりも攻撃ノードに近接するため、必ず **Stage 1（Attack 確定）→ Stage 2（Rebuttal 先行探索）→ Stage 3（Support / Leap / Noise 確定）** の順序で処理する。

さらに小型センサーの文脈依存境界を補うため、PoC 主張上の反証に対する `AUDIT_POC_SCOPE` と、一般調査・統計引用に対する `AUDIT_GENERAL_STAT_WARRANT` を `audit_hints` として返す。`--no-llm-sensor` 軽量モードでは役割判定をエージェント側（`role_override`）へ委ね、MCP 側は独立 Pillar 監査＋DF-QuAD 厳密計算に徹する。

---

## 5. 3階（Blueprint AST ＆ 空間制約ソルバー）：Layout IR & Deck Optimization

3 階エンジン（`mcp/slide_logic/layer3_*.py`）は ML モデルに一切依存しない純粋決定論的コンパイラである。

### 5.1 エントロピー階層化レイアウト Prior と決定論的ブースト

`mcp/slide_logic/data/layout_priors.json` は 19 種の論理 ID ごとに正規化済みの骨格分布（`Split`, `Single`, `RepeatAxis`, `AxisTable`, `FramedBand`, `NonGrid`）、シャノンエントロピー $H = -\sum_k p_k \log_2 p_k$ による 3 階層（`direct` / `context_2_3` / `composite`）、推奨プリミティブ上位 3 件、結合子、結論配置、頁またぎ率を保持する。

`suggest_slide_topology` は Prior に次の決定論的ブーストを組み合わせる。

1. **2 階に `attack`＋`rebuttal`（または `contrast` / `derivation`）** → 左 `Matrix(eval_mark)` ＋ 導出三角 ＋ 右 `Card(recommendation)` ＋ `focus_frame` を第 1 候補にブースト。
2. **1 階に 3 段以上の AU ラダー（`spread_off_au >= 0.45`）** → `Hierarchy` ＋ 下段入れ子 `Matrix` を第 1 候補にブースト。
3. **`primary_logic == "sequence"`** → `Sequence(chevron)` 各スロット内に縦 `Split(vertical)`（上：要点・図解 / 下：タスク・成果物帯）を配置。
4. **未解消欠損の誠実な保持**：2 階が `verdict == "FAIL"` の場合、架空値を捏造せず `emphasis: "risk"` と `[TBD: ...]` を自動挿入する。

### 5.2 全 10 プリミティブ ＋ 5 Overlay とタイポグラフィ不変条件

- **10 プリミティブ**：`Split`, `Sequence`, `Hierarchy`, `Matrix`, `Cycle`, `Card`（`sections[]`・`footer_bar` 対応）, `TimelineGrid`, `Tree`, `Chart`（`bar` / `stacked_bar` / `line` / `scatter_2x2`）, `AssetSlot`
- **5 Overlay**：`focus_frame`, `return_arrow`, `side_arrow`, `callout`, `index_badge`
- **キャンバス・フォント不変条件**：
  - `1280 × 720 px`（PowerPoint `13.3333 × 7.5 in`, `1px = 0.75pt`, `PX_TO_IN = 1/96`）
  - タイトル **1 行厳守**（`20px Bold`）、リード文 **2 行厳守**（`13px SemiBold`）
  - ボディ領域（`top > 1.15 in`）の全テキストは **`8.8〜12.0 px`（`6.6〜9.0 pt`）厳守**
  - 色はセマンティック・トークン経由で解決し、`theme` / `theme_path` により差し替え可能。

### 5.3 タイル型マトリクス配置 ＆ 描画責務分離

`slide-stack` はスライドファイル（`.pptx` / `.svg` / `.html`）の描画を行わず、**論理・数値・空間制約を満たした Blueprint AST と確定座標 Layout IR** を出力するフロントエンドに専念する。最終描画はホストエージェント（Claude Code 等が社内テンプレートやネイティブ PowerPoint / Google Slides を直接操作）へ委譲する。`Matrix`・`TimelineGrid` の全見出し・データセル・結合セル（`colspan`/`rowspan`）・ガントバーは、ガター（列間 `4px`・行間 `4px`・見出し下 `6px`）を持つ **個別の非重複矩形領域** として Layout IR 上で座標確定され、セル内入れ子（`table_embedded`）はセル矩形の内側（padding `5px`）へ再帰配置される。

### 5.4 Shrink-to-Fit 2-Pass 空間ソルバー・17 規則 Linter・4 種自動修復

- **Pass 1（ボトムアップ計測）**：禁則処理（`）)。」、.,%％`）付きの日本語行折り返し、ピラミッド台形の有効幅、`Matrix` セル内子 AST の再帰寸法計測。
- **Pass 2（トップダウン配分 & Shrink-to-Fit 行高キャップ）**：
  `Matrix` の余剰高さを無制限に引き伸ばさず、各行高を次式でキャップする（既定 $h_{\max} = 68\text{px}$、入れ子 AST を持つ行は子高さ基準を許容）。
  $$h_i = \min\!\Big(h_i^{\text{req}} + \Delta,\; \max(1.45\,h_i^{\text{req}},\, 34\text{px}),\; h_{\max}\Big)$$
- **Linter 規則（17+ 規則）**：意味-視覚整合（`L3_TITLE_OVERFLOW`, `L3_LEAD_OVERFLOW`, `L3_PARALLEL_CHEVRON`, `L3_ORDER_WITHOUT_FLOW`, `L3_DERIVATION_FLAT_SPLIT`, `L3_SYMMETRIC_CONTRAST`, `L3_NO_EMPHASIS_ON_FOCUS`, `L3_UNDIRECTED_CYCLE`, `L3_REVERSE_FLOW`, `L3_COLOR_ROLE_COLLISION`, `L3_TOO_MANY_MAJOR_FIGS`, `L3_FONT_TOO_LARGE`, `L3_RING_ORG_CHART`, `L3_EXCESSIVE_NESTING`）、密度・構造（`L3_SPARSE_UNDERFILL`［占有率 `< 0.35`］, `L3_UNIFIED_CHART_SCALE`, `L3_COMPLEX_WITHOUT_CALLOUT`, `L3_BROKEN_OVERLAY_REF`, `L3_EMPTY_NESTED_SLOT`, `L3_OVERLAY_OCCLUSION`［交差率 `> 12%`］）。
- **4 種自動修復（`evaluate_layout_edits`）**：`rebalance_ratios` / `cross_slide_zoom_extract` / `cross_slide_focus_step` / `cross_slide_carry_over`。

### 5.5 Deck 視覚リズム監査 ＆ 単調打破探索（`lint_deck_visual_rhythm`）

純粋決定論（`mcp/slide_logic/layer3_deck_rhythm.py`、ML 依存ゼロ・`numpy` 非依存）で、デッキ全体の視覚的リズムを以下の 2 規則で監査する。

1. **`L3_DECK_TOPOLOGY_MONOTONY`**：各頁 `body` AST の構造シグネチャ（例：`Split(horizontal)[Card,Card,Card]`, `Matrix(eval_mark)`）について最大連続長 `max_run_length >= 3` を検知する。`suggest_repairs=True` 時は連続区間中央の頁に対し、`suggest_slide_topology` から候補を探索して **置換後 `max_run_length <= 2` かつ `lint_and_solve_slide` 非 `FAIL`** の最良代替骨格（`monotony_breaker`）を返す。
2. **`L3_DECK_EMPHASIS_OVERUSE`**：デッキ全体の意味強調比率 `accent_ratio >= 0.52` または `risk` 優勢スライドの連続長 `>= 3` を検知する。

※各スライドの占有率・本文フォント範囲は `per_slide_summary` に参考値として同梱するが、単一スライド制約（`L3_SPARSE_UNDERFILL` および `[8.8, 12.0] px` クランプ）との重複・交絡を避けるため合否判定規則には使用しない。

### 5.6 発表時間・枚数予算の最適スライド配分 DP（`allocate_deck_budget`）

ML 依存ゼロ・経験的閾値ゼロの純粋決定論（`mcp/slide_logic/layer3_deck_budget.py`）で、各スライドの価値 $v_i$・想定秒数 $t_i$・必須フラグ・DAG 前提依存（`requires_ids`）から、時間上限 $T_{\max}$・枚数上限 $K_{\max}$ の下での厳密最適解を算出する。

1. **必須 DAG 前提閉包（`mandatory_closure`）**：`mandatory=True` のスライドから `requires_ids` を BFS で辿り、必須集合 $M_{\text{req}}$ を確定する。$M_{\text{req}}$ のみで予算を超過する場合は **`INFEASIBLE`** を返す。
2. **厳密 2 次元 0-1 ナップサック DP**：残り予算に対して時間軸を GCD 圧縮した上で `dp[k][t]` を解き、全実行可能部分集合中の大域最適解を得る。
3. **最大剰余法（Largest-Remainder）時間配分**：採用スライドの発話秒数を整数秒で配分し、$\sum a_i = T_{\max}$ を厳密保存する。

### 5.7 WCAG 2.1 コントラスト・色覚多様性監査 ＆ 最小自動補正（`audit_deck_accessibility`）

純粋決定論（`mcp/slide_logic/layer3_accessibility.py`、標準ライブラリのみ・ML/`numpy` 非依存）で、テーマ配色および明示的 `(fg, bg)` ペアに対し以下の 4 規則を監査する。

1. **`A11Y_INVALID_HEX`**：不正な 16 進カラーコード（`#RGB` / `#RRGGBB` 以外）。
2. **`A11Y_TEXT_CONTRAST_FAIL`**：通常文字ペアが `aa_normal_ratio`（既定 `4.5`）未満。
3. **`A11Y_LARGE_OR_UI_CONTRAST_FAIL`**：UI 境界・全 `chart_series_*`・`is_large_text=True` ペアが `aa_large_ratio`（既定 `3.0`）未満。
4. **`A11Y_CVD_CONFLICT`**：意味対立ペア（`risk`/`recommendation`, `risk`/`primary`, `warn`/`recommendation`）および `chart_series_*` ペアの P/D/T 型色覚シミュレーション（既定 `vienot_lms_lab`、`machado_lab` 選択可）が `cvd_min_delta_e`（既定 `10.0`）未満。

コントラスト違反時は幾何学的等コントラスト点 $L^* = \sqrt{1.05 \times 0.05} - 0.05 \approx 0.1791$ を基準に色相保存の二分探索＋8-bit 量子化ガードで最小補正色を提示する（`max(CR(0, L), CR(1, L)) < target` の場合は誠実に `fixable=False` を返す）。

### 5.8 出荷前リリースゲート・参照整合監査（`audit_deck_integrity`）

純粋決定論（`mcp/slide_logic/layer3_integrity.py`、標準ライブラリのみ・ML/`numpy` 非依存）で、公開直前の静的リリースゲートとして以下 6 規則を一括監査する。

1. **`INT_DUPLICATE_SLIDE_ID`**：`slide_id` の空白・`None`・重複。
2. **`INT_UNRESOLVED_PLACEHOLDER`**：言語境界付きアンカーパターン（`[TBD: ...]`・独立 `TBD`/`FIXME`/`XXX`/`TODO`・`未定`・`要確認`・`仮値`・`20XX年`/`XX万円`/`XX%`・`??%`/`???`・`Lorem ipsum`）。通常語（`未定義`・`未定着`・`重要確認`・`TODOリスト管理機能`・`XXXL` 等）には誤検知しない。
3. **`INT_BROKEN_REFERENCE`**：空白・`None`・自己参照・存在しない `slide_id` を指す `references[]`。
4. **`INT_ORPHAN_APPENDIX`**：循環対応 BFS により `role == "main"` から到達不能な `role == "appendix"` スライド。
5. **`INT_MISSING_DATA_PROVENANCE`**：全再帰 AST 上の `Chart` 単位/出典欠落（`[""]`・空白のみ・仮値出典を厳密に欠落扱い）、任意の `Matrix` 出典欠落（`require_matrix_source=True`）、`AssetSlot` 未設定。
6. **`INT_UNDEFINED_GLOSSARY_TERM`**：明示的 `terms_used[]` の `glossary`（`list`/`dict`/`aliases`/NFKC/全角空白対応）未登録語。

### 5.9 論理構造 Mermaid 図解 ＆ 平易要約（`export_logic_mermaid`）

純粋決定論（`mcp/slide_logic/layer3_mermaid.py`、標準ライブラリのみ・ML/`numpy` 非依存）で、メモ・構成・各層の検証結果を **構文安全な Mermaid `flowchart TD|LR`** と **内部専門用語を含まない「つまり何？」要約（`tldr`）** へ変換する。5 モード（`argument` / `deck` / `hierarchy` / `flow` / `story`）＋自動判定（`auto`）に対応し、全ノード/サブグラフ ID の ASCII 化・Mermaid 予約語（16 語）回避・一意割当および全ラベルの二重引用符・HTML タグ・改行エスケープを厳密に行う。

### 5.10 対話的ストーリー骨格監査 ＆ 有限回収束質問キュー（`audit_story_skeleton`）

純粋決定論（`mcp/slide_logic/layer3_story.py`、標準ライブラリのみ・ML/`numpy` 非依存）で、曖昧な主題・ゴール・断片情報・聞き手の懸念から上流ストーリー構築を数理的に誘導する。6 種の組み込みストーリー型（および非巡回 `custom_beats` DAG）に対し、①厳密有理数 `Fraction` の適合度 F1 ランキング、②4 段階認識論ラティス（`EMPTY < HYPOTHESIS_ONLY < GROUNDED_QUAL < GROUNDED_QUANT`、`max` join で単調）、③前提空欄のまま先が埋まった論理の飛び（`STORY_UNSUPPORTED_LEAP`）、④リアプノフ不足ポテンシャル `deficit_total`（各回答で厳密減少 ⇒ 有限回で `READY` 到達）、⑤下流の飛びを塞ぐ上流優先の質問キュー（`next_questions`）を算出する。

### 5.11 言語化密度 Linter ＆ タイトル↔ボディ接地監査（`lint_verbalization` / `audit_title_body_grounding`）

- **`lint_verbalization`**（Layer 3・0 秒起動・標準ライブラリのみ）：①ラベル止め見出し（`VERB_TOPIC_ONLY_HEADING`、カレンダー接頭辞を除外）、②アンカー不在の曖昧語/変化語（`VERB_UNANCHORED_MODIFIER`）・期限/完了定義を欠く逃げ動詞（`VERB_NON_COMMITTAL_ACTION`）、③呼び出し側指定のスロット被覆（決め打ちゼロ、`required_slots` / `filled_slots` 指定時またはオプトイン `role_preset` 時のみ作動）を検査する。
- **`audit_title_body_grounding`**（Layer 1・`Harrier 0.6B`）：平均中心化ボディ項目群の張る部分空間（SVD 正規直交基底）へタイトルを射影し、モデル間でスケール安定な直交残差 `subspace_resid ∈ [0, 1]`（ピタゴラス恒等式 $\|p\|^2 + \|r\|^2 = 1$）と抽象度差 `au_gap_au` を `OK` / `REVIEW` / `WARN` ヒントとして返す。

---

## 6. 参考文献（References）

1. **Rago, A., Toni, F., Aurisicchio, M., & Baroni, P. (2016).** *Discontinuity-Free Decision Support with Quantitative Argumentation Debates.* KR 2016, pp. 63–73.
2. **Baroni, P., Romano, M., Toni, F., Aurisicchio, M., & Bertanza, G. (2015).** *Automatic Evaluation of Design Alternatives with Quantitative Argumentation.* Argument & Computation, 6(1), 24–49.
3. **Toulmin, S. E. (1958).** *The Uses of Argument.* Cambridge University Press.
4. **Walton, D. (1996).** *Argumentation Schemes for Presumptive Reasoning.* Lawrence Erlbaum Associates.
5. **Ethayarajh, K. (2019).** *How Contextual are Contextualized Word Representations? Comparing the Geometry of BERT, ELMo, and GPT-2 Embeddings.* EMNLP-IJCNLP 2019, pp. 55–65.
6. **Mu, J., & Viswanath, P. (2018).** *All-but-the-Top: Simple and Effective Postprocessing for Word Representations.* ICLR 2018.
7. **Zhao, Z., Wallace, E., Feng, S., Klein, D., & Singh, S. (2021).** *Calibrate Before Use: Improving Few-Shot Performance of Language Models.* ICML 2021.
