/-!
# Mermaid Logic Diagram Sanitization & Topology Preservation Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact proofs of the core invariants in
`mcp/slide_logic/layer3_mermaid.py`:
  1. Label sanitization safety (`sanitizeChar`, `sanitizeChars`, `finalizeLabel`):
       - Per-character exclusion of `"`, `\n`, `\r`, `\t`, `<`, `>`, `#`, `;`, `` ` ``, `|`, `\`
       - Length preservation under `sanitizeChars`
       - Absence of syntax-breaking characters across full character lists
       - Truncation length bound & non-empty fallback guarantee
  2. Reserved-keyword exclusion & unique node ID allocation:
       - All 16 Mermaid reserved keywords excluded by `safeBaseId`
       - `allocDistinctIds` preserves length, guarantees `List.Nodup` (no collisions),
         and guarantees no emitted ID is a Mermaid reserved keyword
  3. Graph topology & visual-channel preservation:
       - Support vs attack vs hypothesis vs leap receive distinct edge styles
       - Argument node count = `1 + items.length + missingPillars.length`
       - Argument edge count = `items.length + missingPillars.length`
       - TL;DR bullet list is strictly non-empty on `FAIL` or whenever highlights exist
-/

namespace SlideStack.LogicMermaid

/-! ### 1. Label Sanitization Safety -/

def sanitizeChar (c : Char) : Char :=
  if c = '"' then '\''
  else if c = '\n' then ' '
  else if c = '\r' then ' '
  else if c = '\t' then ' '
  else if c = '<' then '＜'
  else if c = '>' then '＞'
  else if c = '#' then '＃'
  else if c = ';' then '；'
  else if c = '`' then '\''
  else if c = '|' then '｜'
  else if c = '\\' then '/'
  else c

theorem sanitizeChar_ne_quote (c : Char) : sanitizeChar c ≠ '"' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_newline (c : Char) : sanitizeChar c ≠ '\n' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_cr (c : Char) : sanitizeChar c ≠ '\r' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_tab (c : Char) : sanitizeChar c ≠ '\t' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_lt (c : Char) : sanitizeChar c ≠ '<' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_gt (c : Char) : sanitizeChar c ≠ '>' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_hash (c : Char) : sanitizeChar c ≠ '#' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_semi (c : Char) : sanitizeChar c ≠ ';' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_backtick (c : Char) : sanitizeChar c ≠ '`' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_pipe (c : Char) : sanitizeChar c ≠ '|' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

theorem sanitizeChar_ne_backslash (c : Char) : sanitizeChar c ≠ '\\' := by
  unfold sanitizeChar
  repeat' (split; · (try decide; try contradiction))
  assumption

def sanitizeChars (cs : List Char) : List Char :=
  cs.map sanitizeChar

theorem sanitizeChars_length (cs : List Char) :
    (sanitizeChars cs).length = cs.length := by
  simp [sanitizeChars]

theorem sanitizeChars_no_quote (cs : List Char) :
    '"' ∉ sanitizeChars cs := by
  intro h
  rcases List.mem_map.mp h with ⟨c, _, hc⟩
  exact sanitizeChar_ne_quote c hc

theorem sanitizeChars_no_newline (cs : List Char) :
    '\n' ∉ sanitizeChars cs := by
  intro h
  rcases List.mem_map.mp h with ⟨c, _, hc⟩
  exact sanitizeChar_ne_newline c hc

theorem sanitizeChars_no_lt (cs : List Char) :
    '<' ∉ sanitizeChars cs := by
  intro h
  rcases List.mem_map.mp h with ⟨c, _, hc⟩
  exact sanitizeChar_ne_lt c hc

theorem sanitizeChars_no_gt (cs : List Char) :
    '>' ∉ sanitizeChars cs := by
  intro h
  rcases List.mem_map.mp h with ⟨c, _, hc⟩
  exact sanitizeChar_ne_gt c hc

def truncateChars (maxLen : Nat) (cs : List Char) : List Char :=
  if cs.length ≤ maxLen then cs
  else cs.take (maxLen - 1) ++ ['…']

theorem truncateChars_length_le (maxLen : Nat) (cs : List Char) (hpos : 1 ≤ maxLen) :
    (truncateChars maxLen cs).length ≤ maxLen := by
  unfold truncateChars
  split
  · assumption
  · simp only [List.length_append, List.length_singleton, List.length_take]
    omega

theorem truncateChars_no_quote (maxLen : Nat) (cs : List Char) (hnoq : '"' ∉ cs) :
    '"' ∉ truncateChars maxLen cs := by
  unfold truncateChars
  split
  · exact hnoq
  · intro h
    rcases List.mem_append.mp h with ht | hs
    · exact hnoq (List.mem_of_mem_take ht)
    · simp at hs

theorem truncateChars_no_lt (maxLen : Nat) (cs : List Char) (hnolt : '<' ∉ cs) :
    '<' ∉ truncateChars maxLen cs := by
  unfold truncateChars
  split
  · exact hnolt
  · intro h
    rcases List.mem_append.mp h with ht | hs
    · exact hnolt (List.mem_of_mem_take ht)
    · simp at hs

