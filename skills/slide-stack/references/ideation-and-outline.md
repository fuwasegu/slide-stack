# 企画発想・構成設計・時間/枚数配分マニュアル

> ユーザーには内部用語を出さず、「目的と手段の整理」「全体の流れ」「時間・枚数の割り振り」として平易に返す。

## 1. 企画のタネ整理（目的・手段分離 ＆ 仮説発想）

伴走モード時の任意出力先：`./slide-work/01_ideation.md`（クイックモードではチャット内で提示）。

必須の 5 観点：
1. **目的**（解くべき本質課題・KPI）
2. **制約条件**（予算・期限・法規・運用）
3. **前提の疑い**（第一原理チェック：「ツール導入ありき」「現状フロー前提」を疑い、運用変更・段階導入・やらない選択肢を含める）
4. **打ち手候補**（**全件 `[hypothesis]` タグ付与**）
5. **想定反論・リスク**（**未確認の懸念も `[hypothesis]` タグ付与**）

**原則**：架空の定量数値や裏付けのない断定を書かない。後段の論証チェックで未検証仮説（`hypothesis`, `τ = 0.30`）へ安全に分離できるようにする。

---

## 1.5 対話的ストーリー組み立てループ（0 秒起動・数理ガイド）

主題・ゴールと断片メモしかない上流段階では、AI が感覚で質問せず **`audit_story_skeleton`**（0 秒起動・ML 不要）＋ **`export_logic_mermaid(mode="story")`** で毎ターン決定論的に進める。

1. **断片の抽出（推測の格上げ禁止）**：会話やメモから `theme`、`goal`、聞き手が気にする `audience_concerns`、各 `fragments` を抽出する。裏付け未確認のものは必ず `evidence_type: "hypothesis"` に入れる。
2. **骨格診断**：`audit_story_skeleton(theme=..., goal=..., fragments=..., audience_concerns=..., pattern="auto", max_questions=3)` を実行。
   - `pattern="auto"` のときは適合度上位 2 型をユーザーに軽く確認する。
3. **穴あき図の提示**：`export_logic_mermaid(data=story_res, mode="auto")` を呼び、「確定（青）・仮説のみ（黄点線）・空（橙点線）・論理の飛び（⚠）・未対応の懸念（赤点線）・未分類断片」が一目でわかる図と平易な要約を返す。
4. **最大 3 問ずつの質問収束**：`next_questions` の上位 2〜3 問（論理の飛びを塞ぐ上流パートが最優先）だけを自然な日本語で聞く。回答を受けたら断片を更新して再実行する（不足数 `deficit_total` が毎ターン厳密に減り、有限回で `READY` に到達）。
5. **完了後の引き継ぎ**：`verdict == "READY"` になったら、そのまま `lint_outline` → `solve_argument` / `solve_deck_argument` へ自然に移行する。

---

## 2. デッキ構成・ストーリー設計

### 6 種の話の組み立て型（Deck Story Patterns）
1. `formal_proposal`：正式提案型（背景 → 課題 → 解決方針 → 実行計画 → 体制・見積）
2. `condition_to_value`：条件→価値型（制約・前提 → 設計方針 → 期待効果・ROI）
3. `research_report`：調査報告型（目的 → 調査結果 → 示唆 → 提言）
4. `case_driven`：事例起点型（先行事例 → 構造抽象化 → 自社適用案）
5. `concept_pitch`：コンセプト提案型（あるべき姿 → ギャップ → 変革シナリオ）
6. `mechanism_discussion`：仕組み討議型（全体アーキテクチャ → 論点比較 → 合意事項）

### 頁メタデータ（`./slide-work/02_outline.md` 保存時）
- `slide_id`（例：`slide_01`）
- `claim`（その頁で言い切る 1 文の結論）
- `scheme`（`"decision_proposal"` または `"none"`）
- `primary_logic`（19 種：`contrast`, `sequence`, `layers`, `hierarchy`, `schedule`, `response`, `derivation`, `quantitative_share`, `concretize`, `enumeration`, `mapping`, `flow`, `cause_effect`, `overview_to_part`, `role_assignment`, `matrix`, `translation`, `center_periphery`, `expansion`）
- `secondary_logic`（任意）
- `page_role`（例：`decision`, `process`, `architecture`, `team`, `roadmap`, `proposal`, `evidence`, `solution`）

### 検証手順
1. 構成ドラフトに対し **`lint_outline(markdown_outline=..., glossary_path="./glossary.json")`** で各階層の粒度を点検する。
2. 各頁の `claim` 列に **`lint_deck_flow(slides=[...], glossary_path="./glossary.json")`** を通し、話の飛躍・局所逸脱・頁横断重複・逆戻り候補を洗い出す。
3. 発表時間や枚数上限がある場合（例：「10分・8枚に収めたい」）は **`allocate_deck_budget(slides=[...], time_budget_sec=..., max_slides=...)`**（0秒起動・厳密 2D 0-1 ナップサック DP）を実行し、必須頁と DAG 前提依存（`requires_ids`）を守った本編採用頁・Appendix 退避頁・各頁の発話秒数を算出する。
   - `INFEASIBLE` の場合は黙って必須頁を削らず、「必須頁だけで予算超過」と正直に伝えてユーザーへ相談する。
4. 全体像を人間とすぐすり合わせたいときは **`export_logic_mermaid(data=..., mode="auto"|"hierarchy"|"flow")`**（0 秒起動・ML 不要）を呼び、平易な日本語の「つまり何？」要約（`tldr`）と構文安全な Mermaid 図（`mermaid_fenced`）をチャット内へそのまま提示する。
