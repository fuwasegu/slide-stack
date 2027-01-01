---
name: slide-stack
description: >-
  スライド・提案書・プレゼン資料・稟議書・構成メモの作成、辛口レビュー、箇条書きの粒度/重複/MECE整理、
  比較表チェック、頁横断の数字・単位・計算検算、時間/枚数予算配分、レイアウト設計図（Blueprint AST /
  Layout IR）、言語化不足（ラベル止め見出し・曖昧語・逃げ動詞・タイトル↔ボディのズレ）チェック、
  配色コントラスト/色覚多様性チェック、提出前最終検品、メモや構成の「つまり何？」要約＋Mermaid図解を行う統合スキル。
  事前定義されていない独自フローや途中段階の単発依頼でも、必要な決定論的チェック（MCP 28ツール）だけを
  自由に組み合わせて実行する。「スライド」「提案書」「資料」「構成」「箇条書き」「比較表」「論拠」
  「言語化が足りない」「ふわっと表現」「数字チェック」「提出前チェック」「つまり何？」「図にして」「一緒にストーリー組み立てて」「slide-stackって何ができる？」等で必ず使用する。
  単なる誤字脱字修正や口調変更のみの依頼では使用しない。
---

# slide-stack（単一フロントドア × 自由組み合わせ）

`slide-stack` MCP サーバー（28 ツール）を裏で操縦し、**どんな業務シーン・途中段階・独自フローからでも**、
必要な検証だけをその場で組み合わせて「根拠の穴・構造の崩れ・数字ミス・提出事故」をゼロにするスキル。

> 人間にスキル名・内部用語・手順番号を覚えさせない。裏の専門マニュアル（`references/`）は該当作業が出たときだけ AI が読む。

---

## 0. 毎ターン必ず守る UX 契約（`superpowers` × `gstack` × `pstack`）

1. **開始時 1 行アナウンス（必須）**
   作業を始める返答の冒頭に、必ず次の 1 行を出す（透明化＋行動ロック）：
   `[slide-stack] <今回やること>（モード：クイック | 伴走）`
2. **ヘルプ質問には即答（作業しない）**
   ユーザーが「何ができるの？」「どう話しかければいい？」と聞いた場合はツールを呼ばず、下の「困りごと逆引き」をもとに 1 画面の自然な一言例だけ返す。
3. **クイック既定・ファイル強制ゼロ**
   単発レビューや割り込み依頼では `./slide-work/` ファイルを作らない。複数スライドをゼロから腰を据えて作るときだけ、任意で `./slide-work/` 伴走を提案する。
4. **専門用語レス翻訳（既定）**
   `σ(C)` / `Δσ(C)` / `1 AU` / `DF-QuAD` / `QBAF` / `Layout IR` / 有効ランク等の内部語は既定で平易なビジネス日本語へ翻訳する（例：「説得力 64/100（目安 70 未満）：予算超過への反論が未回答」）。ユーザーが求めたときだけ数理詳細を開示する。
5. **捏造禁止 & 最大 3 イテレーションで人間へ返す**
   足りないデータや未回答反論は架空値で埋めず、`[TBD: ...]` または「調査する vs 主張を弱める」の選択肢として提示する。自動改善ループは最大 3 回で必ず判断を返す。
6. **完了時ステータスブロック（必須）**
   返答の末尾に必ず次を出す（実際に呼んだ検証器だけを書く）：
   ```text
   STATUS: PASS | CONCERNS | BLOCKED | NEEDS_INPUT
   CHECKED: <今回実際に実行したチェックを平易な日本語で列挙 / なし>
   NEXT: <次に効く打ち手を業務の言葉で 2〜3 択（別の依頼・順番への飛びも自由）>
   ```

---

## 1. 困りごと逆引きマップ（全 28 MCP ツール・自由組み合わせ）

決まった一本道のフローは不要。**今の入力とユーザーの目的に合う行だけを 1 個でも複数でも組み合わせる。**