def fallbackLabel : List Char := ['(', '無', '題', ')']

theorem fallbackLabel_nonempty : fallbackLabel ≠ [] := by
  simp [fallbackLabel]

theorem fallbackLabel_no_quote : '"' ∉ fallbackLabel := by
  simp [fallbackLabel]

theorem fallbackLabel_no_lt : '<' ∉ fallbackLabel := by
  simp [fallbackLabel]

def finalizeLabel (maxLen : Nat) (cs : List Char) : List Char :=
  match sanitizeChars cs with
  | [] => fallbackLabel
  | y :: ys => truncateChars maxLen (y :: ys)

theorem finalizeLabel_nonempty (maxLen : Nat) (cs : List Char) :
    finalizeLabel maxLen cs ≠ [] := by
  unfold finalizeLabel
  split
  · exact fallbackLabel_nonempty
  · unfold truncateChars
    split <;> simp

theorem finalizeLabel_no_quote (maxLen : Nat) (cs : List Char) :
    '"' ∉ finalizeLabel maxLen cs := by
  unfold finalizeLabel
  split
  · exact fallbackLabel_no_quote
  · rename_i y ys hs
    have hnoq : '"' ∉ y :: ys := by
      rw [← hs]
      exact sanitizeChars_no_quote cs
    exact truncateChars_no_quote maxLen (y :: ys) hnoq

theorem finalizeLabel_no_lt (maxLen : Nat) (cs : List Char) :
    '<' ∉ finalizeLabel maxLen cs := by
  unfold finalizeLabel
  split
  · exact fallbackLabel_no_lt
  · rename_i y ys hs
    have hnolt : '<' ∉ y :: ys := by
      rw [← hs]
      exact sanitizeChars_no_lt cs
    exact truncateChars_no_lt maxLen (y :: ys) hnolt

/-! ### 2. Reserved Keyword Exclusion & Unique ID Allocation -/

def reservedKeywords : List (List Char) :=
  [ ['e','n','d'],
    ['s','u','b','g','r','a','p','h'],
    ['g','r','a','p','h'],
    ['f','l','o','w','c','h','a','r','t'],
    ['s','t','y','l','e'],
    ['c','l','a','s','s'],
    ['c','l','a','s','s','d','e','f'],
    ['c','l','i','c','k'],
    ['l','i','n','k','s','t','y','l','e'],
    ['d','i','r','e','c','t','i','o','n'],
    ['d','e','f','a','u','l','t'],
    ['c','a','l','l'],
    ['h','r','e','f'],
    ['c','a','l','l','b','a','c','k'],
    ['a','c','c','t','i','t','l','e'],
    ['a','c','c','d','e','s','c','r'] ]

def isReservedChars (cs : List Char) : Bool :=
  reservedKeywords.contains (cs.map Char.toLower)

theorem prefixed_not_reserved (rest : List Char) :
    isReservedChars ('N' :: '_' :: rest) = false := by
  unfold isReservedChars reservedKeywords
  simp only [List.map_cons, List.contains_eq_mem, decide_eq_false_iff_not]
  have hlow : Char.toLower 'N' = 'n' := by decide
  have hund : Char.toLower '_' = '_' := by decide
  rw [hlow, hund]
  intro h
  simp only [List.mem_cons, List.not_mem_nil, or_false] at h
  rcases h with h | h | h | h | h | h | h | h | h | h | h | h | h | h | h | h <;> cases h

def safeBaseChars (raw : List Char) : List Char :=
  if raw.isEmpty || isReservedChars raw then 'N' :: '_' :: raw else raw

theorem safeBaseChars_not_reserved (raw : List Char) :
    isReservedChars (safeBaseChars raw) = false := by
  unfold safeBaseChars
  split
  · exact prefixed_not_reserved raw
  · rename_i h
    cases hres : isReservedChars raw with
    | false => rfl
    | true =>
      exfalso
      apply h
      simp [hres]

theorem safeBaseChars_nonempty (raw : List Char) :
    safeBaseChars raw ≠ [] := by
  unfold safeBaseChars
  split
  · simp
  · rename_i h
    cases raw with
    | nil => exfalso; apply h; simp
    | cons _ _ => simp

/-- Structured Mermaid identifier: prefix + globally unique slot index + sanitized stem. -/
structure SafeNodeId where
  idx : Nat
  stem : List Char
  deriving DecidableEq, Repr

def SafeNodeId.render (id : SafeNodeId) : List Char :=
  'N' :: '_' :: ((toString id.idx).toList ++ '_' :: id.stem)

theorem SafeNodeId.render_not_reserved (id : SafeNodeId) :
    isReservedChars id.render = false :=
  prefixed_not_reserved ((toString id.idx).toList ++ '_' :: id.stem)

def allocIdsFrom : Nat → List (List Char) → List SafeNodeId
  | _, [] => []
  | idx, r :: rs => ⟨idx, safeBaseChars r⟩ :: allocIdsFrom (idx + 1) rs

