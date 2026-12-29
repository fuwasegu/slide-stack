# slide-stack

[![CI](https://github.com/fuwasegu/slide-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/fuwasegu/slide-stack/actions/workflows/ci.yml)

> **TDD for Slides** — 決定論的な 3 層数理エンジン（1階：Embedding 幾何学 Linter・大域構造監査・厳密数値整合性監査 ／ 2階：DF-QuAD 論証ソルバー・多段 DAG ソルバー・最小修正集合ソルバー ／ 3階：Blueprint AST・確定座標 Layout IR ソルバー・Deck 視覚リズム監査・最適配分 DP・WCAG 2.1/色覚多様性監査・出荷前リリースゲート）と **全 8 Agent Skills・全 24 MCP ツール** で、企画発想・構成設計・時間予算配分・論証検証・最小修正計画・欠損調査・粒度/MECE/流れ/数値整備・アクセシビリティ＆整合性ゲートから **検証済みスライド設計図（AST + Layout IR）** までを一気通貫で構築するオープンソースのツールキットです。PowerPoint / Google Slides / HTML 等への最終描画はホストエージェント（Claude Code 等）へ委譲します。

数理モデル・アルゴリズム・制約条件の詳細仕様は [CORE.md](CORE.md) を参照してください。

---

## 解決する課題

LLM に企画メモをそのまま渡してスライドを生成すると、次の 2 つの問題が起きがちです。

1. **強引な整合化・捏造**：手持ちの根拠が不十分だったり強い反証（予算超過・審査未了など）があっても、ある材料だけで説得力のあるスライドを組み上げてしまう。
2. **概念階層の混在**：抽象度の異なる項目（上位方針と個別作業）や包含関係にある項目を平然と並列箇条書きにしてしまう。

`slide-stack` は **「意味抽出・リライト・対話・最終描画」をエージェントと人間** に委ね、**「計量・グラフ伝播・欠損逆算・レイアウト制約・空間設計（Blueprint AST / Layout IR）」を決定論的 MCP サーバー** へ分離する Neuro-Symbolic Hybrid 構成でこの問題を解消します。

---

## アーキテクチャ（全 8 スキル・全 24 MCP ツール）

| 層 | スキル名 | 役割・主な出力 | 使用 MCP ツール |
|---|---|---|---|
| **上流 1** | `slide-ideation` | 目的/手段の分離・前提疑い・想定反論（全件 `[hypothesis]`）→ `./slide-work/01_ideation.md` | — |
| **上流 2** | `slide-outline-architect` | 6 種の組み立て型で主張連鎖 `C1→C2→C3`・頁メタ・時間/枚数配分を設計 → `./slide-work/02_outline.md` | `lint_outline`, `lint_deck_flow`, `allocate_deck_budget` |
| **上流 3** | `slide-evidence-framer` | 1 項目 1 命題・事実/仮説 `τ` 分離・用語集同期 → `./glossary.json`, `03_briefs/slide_XX.json` | `scan_unknown_terms`, `update_glossary` |
| **2階（縦の論証・多段 DAG・最小修正）** | `slide-argument-solver` | DF-QuAD 論証強度 `σ(C)`・欠損逆算 `Δσ(C)`・**多段 QBAF DAG（中心化双極伝播・ロンダリング防止・大域ボトルネック・任意エッジ誤配線監査）・厳密 Branch-and-Bound 最小修正集合** → `03_briefs/slide_XX.json` | `solve_argument`, `evaluate_argument_edits`, `export_argument_map`, `solve_deck_argument`, `find_minimal_argument_fix` |
| **調査** | `slide-gap-research` | `Δσ(C)` が最大の穴を狙い撃ち調査し DF-QuAD で即検証（捏造禁止） | `evaluate_argument_edits` |
| **1階（横の整合・大域構造・数値検算）** | `slide-logic-linter` | 1 AU 抽象度段差・包含・重複・未知語・情報寄与度 $\Delta I$・MECE・Deck 軌跡・比較表 ANOVA・**厳密有理数の頁横断数値/単位/数式監査** | `scan_unknown_terms`, `get_glossary`, `update_glossary`, `lint_slide`, `lint_outline`, `evaluate_rewrites`, `export_visual_map`, `rank_information_contribution`, `audit_mece_coverage`, `lint_deck_flow`, `lint_matrix_axes`, `audit_deck_numbers` |
| **3階（Blueprint AST・Layout IR・リズム・配分 DP・A11y・整合ゲート）** | `slide-blueprint-designer` | レイアウト Prior 推薦・10プリミティブ高密度 AST・17規則 Linter・**確定座標 Layout IR・Deck 視覚リズム監査＆単調打破探索・厳密 2D ナップサック配分 DP・WCAG 2.1＆色覚多様性監査/最小補正・出荷前リリースゲート**（描画はホストエージェントへ委譲）→ `04_ast/` | `suggest_slide_topology`, `lint_slide_layout`, `evaluate_layout_edits`, `lint_deck_visual_rhythm`, `allocate_deck_budget`, `audit_deck_accessibility`, `audit_deck_integrity` |
| **統合** | `slide-logic-workflow` | 現在地に応じた全 8 スキル自動ルーティング・フルコース実行 | 全 24 ツール連携 |

### 3 層独立 Lazy Load
- **3 階ツール（5種）＋ 2階 `solve_deck_argument`（既定）・`find_minimal_argument_fix` ＋ 1階 `audit_deck_numbers`**：純粋決定論的アルゴリズムのみ。ML モデルを一切ロードせず **0 秒起動**。
- **1 階ツール（11種）**：初回呼出時のみ `microsoft/harrier-oss-v1-0.6b` をロード（`solve_deck_argument(check_edge_semantics=True)` も 1 階埋め込みのみロード）。
- **2 階ツール（3種）**：初回呼出時のみ `Qwen/Qwen3.5-2B` をロード（`--no-llm-sensor` 指定時はロードしない）。

### 3 階 Blueprint AST / Layout IR の設計不変条件
- **フロントエンド／バックエンド分離**：`slide-stack` は論理・数値・空間制約を検証済みの **Blueprint AST + 確定座標 Layout IR** の出力に専念し、社内 PowerPoint テンプレート・Google Slides・HTML 等への描画は Claude Code 等のホストエージェントに任せます（`python-pptx` 依存なし）。
- **高密度タイポグラフィ & スカスカ防止**：`1280 × 720 px` 論理キャンバス上で、タイトル 1 行（20px Bold）、リード文 2 行（13px SemiBold）、本文・セル `8.8〜12.0 px`（`6.6〜9.0 pt`）を厳守。Shrink-to-Fit 行高キャップと `L3_SPARSE_UNDERFILL`（占有率 `< 35%` 警告）を搭載。

---

## インストール

前提：Python 3.11+ および [`uv`](https://docs.astral.sh/uv/) がインストールされていること。

### 1. スキルの配置（全 8 スキル）

#### 方法 A：`mise` の `[skills]` で導入・バージョン管理（推奨）

`mise >= 2026.12.10` の宣言的 `[skills]` 機能（experimental）に対応しています。全 8 スキルは `skills/<スキル名>/SKILL.md` 規約に沿って配置されているため、`path = "skills/*"` で一括導入できます。

```toml
# mise.toml（グローバルなら ~/.config/mise/config.toml）
[settings]
experimental = true

[settings.skills]
dirs = [".agents/skills", ".claude/skills"]
# グローバル利用時は global_dirs も指定
# global_dirs = [".agents/skills", ".claude/skills"]

[skills.slide-stack]
source = "github:fuwasegu/slide-stack"
path = "skills/*"
ref = "v0.7.0" # 公開から24時間以上経っていれば version = "0.7" も可
```

> **リリース直後（24時間以内）に `version = "0.7"` を使う場合**：`mise` の既定 `minimum_release_age` により最新リリースや `HEAD` が弾かれることがあります。`ref = "v0.7.0"` のようにタグを直接指定するか、`MISE_MINIMUM_RELEASE_AGE=0 mise install` / `MISE_MINIMUM_RELEASE_AGE=0 mise lock` を実行してください（`mise >= 2026.12.8` 必須）。

単体スキルのみ取り込む場合は `path` を省略できます：

```toml
[skills.slide-logic-linter]
source = "github:fuwasegu/slide-stack"
```

CLI から導入・同期・ロック固定する手順：

```bash
# 一括追加（または上記 mise.toml を記述）
mise skills add --all github:fuwasegu/slide-stack

mise install
mise skills sync          # グローバル設定なら --global を付与
mise lock                 # mise.lock でコミット SHA・ハッシュを固定
```

#### 方法 B：Agent Skills CLI（`npx skills`）

```bash
npx skills add fuwasegu/slide-stack
```

#### 方法 C：リポジトリを clone して配置

```bash
git clone https://github.com/fuwasegu/slide-stack.git
cd slide-stack

# グローバル (~/.claude/skills/) へ symlink 配置（推奨）
./install.sh

# 特定ディレクトリへコピー配置
./install.sh --target /path/to/skills --copy

# 超軽量モード（--no-llm-sensor）用の .mcp.json スニペットを出力
./install.sh --lightweight
```

### 2. MCP サーバーの登録（`git clone` 不要・`uvx` 直起動）

`mise [skills]` や `npx skills` は `SKILL.md` のみを同期するため、MCP サーバーは `uvx` 経由で直接起動できます（[mcp/mcp.full.example.json](mcp/mcp.full.example.json) / [mcp/mcp.lightweight.example.json](mcp/mcp.lightweight.example.json) 参照）。

```json
{
  "mcpServers": {
    "slide-stack": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/fuwasegu/slide-stack.git",
        "slide-stack-mcp",
        "--embed-model",
        "microsoft/harrier-oss-v1-0.6b",
        "--llm-model",
        "Qwen/Qwen3.5-2B"
      ]
    }
  }
}
```

> **超軽量モード**：`--llm-model` の代わりに `--no-llm-sensor` を指定すると、2B LLM を常駐させず `Harrier 0.6B` の独立 Pillar 監査と DF-QuAD 計算のみで稼働します（役割判定はエージェント側から `role_override` で渡します）。
>
> **ローカル clone から起動する場合**：`./install.sh` が出力する `uv run /ABSOLUTE/PATH/TO/slide-stack/mcp/slide_logic_mcp.py ...` のスニペットを `.mcp.json` に貼り付けてください。

---

## テスト・カバレッジ・CI

GitHub Actions（[.github/workflows/ci.yml](.github/workflows/ci.yml)）で push / PR のたびに以下を自動検証しています。

- **Python テスト ＆ カバレッジ**（Python 3.11 / 3.12）：`pytest` 98 件（単体・プロパティ・回帰・**8 業種 E2E シナリオテスト `tests/test_scenarios_e2e.py`**）を実行し、カバレッジ **96%**（CI ゲート：90% 以上）。`coverage.xml` を Artifact 保存し、Summary に表を出力。
- **AST ミューテーションテスト**：[scripts/mutation_test.py](scripts/mutation_test.py) が全 13 コアモジュールをシャドウディレクトリ上で変異させ（カナリア検証付き）、テストスイートの欠陥検出力を継続計測。
- **インストーラー検証**：`install.sh` により全 8 スキルが正しく配置されることを検証。
- **Lean 4 形式証明**：`cd formal && lake build` で全定理の型検査と `sorry` / カスタム `axiom` / `admit` ゼロを検証。

```bash
# オフライン自己テスト（全 24 ツール + 3 層独立 Lazy Load 検証）
uv run mcp/slide_logic_mcp.py --self-test --demo
uv run mcp/slide_logic_mcp.py --self-test --demo --no-llm-sensor

# pytest + カバレッジ計測（CI と同一コマンド）
uv run --python 3.11 --with pytest --with pytest-cov --with numpy --with 'mcp>=1.2.0,<2' \
  pytest --cov=mcp --cov-report=term-missing --cov-fail-under=90 -v tests/

# シャドウ AST ミューテーションテスト（全 13 モジュール）
uv run --python 3.11 --with pytest --with numpy --with 'mcp>=1.2.0,<2' \
  python scripts/mutation_test.py --max-per-module 25 --workers 4 --show-survivors 5
```

---

## 形式証明（Lean 4 / Mathlib なし・`sorry` ゼロ・計 445 定理）

`formal/` 配下に、3 層の中核となる数理不変条件を **純粋 Lean 4（`v4.37.1`・`Rat` 厳密有理数演算・Mathlib 非依存）** で形式証明しています。全 445 公開定理がエラー 0・警告 0・`sorry`/`axiom`/`admit` ゼロで型検査を通過しており、使用公理も Lean 標準公理 `[propext, Classical.choice, Quot.sound]` のみです。

| ファイル | 定理数 | 主な証明定理 |
|---|---|---|
| [formal/SlideStack/RatOrder.lean](formal/SlideStack/RatOrder.lean) | 71 | 厳密有理数 `Rat` の全順序・四則・平方非負・除算不等式、`ratMin`/`ratMax` 束法則、`sumRat` 結合性・順列不変性・点ごとの単調性 |
| [formal/SlideStack/DFQuAD.lean](formal/SlideStack/DFQuAD.lean) | 45 | **Noisy-OR**：`[0,1]` 有界性・ゼロ重み除去不変性・飽和・結合分解・**順列不変性**・**劣モジュラ性（限界効用逓減）**・ユニオンバウンド。<br>**DF-QuAD**：`[0,1]` 有界性・`S=A` 連続性・**支持/攻撃の双対性**・狭義単調性・**1-Lipschitz 安定性**。<br>**2-hop QBAF グラフ**：順列不変性・反事実修正の単調性（再反論追加／支持追加／攻撃除去／主張反転校正）・**任意リストに対する普遍的認識論的確信度上限（仮説のみ `τ≤3/10` では `≤ 13/20 < 7/10`）**・Ghost Attack 非増加 |
| [formal/SlideStack/DeckArgument.lean](formal/SlideStack/DeckArgument.lean) | 32 | **中心化双極伝播**：`[-1,1]` / `[0,1]` 有界性・空スライド中立性（`σ=1/2 ⇒ 0`）・支持/弱化の相互排他・**ゾンビ押し上げ不在（`σ<1/2 ⇒ support=0 ∧ attack>0 ∧ dfquadRaw<τ`）**・棄却反証スライドの攻撃消滅・`[0,1]` 全域単調性。<br>**任意深度 DAG**：`σ, E ∈ [0,1]`・活性支持不在時 `σ ≤ 1/2`・**普遍的抗ロンダリング上限（仮説のみ `τ≤3/10` では任意深度・分岐数で `σ ≤ 13/20 < 7/10`）**。<br>**2 点アフィン較正**：境界値・単調性・正アフィン変換不変性 |
| [formal/SlideStack/Layer1Geometry.lean](formal/SlideStack/Layer1Geometry.lean) | 40 | **任意次元 `ℚ^d` ベクトル空間**：内積の正定値性・**Cauchy-Schwarz 不等式**・コサイン類似度² `≤ 1`・**直交射影の直交性＆ピタゴラス分解**。<br>**1 AU 相対抽象度軸**：アンカー対の平行移動（異方性バイアス）不変性・スケール不変性・反射律・コサイクル加法性。<br>**統計・較正**：`n` ベクトル平均中心化の厳密ゼロ和・Silhouette 係数 `[-1, 1]` 有界性・4 クラス Logit Prior Mean-Centering（ゼロ和・冪等性・オフセット不変性・バイアス相殺） |
| [formal/SlideStack/Layer1Global.lean](formal/SlideStack/Layer1Global.lean) | 48 | **無次元比スケール不変性**：迂回比・ANOVA エネルギー比。<br>**Facility Location**：単調性・**劣モジュラ性（`flVal_submodular_subset`）**・完全複製時ゼロ利得・LOO 非負性。<br>**Gram & Covering Radius**：**半正定値性（`gram_matrix_psd`）**・項目追加での非増加。<br>**Two-Way ANOVA**：効果・残差の厳密ゼロ和・**平方和分解 `SST = SS_row + SS_col + SS_resid`**。<br>**離散軌跡**：三角不等式・**蛇行度 `≥ 1`**・単調路上等号・平行移動不変性。<br>**2 点アフィン較正（`affine2pt`）**：境界値 `0`/`1`・単調性・**全面重複（`d < lo`）の負域分離** |
| [formal/SlideStack/DeckNumbers.lean](formal/SlideStack/DeckNumbers.lean) | 28 | **単位換算準同型**：線形性・結合性・比率不変性・厳密恒等式（`1,200万円 = 0.12億円`, `1.5年 = 18ヶ月`）。<br>**内訳保存則**：単位換算下の `sumRat` 線形性・補数 100%。<br>**ビジネス数式**：`paybackMonths` / `reductionPct` / `roiPct` の単位不変性・原資回収恒等式・`[0,100]` 有界性・単調性。<br>**許容誤差関係**：反射律・対称律・単調性・`ε=0` 完全一致同値 |
| [formal/SlideStack/Layer3Layout.lean](formal/SlideStack/Layer3Layout.lean) | 52 | **タイポ＆矩形代数**：`clampBodyFontPx` `[6.6pt, 9.0pt]` 有界性＆冪等性、`clampRect` キャンバス `1280×720` 内包含＆冪等性、交差面積 `0` のモジュラ性。<br>**1D ストリップ＆2D タイル型マトリクス**：`layoutStrip1D` の厳密ガター分離、ヘッダ×本体分離、`colspan`/`rowspan` 結合セル間の**厳密非重複＆交差面積 `0`**、セル内埋め込み子ウィジェットの完全隔離。<br>**再帰的 AST 健全性**：任意深度の `LayoutTree`（`leaf`/`pad`/`splitH`/`splitV`）について全リーフがキャンバス内包含かつペアワイズ非重複・交差面積 `0`。<br>**配分・密度**：Water-filling 総和保存・最小値下限・重み単調性、Shrink-to-Fit 上限 `68px`・下限・総高非超過、占有率 `[0,1]` 有界性＆単調性 |
| [formal/SlideStack/DeckRhythm.lean](formal/SlideStack/DeckRhythm.lean) | 25 | **連続ランレングス＆単調打破**：`maxRunLen` の上下界・均一デッキ恒等式、3/4 頁連続の中央置換で **`< 3` へ厳密低下**する単調打破健全性。<br>**強調比率＆リスク連続**：`emphasisRatio` の `[0,1]` 有界性・単調性・非強調希釈、`riskStreak` 境界。<br>**フォント帯域バウンド**：`[8.8, 12.0] px` クランプ下での隣接頁フォント差上限 `≤ 3.2 px`・平行移動不変性 |
| [formal/SlideStack/DeckBudget.lean](formal/SlideStack/DeckBudget.lean) | 18 | **厳密 2D 0-1 ナップサック DP**：時間/枚数単調性・**大域最適性（`knapsackOpt_ge_any_feasible`）**・**構成的達成可能性（`knapsackOpt_achievable`）**・必須集合超過時の実行不能性。<br>**最大剰余法**：整数秒配分の**厳密予算総和保存（`largest_remainder_conserves_budget`）**・各要素の下限非減少 |
| [formal/SlideStack/DeckFixSearch.lean](formal/SlideStack/DeckFixSearch.lean) | 24 | **最小修正集合探索（Branch-and-Bound）**：正コスト部分集合の狭義コスト増、**極性単調性下の上界枝刈り健全性（`ub_prune_sound`・`budget_filtered_ub_prune_sound`）**、ルート実行不能完全性、**最小コスト達成可能性＆大域最適性（`minPassCost_achievable`・`minPassCost_le_any_passing`）**、**真部分集合最小性系（`minCost_implies_subset_minimal`）**、符号付き経路合成則・`bipolarDelta` 単調性 |
| [formal/SlideStack/DeckAccessibility.lean](formal/SlideStack/DeckAccessibility.lean) | 37 | **WCAG 2.1 相対輝度・コントラスト比**：重み和=1・`[0,1]` 有界性・単調性、`CR` 対称性・反射性・`[1,21]` 範囲・`CR(0,1)=21`、**AA `4.5:1` / 大文字 `3.0:1` 万能修復可能性定理（`wcag_aa_universal_fixable`）**、AAA `7:1` 不能反例（`wcag_aaa_midgray_unfixable`）、色相保存線形補間単調性 |
| [formal/SlideStack/DeckIntegrity.lean](formal/SlideStack/DeckIntegrity.lean) | 25 | **出荷前リリースゲート・参照整合閉包**：`PASS` ⇔ 全ブロッカー空（健全性・完全性）、重複 ID 検出と `List.Nodup` の同値性、BFS 到達可能性のステップ単調性・**辺追加単調性（`reachN_mono_edges`）**、孤立 Appendix 完全特徴付けと非回帰性 |

```bash
cd formal && lake build
```

---

## 使い方（プロンプト例）

サンプル入力は `examples/` 配下に同梱しています（`memo_argument_crm.md`, `memo_linter_inhouse.md`, `glossary.example.json`, `theme.example.json`）。

- **一気通貫（全 8 スキル）**
  > 「`examples/memo_argument_crm.md` から論証と粒度を検証したスライド設計図（AST / Layout IR）を作って。未解消リスクがあれば正直に `[TBD]` で残し、最後に PowerPoint へ仕上げて」
- **2 階のみ（論証・欠損逆算）**
  > 「この提案メモの主張が今の材料で通るか判定して。足りないデータと改善シナリオ（補完 vs トーンダウン）を数値で比較して」
- **1 階のみ（粒度・包含・重複）**
  > 「`examples/memo_linter_inhouse.md` の箇条書きの粒度を lint して、必要なら 2 階層に整理して」
- **3 階のみ（Blueprint AST・Layout IR 検証）**
  > 「この整理済みブリーフを高密度な比較マトリクス＋推奨カードの AST に組んで、`lint_slide_layout` で PASS する Layout IR を確定して」

---

## 共通中間データ契約（`./slide-work/`）

| パス | 生成元 → 消費先 | 役割 |
|---|---|---|
| `./glossary.json` | `slide-evidence-framer` / 1階 → 全スキル | プロジェクト用語集（`{"用語": "1行定義"}`） |
| `./slide-work/01_ideation.md` | `slide-ideation` → `slide-outline-architect` | 発想（5 セクション・全打ち手 `[hypothesis]`） |
| `./slide-work/02_outline.md` | `slide-outline-architect` → `slide-evidence-framer` | 構成設計（`lint_outline` 監査済み） |
| `./slide-work/03_briefs/slide_XX.json` | `slide-evidence-framer` ⇄ 2階 / 1階 / 調査 | 1項目1命題ブリーフ＋`l2_result`＋`l1_result` |
| `./slide-work/04_ast/slide_XX.diagram.json` | `slide-blueprint-designer` ⇄ 3階 MCP → ホストエージェント | 検証済み Compositional Slide AST ＋ 確定座標 `layout_ir`（`verdict != "FAIL"`） |

---

## ディレクトリ構成

```text
slide-stack/
├── README.md
├── CORE.md                              # 数理モデル・アルゴリズム・制約仕様
├── pyproject.toml                       # uvx 直起動用パッケージ定義（slide-stack-mcp）
├── LICENSE                              # MIT License
├── install.sh                           # 全 8 スキル配置 & .mcp.json スニペット出力
├── mcp/
│   ├── slide_logic_mcp.py               # FastMCP エントリポイント（全 24 ツール）
│   ├── mcp.full.example.json
│   ├── mcp.lightweight.example.json
│   └── slide_logic/
│       ├── __init__.py
│       ├── layer1_geometry.py           # 1階：1 AU 抽象度軸・Glossary OFF×ON・未知語スキャナー・大域監査
│       ├── layer1_numbers.py            # 1階：厳密有理数・単位換算・頁横断数値/数式監査（0秒起動）
│       ├── layer2_argument.py           # 2階：1-Token Logit・Pillar 監査・DF-QuAD・欠損逆算
│       ├── layer2_deck_argument.py      # 2階：多段 QBAF DAG（中心化双極伝播・推移的上限・大域ボトルネック）
│       ├── layer2_fix_search.py         # 2階：最小修正集合ソルバー（厳密 Branch-and-Bound・0秒起動）
│       ├── layer3_schema.py             # 3階：AST 型・タイポ定数・セマンティックテーマ
│       ├── layer3_priors.py             # 3階：レイアウト Prior ＆ トポロジー推薦
│       ├── layer3_linter.py             # 3階：17 規則 Linter（L3_SPARSE_UNDERFILL 含む）
│       ├── layer3_solver.py             # 3階：2-Pass Shrink-to-Fit Layout IR & 4 種自動修復
│       ├── layer3_deck_rhythm.py        # 3階：Deck 視覚リズム監査 & 単調打破探索
│       ├── layer3_deck_budget.py        # 3階：厳密 2D 0-1 ナップサック配分 DP（0秒起動）
│       └── data/layout_priors.json      # 正規化済みデフォルト・レイアウト Prior
├── scripts/
│   └── mutation_test.py                 # 全 13 モジュール対象シャドウ AST ミューテーションテスター
├── skills/                              # 全 8 Agent Skills
├── tests/                               # pytest スイート（単体・回帰・8業種E2Eシナリオ）
├── formal/                              # Lean 4 形式証明（10モジュール・計383定理）
├── .github/workflows/ci.yml             # GitHub Actions CI（Python 3.11/3.12 + Mutation + Lean 4）
└── examples/                            # 入力メモ・用語集・テーマのサンプル
```

---

## ライセンス

MIT License — 詳細は [LICENSE](LICENSE) を参照してください。
