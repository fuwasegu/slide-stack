# slide-stack

[![CI](https://github.com/fuwasegu/slide-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/fuwasegu/slide-stack/actions/workflows/ci.yml)

> **スライド・提案書を「ごまかしゼロ・構造くっきり・数字ミスゼロ」に仕上げる、人間と AI の対話ツールキット。**
> 入口のスキルは **`slide-stack` の 1 本だけ**。裏側に決定論的な **28 個の MCP 検証ツール** と **Lean 4 形式証明（552 定理）** を備え、
> 決まった手順に従わなくても、**今困っていることだけを自然な言葉で投げるだけで動きます**。
>
> 最終的な PowerPoint / Google Slides / HTML 等への描画はホストエージェント（Claude Code 等）へ委譲し、
> `slide-stack` は論理・数値・構成・アクセシビリティ・設計図（AST + Layout IR）の保証に専念します。

---

## こう話しかけるだけで動きます（業務シーン別の一言例）

スキル名やコマンド、専門用語を覚える必要はありません。**途中段階や非定型なフローからでも、該当するチェックだけが裏で自由に組み合わされます。**

| やりたいこと | 話しかけ方の例 |
|---|---|
| **使い方がわからない** | 「`slide-stack` って何ができるの？どう話しかければいい？」 |
| **メモを「つまり何？」と図で整理** | 「このメモってつまり何？論点と弱点を Mermaid 図にして整理して」 |
| **断片から対話的にストーリー構築** | 「テーマと断片メモしかないから、穴あき図を見ながら質問してストーリーを組んで」 |
| **「言語化が足りない」箇所を検品** | 「先輩に出す前に、言い切り不足・曖昧語・逃げ動詞・タイトルと中身のズレを洗い出して」 |
| **1 枚の箇条書きだけ整えたい** | 「この箇条書きの粒度のバラつきとかぶりだけサクッと見て」 |
| **言い切れるか辛口チェック** | 「このメモの材料だけで『全社導入すべき』と言い切れる？足りない穴を教えて」 |
| **複数枚から時間内に削りたい** | 「15枚の資料を役員向け 5 分・6 枚に圧縮したい。削る優先度と弱点も一緒に教えて」 |
| **比較表と数字だけ検算したい** | 「この比較表の評価軸おかしくない？あとページをまたいだ数字と計算も全部チェックして」 |
| **議事録から意思決定の 1 枚だけ** | 「この議事録から決裁用の 1 枚を組み立てて。レイアウト設計図まで作って」 |
| **配色・見やすさチェック** | 「このテーマカラー、読みにくくない？赤緑色覚の人でも区別つくか見て」 |
| **提出前のうっかり事故防止** | 「提出前に `[TBD]` の消し忘れ・リンク切れ・迷子 Appendix・出典漏れがないかチェックして」 |
| **ゼロから腰を据えて伴走** | 「この企画メモから提案書一式を一緒に組み立てて（進捗もファイル保存して）」 |

- **単発・割り込み依頼はクイック既定**（勝手に `./slide-work/` フォルダを量産しません）。
- 複数頁を段階的に作るときだけ、任意の伴走モードで `./slide-work/` と `./glossary.json` に保存します。

---

## 今ツールが動いているかの見分け方

「裏でちゃんと検証器が動いたのか、素の AI が適当に答えているだけか」が分からない問題を防ぐため、
`slide-stack` スキルが発動した応答は必ず **冒頭 1 行アナウンス** と **末尾 STATUS ブロック** が付きます。

**冒頭（開始宣言）**
```text
[slide-stack] 論証の強さと数値整合をチェックします（モード：クイック）
```

**末尾（完了ステータス）**
```text
STATUS: CONCERNS
CHECKED: 論証の説得力チェック・頁横断の数字/単位検算
NEXT:
  1. 予算超過への反論データを一緒に調べる
  2. 主張を「まず小規模 PoC」へ弱めた場合と比較する
  3. 未確認箇所を [TBD] のまま残してレイアウト設計図へ進む
```

※ `σ(C)` や `1 AU`、`DF-QuAD` といった内部の数理用語は既定で平易な日本語（「説得力 64/100」「粒度のバラつき」など）に翻訳されます。数理詳細を知りたいときは「数値の詳細も見せて」と言えば展開されます。

---

## このツールで得られること（概要）

1. **企画・構成づくり**：目的と手段の分離、前提疑い、6 種の話の組み立て型、時間・枚数予算の最適配分（必須頁を保護）。
2. **説得力チェック＆最短修正**：仮説ばかりで通そうとするのを止め、足りない反論・根拠を優先順位つきで逆算。複数頁にまたがる循環・孤立・仮説ロンダリングと最短修正ルートも特定。
3. **箇条書き・MECE・比較表整備**：粒度の揃い、かぶり・包含、水増し・抜け漏れ、削り候補の順位付け、比較表の軸かぶり・ズレセル検出、社内用語のすり合わせ。
4. **数字・単位・計算ミス防止**：頁横断の食い違い、`万円`⇔`億円` 換算、構成比 100%、合計行、投資回収期間・ROI の厳密有理数検算。
5. **レイアウト設計図・配色・提出前検品**：17 規則レイアウト検査・自動修復・骨格単調さ監査、WCAG 2.1 コントラスト＆P/D/T 型色覚多様性チェックと最小補正、`[TBD]`・参照切れ・迷子 Appendix・出典/単位欠落・用語未登録の一括ゲート。

---

## 導入方法

### 1. スキルの配置（`skills/slide-stack` 1 本）

#### 方法 A：`mise` で宣言的に管理する（推奨）

`mise >= 2026.12.10` の宣言的 `[skills]` 機能に対応しています。`mise.toml` に以下を追記して `mise install` を実行します：

```toml
[skills.slide-stack]
repo = "https://github.com/fuwasegu/slide-stack.git"
ref = "v0.11.0" # 公開から24時間以上経っていれば version = "0.11" も可
path = "skills/slide-stack"
```

> **リリース直後（24時間以内）に `version = "0.11"` を使う場合**：`mise` の既定 `minimum_release_age` により最新リリースが弾かれることがあります。`ref = "v0.11.0"` のようにタグを直接指定するか、`MISE_MINIMUM_RELEASE_AGE=0 mise install` を実行してください（`mise >= 2026.12.8` 必須）。

#### 方法 B：`install.sh` を使う

```bash
git clone https://github.com/fuwasegu/slide-stack.git
cd slide-stack
./install.sh              # ~/.claude/skills/slide-stack へ symlink 配置（--project <DIR> / --copy 対応）
```

> 旧バージョン（`v0.7.0` 以前）の 8 スキル（`slide-ideation` 等）が残っている場合は、自動発火の競合を防ぐため削除して `slide-stack` 1 本だけにしてください。

### 2. MCP サーバーの登録（`.mcp.json`）

`./install.sh` 実行時に `.mcp.json` 用スニペットが表示されます（`--lightweight` を付けると 2B LLM を読まない超軽量モード）。

```json
{
  "mcpServers": {
    "slide-stack": {
      "command": "uv",
      "args": [
        "run",
        "/path/to/slide-stack/mcp/slide_logic_mcp.py",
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

### 3. （任意）`CLAUDE.md` 用ルーティング規則スニペット

プロジェクト側で自動発火をより安定させたい場合、ルート `CLAUDE.md` に次の 5 行を貼れます：

```markdown
## Slide & Proposal Work
- スライド・提案書・構成・箇条書き・比較表・論拠・数字検算・提出前チェックの依頼では `slide-stack` スキルを使う。
- 応答冒頭に `[slide-stack] ...`、末尾に `STATUS / CHECKED / NEXT` を必ず付ける。
- 単発依頼では `./slide-work/` を作らず、複数頁の伴走を望まれたときだけ保存する。
```

---

## 裏で動く 28 MCP ツール（3 層独立 Lazy Load）

重い ML モデルは本当に必要なツールを初回呼出した瞬間だけ遅延ロードされます。`*` 付き（**13 ツール**）は **ML モデル・`numpy`・`python-pptx` 一切不要の 0 秒起動** です。

| レイヤー | 初回ロード | ツール一覧 |
|---|---|---|
| **1 階（横の整合・大域構造・数値・接地）** | `Harrier 0.6B`（`audit_deck_numbers` は 0 秒） | `scan_unknown_terms`, `get_glossary`, `update_glossary`, `lint_slide`, `lint_outline`, `evaluate_rewrites`, `export_visual_map`, `rank_information_contribution`, `audit_mece_coverage`, `lint_deck_flow`, `lint_matrix_axes`, `audit_deck_numbers` `*`, `audit_title_body_grounding` |
| **2 階（縦の論証・多段 DAG・最小修正）** | `Harrier 0.6B` + `Qwen3.5-2B`（`--no-llm-sensor` 時は LLM なし／多段 DAG・最小修正は 0 秒） | `solve_argument`, `evaluate_argument_edits`, `export_argument_map`, `solve_deck_argument` `*`, `find_minimal_argument_fix` `*` |
| **3 階（設計図・視覚リズム・配分 DP・A11y・整合ゲート・Mermaid図解・ストーリー骨格・言語化）** | なし（全ツール 0 秒起動） | `suggest_slide_topology` `*`, `lint_slide_layout` `*`, `evaluate_layout_edits` `*`, `lint_deck_visual_rhythm` `*`, `allocate_deck_budget` `*`, `audit_deck_accessibility` `*`, `audit_deck_integrity` `*`, `export_logic_mermaid` `*`, `audit_story_skeleton` `*`, `lint_verbalization` `*` |

> 各ツールの数理定義・背景文献・実験デザインは [CORE.md](CORE.md) を参照してください。

---

## テスト・カバレッジ・ミューテーション CI

GitHub Actions（[`.github/workflows/ci.yml`](.github/workflows/ci.yml)）で以下を継続実行しています：

- **Python テスト ＆ カバレッジ**（Python 3.11 / 3.12）：`pytest` 単体・プロパティ・回帰・**13 業種・多ターン E2E シナリオテスト**・スキル構成整合テスト（CI ゲート：カバレッジ 90% 以上）。
- **AST ミューテーションテスト**：[scripts/mutation_test.py](scripts/mutation_test.py) が全 16 コアモジュールをシャドウディレクトリ上で変異させ（カナリア検証付き）、テストの欠陥検出力を継続計測（CI ゲート：`OVERALL >= 42.0%`, `CORE_MATH >= 50.0%`）。
- **インストーラー検証**：`install.sh` により統合スキル `slide-stack` が正しく配置されることを検証。
- **Lean 4 形式証明**：`lake build` による全証明の再検証と `sorry`/`axiom`/`admit` ゼロ検査。

```bash
# オフライン自己テスト（全 28 ツール + 3 層独立 Lazy Load 検証）
uv run --python 3.11 --with numpy --with 'mcp>=1.2.0,<2' \
  python mcp/slide_logic_mcp.py --self-test --demo

# 全テスト + カバレッジ計測
uv run --python 3.11 --with pytest --with pytest-cov --with numpy --with 'mcp>=1.2.0,<2' \
  pytest --cov=mcp --cov-report=term-missing --cov-fail-under=90 -v tests/

# シャドウ AST ミューテーションテスト（全 16 モジュール）
uv run --python 3.11 --with pytest --with numpy --with 'mcp>=1.2.0,<2' \
  python scripts/mutation_test.py --max-per-module 25 --workers 4 --min-score 42.0 --min-core-score 50.0
```

---

## 形式証明（Lean 4 / Mathlib なし・`sorry` ゼロ・計 552 定理）

`formal/` 配下に、3 層の中核となる数理不変条件を **純粋 Lean 4（`v4.37.1`・`Rat` 厳密有理数演算・Mathlib 非依存）** で形式証明しています。全 552 公開定理がエラー 0・警告 0・`sorry`/`axiom`/`admit` ゼロで型検査を通過しており、使用公理も Lean 標準公理 `[propext, Classical.choice, Quot.sound]` のみです。

| ファイル | 定理数 | 主な証明内容 |
|---|---:|---|
| [formal/SlideStack/RatOrder.lean](formal/SlideStack/RatOrder.lean) | 71 | 厳密有理数の順序・単位区間 `[0,1]` 閉性・リスト総和・符号付き距離・三角不等式基盤 |
| [formal/SlideStack/DFQuAD.lean](formal/SlideStack/DFQuAD.lean) | 45 | Noisy-OR の `[0,1]` 閉性・単調性・交換則・可換結合則、DF-QuAD 結合関数、**仮説のみの上限 `≤ 0.65 < 0.70`**、反撃減衰単調性 |
| [formal/SlideStack/DeckArgument.lean](formal/SlideStack/DeckArgument.lean) | 32 | 多段 QBAF DAG の中心化双極伝播・**推移的葉根拠上限（任意段数で仮説ロンダリング遮断）**・棄却前提の押し上げ防止 |
| [formal/SlideStack/DeckFixSearch.lean](formal/SlideStack/DeckFixSearch.lean) | 24 | 最小修正集合 Branch-and-Bound の上界枝刈り健全性・最小コスト達成可能性・大域最適性・真部分集合最小性・符号付き経路代数 |
| [formal/SlideStack/Layer1Geometry.lean](formal/SlideStack/Layer1Geometry.lean) | 40 | AU 抽象度尺度の平行移動・一様正スケール不変性、正則化 Gram 行列、Leave-One-Out 符号整合基盤 |
| [formal/SlideStack/Layer1Global.lean](formal/SlideStack/Layer1Global.lean) | 48 | Facility Location 劣モジュラ性・非負 LOO 寄与、Gram 半正定値性、二重中心化 ANOVA 直交分解、離散曲線蛇行度 `≥ 1`、2 点アフィン較正不変量 |
| [formal/SlideStack/DeckNumbers.lean](formal/SlideStack/DeckNumbers.lean) | 28 | 単位変換準同型性、構成比・合計保存則、投資回収期間・増減率・ROI 厳密有理数関係 |
| [formal/SlideStack/Layer3Layout.lean](formal/SlideStack/Layer3Layout.lean) | 52 | キャンバス境界不変条件、フォント `[8.8, 12.0] px` クランプ、占有率 `[0,1]`、ガター付き長方形タイル非重複性 |
| [formal/SlideStack/DeckRhythm.lean](formal/SlideStack/DeckRhythm.lean) | 25 | 連続ラン長境界、正規化エントロピー `[0,1]`、単調打破置換の健全性 |
| [formal/SlideStack/DeckBudget.lean](formal/SlideStack/DeckBudget.lean) | 18 | 厳密 2 次元 0-1 ナップサック DP の大域最適性・達成可能性・最大剰余法の総和保存 |
| [formal/SlideStack/DeckAccessibility.lean](formal/SlideStack/DeckAccessibility.lean) | 40 | WCAG 2.1 相対輝度・コントラスト比 `[1,21]`・対称性・**AA `4.5:1` / `3.0:1` 万能修復可能性定理**・AAA 不能反例・線形補間単調性・**複数背景 1 発補正の健全性** |
| [formal/SlideStack/DeckIntegrity.lean](formal/SlideStack/DeckIntegrity.lean) | 25 | `PASS` ⇔ 全ブロッカー空（健全性/完全性）、`List.Nodup` 重複ID同値性、BFS 到達可能性・辺追加単調性・孤立 Appendix 特徴付け |
| [formal/SlideStack/LogicMermaid.lean](formal/SlideStack/LogicMermaid.lean) | 44 | Mermaid ラベル無害化（`"`/`\n`/`<`/`>`/`#`/`;` 排除・長さ上界・非空保証）、予約 16 語排除・`List.Nodup` 一意ID割当、ノード/エッジ保存、TL;DR 非空性 |
| [formal/SlideStack/StorySkeleton.lean](formal/SlideStack/StorySkeleton.lean) | 36 | 4 段階認識論ラティス（可換/結合/冪等/単調性）、被覆保存、論理の飛び解消、リアプノフ不足ポテンシャル **有限回収束定理**、厳密有理数 F1 `[0,1]` 境界 |
| [formal/SlideStack/Verbalization.lean](formal/SlideStack/Verbalization.lean) | 24 | アンカー不在規則の健全性・単調性、任意スロット集合差分代数（汎用モード空保証）、スコア厳密 `< 100` 上界、有理数内積 **直交射影ピタゴラス恒等式 & 残差 `[0,1]` 境界** |

---

## リポジトリ構成

```text
slide-stack/
├── README.md                            # 利用者向けマニュアル（本ファイル）
├── CORE.md                              # 数理モデル・アルゴリズム・学術的背景
├── install.sh                           # 統合スキル slide-stack 配置 & .mcp.json スニペット出力
├── skills/
│   └── slide-stack/
│       ├── SKILL.md                     # 単一フロントドア（UX 契約・困りごと逆引きマップ）
│       └── references/                  # 必要時だけ読む裏マニュアル（5 ファイル）
│           ├── ideation-and-outline.md
│           ├── argument-and-gaps.md
│           ├── structure-and-numbers.md
│           ├── layout-and-preflight.md
│           └── ast-cookbook.md
├── mcp/
│   ├── slide_logic_mcp.py               # FastMCP エントリポイント（全 28 ツール）
│   └── slide_logic/                     # 3 層決定論的数理エンジン（16 モジュール）
├── formal/
│   ├── SlideStack.lean
│   └── SlideStack/                      # 純粋 Lean 4 形式証明（15 モジュール・552 定理）
├── scripts/
│   └── mutation_test.py                 # 全 16 モジュール対象シャドウ AST ミューテーションテスター
└── tests/                               # 単体・プロパティ・E2E・スキル整合テスト
```

## ライセンス

[MIT License](LICENSE)
