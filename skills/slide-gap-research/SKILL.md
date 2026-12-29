---
name: slide-gap-research
description: >-
  2階 DF-QuAD の欠損逆算結果（deficiencies）に基づき、Δσ(C) が最大の穴だけを狙い撃ち調査するスキル。
  取得した事実・試算を evaluate_argument_edits で即検証し、裏付けが取れない場合は捏造せず誠実に報告する。
  「論証で足りないデータを調べて埋めたい」「欠損リストの優先度順に裏付け調査をしたい」ときに使用する。
---

# Slide Gap Research（欠損駆動 DeepResearch）

やみくもに広く調べるのではなく、`./slide-work/03_briefs/slide_XX.json` の `l2_result.deficiencies` から **反事実感度 `Δσ(C)` が最大の `critical` 欠損だけ** を狙い撃ちで調査・検証するスキルである。

## 実行手順
1. **ターゲット選定**：`l2_result.deficiencies` を `delta_sigma` 降順で確認し、上位の `critical` 欠損（`UNDEFEATED_ATTACK` / `MISSING_PILLAR` / `MISSING_WARRANT` / `WEAK_EVIDENCE`）を 1〜3 件に絞る。
2. **狙い撃ち調査**：
   - 社内資料・ユーザーへのヒアリング・Web 検索等を用い、該当欠損を直接解消するファクト・定量データ・出典を探す。
   - 調査結果には必ず `source`（URL・資料名・確認先）と適切な `evidence_type` を付与する。
3. **DF-QuAD で即検証**：
   - 取得した候補データを `evaluate_argument_edits` の `add_items` / `update_items` シナリオへ投入し、`verdict` と `delta_sigma` の改善幅を実測する。
4. **誠実な報告（捏造禁止）**：
   - 裏付けが見つからなかった欠損は架空値で埋めず、「未取得・要社内確認」と報告する。
   - 解決不能な場合は、`evaluate_argument_edits` で「主張のトーンダウン（例：全社導入 → 検証 PoC）」案を併記してユーザーへ判断を委ねる。
5. 合意内容を `./slide-work/03_briefs/slide_XX.json` へ反映し、**`slide-argument-solver`** または **`slide-logic-linter`** へ戻す。