| やりたいこと・困りごと | 使う MCP ツール（`*` = 0秒起動・モデル不要） | 読むマニュアル |
|---|---|---|
| 「言語化が足りない」箇所（ラベル止め見出し・曖昧語・逃げ動詞・タイトル↔ボディのズレ）を洗いたい | `lint_verbalization` `*`, `audit_title_body_grounding` | [references/structure-and-numbers.md](references/structure-and-numbers.md) |
| 曖昧な主題・ゴール・断片メモから対話的にストーリーを組み立てたい | `audit_story_skeleton` `*`, `export_logic_mermaid` `*` | [references/ideation-and-outline.md](references/ideation-and-outline.md) |
| 雑なメモ・構成・論証を「つまり何？」＋Mermaid図で一目で理解したい | `export_logic_mermaid` `*` | [references/ideation-and-outline.md](references/ideation-and-outline.md)<br>[references/argument-and-gaps.md](references/argument-and-gaps.md) |
| 雑なメモの目的/手段整理・前提疑い・想定反論・全体構成・話の流れ | `lint_outline`, `lint_deck_flow` | [references/ideation-and-outline.md](references/ideation-and-outline.md) |
| 「10分・8枚に収めたい」時間/枚数配分・Appendix退避 | `allocate_deck_budget` `*` | [references/ideation-and-outline.md](references/ideation-and-outline.md) |
| 主張を言い切れるか検証・足りない穴の逆算・改善案比較・図の書き出し | `solve_argument`, `evaluate_argument_edits`, `export_argument_map` | [references/argument-and-gaps.md](references/argument-and-gaps.md) |
| 複数頁の論証連鎖（循環/孤立/仮説ロンダリング）と最短修正ルート | `solve_deck_argument` `*`, `find_minimal_argument_fix` `*` | [references/argument-and-gaps.md](references/argument-and-gaps.md) |
| 社内用語・多義語の確認と用語集同期 | `scan_unknown_terms`, `get_glossary`, `update_glossary` | [references/structure-and-numbers.md](references/structure-and-numbers.md) |
| 箇条書きの粒度揃え・包含/重複整理・言い換え採点・図の書き出し | `lint_slide`, `evaluate_rewrites`, `export_visual_map` | [references/structure-and-numbers.md](references/structure-and-numbers.md) |
| 水増し/抜け漏れ確認（MECE）・削る候補選定・比較表の軸とズレ検品 | `audit_mece_coverage`, `rank_information_contribution`, `lint_matrix_axes` | [references/structure-and-numbers.md](references/structure-and-numbers.md) |
| 頁をまたいだ数字・単位・合計行・構成比 100%・投資回収式の検算 | `audit_deck_numbers` `*` | [references/structure-and-numbers.md](references/structure-and-numbers.md) |
| レイアウト設計図（Blueprint AST）推薦・17規則検査・自動修復・視覚単調さ | `suggest_slide_topology` `*`, `lint_slide_layout` `*`, `evaluate_layout_edits` `*`, `lint_deck_visual_rhythm` `*` | [references/layout-and-preflight.md](references/layout-and-preflight.md)<br>[references/ast-cookbook.md](references/ast-cookbook.md) |
| 配色コントラスト（WCAG 2.1）・色覚多様性（P/D/T型）監査＆最小補正 | `audit_deck_accessibility` `*` | [references/layout-and-preflight.md](references/layout-and-preflight.md) |
| 提出前チェック（`[TBD]`消し忘れ・参照切れ・孤立Appendix・出典/単位・用語未登録） | `audit_deck_integrity` `*` | [references/layout-and-preflight.md](references/layout-and-preflight.md) |

> **組み合わせ例（非定型フロー）**
> - 「15枚を5分に圧縮しつつ、説得力の弱い頁と数字ミスも見つけて」→ `allocate_deck_budget` + `solve_deck_argument` + `find_minimal_argument_fix` + `audit_deck_numbers`（全部 0 秒起動）
> - 「この比較表と箇条書きだけ直したい」→ `lint_matrix_axes` + `lint_slide` + `evaluate_rewrites`
> - 「議事録から意思決定の1枚だけ先に作りたい」→ `scan_unknown_terms` + `solve_argument` + `suggest_slide_topology` + `lint_slide_layout`
> - 「提出前に事故らないかだけ見て」→ `audit_deck_integrity` + `audit_deck_numbers` + `audit_deck_accessibility`（全部 0 秒起動）
> - 「このメモってつまり何？論点と穴を図にして」→ `solve_argument`（または生の構造化データ）→ `export_logic_mermaid(mode="auto")`（0 秒起動・平易な要約＋Mermaid 図をチャット内表示）
> - 「なんとなくのテーマと断片しかない。対話でストーリーを組み立てたい」→ `audit_story_skeleton(pattern="auto")` + `export_logic_mermaid(mode="story")` で穴あき図を出し、毎ターン 2〜3 問ずつ埋めて `READY` になったら詳細設計へ進む（0 秒起動）
> - 「先輩に出す前に『言語化が甘い』ところだけ全部ツッコミ入れて」→ `lint_verbalization`（汎用モード、独自必須要素があるときだけ `required_slots` 指定）+ `audit_title_body_grounding`

---

## 2. 任意の中間ファイル契約（伴走モード時のみ）

複数頁を段階的に作る「伴走モード」をユーザーが望んだときのみ、`./glossary.json` と `./slide-work/` を使う（クイックモードでは作らない）：
- `./glossary.json`：`{"用語": "1行定義"}`
- `./slide-work/01_ideation.md`：目的/手段分離・前提疑い・打ち手/反論（全件 `[hypothesis]`）
- `./slide-work/02_outline.md`：各頁の `slide_id`, `claim`, `scheme`, `primary_logic`, `secondary_logic`, `page_role`
- `./slide-work/03_briefs/slide_XX.json`：1項目1命題ブリーフ＋`l2_result`＋`l1_result`
- `./slide-work/04_ast/slide_XX.diagram.json`：検証済み Compositional Slide AST ＋ 確定座標 `layout_ir`（PowerPoint / Google Slides / HTML 等への最終描画はホストエージェントが担当）
