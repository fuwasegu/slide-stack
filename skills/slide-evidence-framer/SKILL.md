---
name: slide-evidence-framer
description: >-
  2階論証ソルバーの玄関（上流3）を担うスキル。雑多なメモ・議事録・01_ideation.md を
  「1項目1命題」へ分解し、事実と仮説（quantitative / qualitative / hypothesis の τ）を厳密分離する。
  scan_unknown_terms と update_glossary で ./glossary.json を同期したうえで
  ./slide-work/03_briefs/slide_XX.json を生成し、slide-argument-solver へ引き渡す。
  「メモを論証チェック用のブリーフに整えたい」「事実と仮説を分けて用語を揃えたい」ときに使用する。
---

# Slide Evidence Framer（上流3：1項目1命題 ＆ 根拠種別分離）

雑多な入力メモを、2階 DF-QuAD 論証ソルバー（`solve_argument`）が正確に計量できる構造化ブリーフへ変換する前処理スキルである。

## 出力契約（`./slide-work/03_briefs/slide_XX.json`）
```json
{
  "slide_id": "slide_01",
  "claim": "言い切る主張（1文）",
  "scheme": "decision_proposal",
  "primary_logic": "contrast",
  "page_role": "decision",
  "items": [
    {
      "id": "d0",
      "text": "1項目1命題の簡潔な文",
      "evidence_type": "quantitative",
      "source": "出典・ヒアリング日・実測ログ等（不明なら 'unverified'）"
    }
  ],
  "l2_result": null,
  "l1_result": null
}
```

## 実行手順
1. **1 項目 1 命題へ分解**：1 文に「課題＋コスト＋期待効果」が混在している場合は、独立した `d0`, `d1`, `d2` へ分割する。
2. **事実と仮説の厳密分離（τ の誠実な付与）**：
   - `quantitative`（`τ = 0.85`）：実測値・金額・割合・工数・導入実績・根拠ある試算
   - `qualitative`（`τ = 0.65`）：確認済みの運用事実・審査/承認状況・法規/構造制約
   - `hypothesis`（`τ = 0.30`）：`[hypothesis]` タグ付き項目・「〜はず」「〜見込み」・未検証の推測
3. **未知語・多義語スキャン（`./glossary.json` 同期）**：
   - `scan_unknown_terms(texts=..., glossary_path="./glossary.json")` を実行。
   - `needs_human_clarification == true` ならユーザーへ 1 行定義をまとめて確認し、`update_glossary` で保存する。
4. `./slide-work/03_briefs/slide_XX.json` を書き出し、**`slide-argument-solver`** へ引き継ぐ。
