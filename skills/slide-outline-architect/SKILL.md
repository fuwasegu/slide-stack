---
name: slide-outline-architect
description: >-
  資料全体のストーリーと頁構成（上流2）を設計するスキル。6種の話の組み立て型から選択し、
  主張連鎖 C1 → C2 → C3 と各頁の scheme / primary_logic / secondary_logic / page_role を設計して
  ./slide-work/02_outline.md に保存する。保存前に必ず 1階 MCP の lint_outline で全階層の粒度を監査する。
  「資料全体の構成・目次・ストーリーラインを組みたい」「各スライドの役割と論理構造を決めたい」ときに使用する。
---

# Slide Outline Architect（上流2：主張連鎖 ＆ デッキ構成設計）

`./slide-work/01_ideation.md`（またはユーザーメモ）を入力に、経営層・意思決定者へ通る主張連鎖（`C1 → C2 → C3`）と各頁のメタデータ契約を設計する。

## 6 種の話の組み立て型（Deck Story Patterns）
1. `formal_proposal`：正式提案型（背景 → 課題 → 解決方針 → 実行計画 → 体制・見積）
2. `condition_to_value`：条件→価値型（制約・前提 → 設計方針 → 期待効果・ROI）
3. `research_report`：調査報告型（目的 → 調査結果 → 示唆 → 提言）
4. `case_driven`：事例起点型（先行事例 → 構造抽象化 → 自社適用案）
5. `concept_pitch`：コンセプト提案型（あるべき姿 → ギャップ → 変革シナリオ）
6. `mechanism_discussion`：仕組み討議型（全体アーキテクチャ → 論点比較 → 合意事項）

## 出力契約（`./slide-work/02_outline.md`）
各頁を Markdown 見出しで記述し、必ず以下の属性を付与する：
- `slide_id`（例：`slide_01`）
- `claim`（その頁で言い切る 1 文の結論）
- `scheme`（`"decision_proposal"` または `"none"`）
- `primary_logic`（19 種のいずれか：`contrast`, `sequence`, `layers`, `hierarchy`, `schedule`, `response`, `derivation`, `quantitative_share`, `concretize`, `enumeration`, `mapping`, `flow`, `cause_effect`, `overview_to_part`, `role_assignment`, `matrix`, `translation`, `center_periphery`, `expansion`）
- `secondary_logic`（任意）
- `page_role`（例：`decision`, `process`, `architecture`, `team`, `roadmap`, `proposal`, `evidence`, `solution`）

## 実行手順
1. 組み立て型を 1 つ選び、章・頁の `C1 → C2 → C3` 連鎖ドラフトを作成する。
2. **`lint_outline(markdown_outline=..., glossary_path="./glossary.json")`** を実行し、`FAIL`（粒度の段差・包含混在）を解消して `PASS`（または合意済み `WARN`）を確認する。
3. 各頁の `claim` 列に対して **`lint_deck_flow(slides=[...], glossary_path="./glossary.json")`** を実行し、飛躍・局所逸脱・頁横断重複・逆戻り候補があれば構成を見直す。
4. 発表時間や枚数上限が指定されている場合は **`allocate_deck_budget(slides=[...], time_budget_sec=..., max_slides=...)`**（0 秒起動・厳密 2D 0-1 ナップサック DP）を実行し、必須頁と DAG 前提閉包を保護した上で本編採用頁・Appendix 退避頁・各頁の発話秒数を確定する（予算不足で `INFEASIBLE` の場合は黙って必須頁を削らずユーザーへ報告する）。
5. `./slide-work/02_outline.md` へ保存し、各頁の根拠整理（**`slide-evidence-framer`**）へ引き継ぐ。
