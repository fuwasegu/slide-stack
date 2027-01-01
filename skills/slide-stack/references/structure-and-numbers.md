# 箇条書き構造・MECE・比較表・数値検算マニュアル

> 既定では `1 AU` / `spread_off_au` / `有効ランク` 等の内部語を出さず、「粒度が揃っていない（大きい方針と細かい作業が混在）」「言い換えのかぶり」のように平易に伝える。

## 1. 未知語・多義語スキャンと用語集同期

- まずテキスト群を **`scan_unknown_terms(texts=..., glossary_path="./glossary.json")`** に通す（既存確認は `get_glossary`）。
- 未定義語（`unknown_cards`）と意味が割れやすい語（`ambiguous_cards`）があれば、推測で埋めず **1 回にまとめて** ユーザーへ 1 行定義を確認する：
  - `ambiguous_cards` に一般的なビジネス語が多く並ぶ場合は、**社内固有語（`unknown_cards`）を優先し、本当に文脈で解釈が割れる上位 3〜5 語だけに絞って** 質問する（対話テンポを損なわない）。
  - 回答を得たら **`update_glossary(glossary_path="./glossary.json", entries={...})`** で保存。
  - 「一般的な意味のままで OK」とされた語は `ignored_terms` 扱い。
- 用語集に「Bの一部として行う〜」のような誘導的カンニング定義を書かない。

---

## 2. 箇条書き・階層の診断と改善（TDD ループ）

自由形式メモから AI が `parent`（論点・見出し）と `items`（並列要素）を抽出し、**`lint_slide`**（階層付き Markdown を一括確認したいときだけ **`lint_outline`**）を実行する。

| 警告コード | 意味（平易な翻訳） | アクション |
|---|---|---|
| `CONTAINMENT_CONFLICT` | 片方がもう片方に含まれている | ① 子を親の下位階層へ移動（推奨） or ② 別軸に書き換え、`evaluate_rewrites` で解消確認 |
| `OVERLAP_CONFIRMATION` | 意味がかなり近いペア（かぶり確認） | **勝手に統合・削除しない**。①別論点として残す ②片方を内訳にする ③1つに統合する、を質問 |
| `DEPTH_TOO_CONCRETE` | 1 項目だけ作業レベルで細かすぎ | 兄弟水準に寄せた言い換え候補 3〜5 案を **`evaluate_rewrites`** で採点して上位 2〜3 案を提示（残すなら別スライドへ逃がす／親を具体化する案も併記） |
| `DEPTH_TOO_ABSTRACT` | 1 項目だけ方針レベルで大きすぎ | ①具体化候補を `evaluate_rewrites` で採点 ②**別スライド（上位の柱）へ逃がす** ③**親を 1 段具体化する**、の 3 択を必ず併記 |
| `GRANULARITY_WIDE_SPREAD` | 抽象〜具体がグラデーション混在 | `clustering.options[recommended_k].groups` を土台に 2 階層化。`needs_new_umbrella_heading == true` なら新しい上位見出し候補 3〜5 個を `evaluate_rewrites` で採点し、再 `lint_slide` で第 1・第 2 階層とも確認 |

- 内部目安（参考）：`spread_off_au < 0.35` で揃い良好、`>= 0.45` で混在警告。抽象度計測は説明文バイアスを避けるため用語集 OFF、包含・重複・グルーピングは用語集 ON で計算される。
- 最大 3 イテレーションで判断を返す。視覚確認が必要な場合は **`export_visual_map`** で HTML を書き出す。
- `OVERLAP_CONFIRMATION` は「確認トリガー」なので、ユーザーが意図的な並列と判断すればそのまま残してよい。

---

## 3. MECE・削り込み・比較表チェック

- **`audit_mece_coverage`**：項目数は多いのに実質数パターンの言い換え水増しになっていないか（ME）、参照観点 `ref_aspects` に対する抜け漏れがないか（CE）を監査する。
- **`rank_information_contribution`**：文字量削減時に「削っても情報損失が一番小さい項目」から順にランキングする（対称な重複ペアは `duplicate_pairs` として人間へ選択を委ねる）。
- **`lint_matrix_axes`**：比較表を組む前に、評価軸（列）のかぶり・その列の問いに答えていないズレセル・列内の粒度バラつきを事前検査する。

---

## 4. 頁横断の数字・単位・計算検算（`audit_deck_numbers`・0 秒起動）

文脈を読んで以下を構造化して渡し、厳密有理数（`Fraction`）で検算する：
- `metric_ledger`：`[{"slide", "entity", "metric", "period", "value", "unit"}]`（同一エンティティ・指標・期間の食い違いや異次元混在を検出。`1,200万円 == 0.12億円` や `1.5年 == 18ヶ月` は正しく一致扱い、`FY2025実績` と `FY2026目標` は別期間として混同しない）
- `charts`：積み上げ構成比の 100% 合計チェック
- `matrices`：合計行（`合計`/`計`/`総計`/`Total`）の縦合計チェック・列内の単位次元統一
- `breakdowns`：内訳合計と記載総額の照合
- `formulas`：`payback_months`（投資回収期間）、`reduction_pct`（削減率）、`growth_pct`（成長率）、`roi_pct`（ROI）の厳密検算

すべての許容誤差パラメータは明示指定でき、`0.0` にすれば完全一致検査になる。

---

## 5. 言語化密度チェック ＆ タイトル↔ボディ接地確認

コンサルのレビューで指摘されやすい「言語化が足りない」箇所を、役割決め打ちなしで検査する。

1. **`lint_verbalization`**（0 秒起動・ML 不要）：
   - 既定（汎用モード）は、**① ラベル止め見出し（`VERB_TOPIC_ONLY_HEADING`）** と **② アンカー不在の曖昧語/逃げ動詞（`VERB_UNANCHORED_MODIFIER` / `VERB_NON_COMMITTAL_ACTION`）** だけを検査する（数値・比較基準・期限・決定事項・具体成果物が同じ文にあれば誤検知しない）。
   - **スロット検査は決め打ちしない**：その案件・ページで本当に必要な独自要素があるときだけ `required_slots`（＋厳密判定するなら `filled_slots`）を渡す。定番ページ用に任意プリセット `role_preset`（`roadmap` / `decision` / `problem` / `proposal` / `risk`）もオプトインで使える。
2. **`audit_title_body_grounding`**（Layer 1 / `Harrier 0.6B`）：
   - タイトルがボディ項目群でどれだけ説明されているかを、クロスモデル安定な部分空間直交残差 `subspace_resid ∈ [0, 1]` と抽象度差 `au_gap_au` で返す（`OK` / `REVIEW` / `WARN` ヒント、全閾値は引数で上書き可）。
   - 「話題は近いが因果が飛躍している」ケースの最終判定は、必ず 2 階 **`solve_argument`** と併用する。