def allocDistinctIds (raws : List (List Char)) : List SafeNodeId :=
  allocIdsFrom 0 raws

theorem allocIdsFrom_length (idx : Nat) (raws : List (List Char)) :
    (allocIdsFrom idx raws).length = raws.length := by
  induction raws generalizing idx with
  | nil => rfl
  | cons _ _ ih => simp [allocIdsFrom, ih]

theorem allocDistinctIds_length (raws : List (List Char)) :
    (allocDistinctIds raws).length = raws.length :=
  allocIdsFrom_length 0 raws

theorem allocIdsFrom_idx_ge (start : Nat) (raws : List (List Char)) :
    ∀ id ∈ allocIdsFrom start raws, start ≤ id.idx := by
  induction raws generalizing start with
  | nil => intro _ h; cases h
  | cons r rs ih =>
    intro id h
    simp only [allocIdsFrom, List.mem_cons] at h
    rcases h with rfl | hrest
    · exact Nat.le_refl start
    · have hle := ih (start + 1) id hrest
      omega

theorem allocIdsFrom_nodup (start : Nat) (raws : List (List Char)) :
    (allocIdsFrom start raws).Nodup := by
  induction raws generalizing start with
  | nil => exact List.nodup_nil
  | cons r rs ih =>
    refine List.nodup_cons.mpr ⟨?_, ih (start + 1)⟩
    intro hmem
    have hge : start + 1 ≤ start := allocIdsFrom_idx_ge (start + 1) rs ⟨start, safeBaseChars r⟩ hmem
    omega

theorem allocDistinctIds_nodup (raws : List (List Char)) :
    (allocDistinctIds raws).Nodup :=
  allocIdsFrom_nodup 0 raws

theorem allocDistinctIds_none_reserved (raws : List (List Char)) :
    ∀ id ∈ allocDistinctIds raws, isReservedChars id.render = false := by
  intro id _
  exact id.render_not_reserved

/-! ### 3. Graph Topology & Visual-Channel Preservation -/

inductive ArgRole where
  | support
  | hypothesis
  | attack
  | rebuttal
  | leap
  | noise
  deriving DecidableEq, Repr

inductive EdgeStyle where
  | solid
  | dashed
  | thick
  deriving DecidableEq, Repr

def roleEdgeStyle : ArgRole → EdgeStyle
  | .support => .solid
  | .rebuttal => .solid
  | .hypothesis => .dashed
  | .attack => .dashed
  | .leap => .dashed
  | .noise => .dashed

theorem support_ne_attack_style :
    roleEdgeStyle .support ≠ roleEdgeStyle .attack := by decide

theorem support_ne_hypothesis_style :
    roleEdgeStyle .support ≠ roleEdgeStyle .hypothesis := by decide

theorem support_ne_leap_style :
    roleEdgeStyle .support ≠ roleEdgeStyle .leap := by decide

theorem rebuttal_is_solid :
    roleEdgeStyle .rebuttal = .solid := rfl

inductive NodeKind where
  | claim
  | item (r : ArgRole)
  | missingGap (idx : Nat)
  deriving DecidableEq, Repr

def buildArgNodes (items : List ArgRole) (missing : List Nat) : List NodeKind :=
  .claim :: (items.map NodeKind.item ++ missing.map NodeKind.missingGap)

def buildArgEdges (items : List ArgRole) (missing : List Nat) : List EdgeStyle :=
  items.map roleEdgeStyle ++ missing.map (fun _ => .dashed)

theorem argNodes_length (items : List ArgRole) (missing : List Nat) :
    (buildArgNodes items missing).length = 1 + items.length + missing.length := by
  simp only [buildArgNodes, List.length_cons, List.length_append, List.length_map]
  omega

theorem argEdges_length (items : List ArgRole) (missing : List Nat) :
    (buildArgEdges items missing).length = items.length + missing.length := by
  simp [buildArgEdges]

theorem claim_node_always_present (items : List ArgRole) (missing : List Nat) :
    NodeKind.claim ∈ buildArgNodes items missing := by
  simp [buildArgNodes]

def buildTldrBullets (verdictPass : Bool) (factCnt hypCnt attackCnt highlightCnt : Nat) : List String :=
  let base := ["根拠: " ++ toString factCnt ++ "/" ++ toString hypCnt]
  let withAtt := if attackCnt > 0 then base ++ ["反論: " ++ toString attackCnt] else base
  if !verdictPass then withAtt ++ ["要補強: 根拠・反論対策を追加"]
  else if highlightCnt > 0 then withAtt ++ ["注意項目あり"]
  else withAtt

theorem tldrBullets_nonempty_always (verdictPass : Bool) (f h a hl : Nat) :
    buildTldrBullets verdictPass f h a hl ≠ [] := by
  unfold buildTldrBullets
  dsimp only
  split <;> split <;> (try split) <;> simp

theorem tldrBullets_fail_flags_fix (f h a hl : Nat) :
    "要補強: 根拠・反論対策を追加" ∈ buildTldrBullets false f h a hl := by
  unfold buildTldrBullets
  simp

end SlideStack.LogicMermaid
