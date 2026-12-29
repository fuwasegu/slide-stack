/-!
# Pre-Release Deck Integrity & Reference Closure Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact proofs of the core invariants in
`mcp/slide_logic/layer3_integrity.py`:
  1. Release-gate soundness & completeness (`ReleaseReport`, `isPass`):
       - `isPass_iff_all_empty`, `empty_report_isPass`, `nonempty_blocker_implies_fail`.
  2. Duplicate slide-ID detection (`hasDuplicate`):
       - Exact equivalence with `List.Nodup` (`nodup_of_hasDuplicate_false`,
         `hasDuplicate_false_of_nodup`, `append_fresh_preserves_nodup`).
  3. Bounded BFS reachability & orphan-appendix closure (`reachN`, `orphanAppendices`):
       - Root preservation, step monotonicity (`reachN_mono_succ`, `reachN_mono_steps`).
       - Edge traversal soundness (`mem_reachN_succ_of_edge`).
       - **Edge-addition monotonicity (`reachN_mono_edges`)**: adding a reference edge
         never drops any previously reachable slide.
       - **Orphan-appendix characterization (`mem_orphanAppendices_iff`)** and
         non-regression (`adding_edge_preserves_non_orphan`).
-/

namespace SlideStack.DeckIntegrity

/-! ### 1. Release-Gate Soundness & Completeness -/

structure ReleaseReport where
  dupIds : List Nat
  placeholders : List Nat
  brokenRefs : List Nat
  orphanApps : List Nat
  missingProv : List Nat
  undefTerms : List Nat

def isPass (r : ReleaseReport) : Bool :=
  r.dupIds.isEmpty && r.placeholders.isEmpty && r.brokenRefs.isEmpty &&
  r.orphanApps.isEmpty && r.missingProv.isEmpty && r.undefTerms.isEmpty

theorem empty_report_isPass :
    isPass ⟨[], [], [], [], [], []⟩ = true := rfl

theorem isPass_iff_all_empty (r : ReleaseReport) :
    isPass r = true ↔
      r.dupIds = [] ∧ r.placeholders = [] ∧ r.brokenRefs = [] ∧
      r.orphanApps = [] ∧ r.missingProv = [] ∧ r.undefTerms = [] := by
  unfold isPass
  cases r with
  | mk d p b o m u =>
    cases d <;> cases p <;> cases b <;> cases o <;> cases m <;> cases u <;> simp

theorem nonempty_dupIds_fails (r : ReleaseReport) (h : r.dupIds ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).1 h

theorem nonempty_placeholders_fails (r : ReleaseReport) (h : r.placeholders ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).2.1 h

theorem nonempty_brokenRefs_fails (r : ReleaseReport) (h : r.brokenRefs ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).2.2.1 h

theorem nonempty_orphanApps_fails (r : ReleaseReport) (h : r.orphanApps ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).2.2.2.1 h

theorem nonempty_missingProv_fails (r : ReleaseReport) (h : r.missingProv ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).2.2.2.2.1 h

theorem nonempty_undefTerms_fails (r : ReleaseReport) (h : r.undefTerms ≠ []) :
    isPass r = false := by
  cases hp : isPass r with
  | false => rfl
  | true => exact absurd ((isPass_iff_all_empty r).mp hp).2.2.2.2.2 h

/-! ### 2. Duplicate Slide-ID Detection (`List.Nodup`) -/

def hasDuplicate : List Nat → Bool
  | [] => false
  | x :: xs => xs.contains x || hasDuplicate xs

theorem hasDuplicate_nil : hasDuplicate [] = false := rfl

theorem hasDuplicate_cons_of_mem {x : Nat} {xs : List Nat} (h : x ∈ xs) :
    hasDuplicate (x :: xs) = true := by
  unfold hasDuplicate
  have hc : xs.contains x = true := List.contains_iff_mem.mpr h
  rw [hc]
  rfl

theorem nodup_of_hasDuplicate_false :
    ∀ {xs : List Nat}, hasDuplicate xs = false → xs.Nodup
  | [], _ => List.nodup_nil
  | x :: xs, h => by
    unfold hasDuplicate at h
    have ⟨hc, hrest⟩ := Bool.or_eq_false_iff.mp h
    refine List.nodup_cons.mpr ⟨?_, nodup_of_hasDuplicate_false hrest⟩
    intro hmem
    have : xs.contains x = true := List.contains_iff_mem.mpr hmem
    rw [this] at hc
    cases hc

theorem hasDuplicate_false_of_nodup :
    ∀ {xs : List Nat}, xs.Nodup → hasDuplicate xs = false
  | [], _ => rfl
  | x :: xs, h => by
    unfold hasDuplicate
    have ⟨hnmem, hrest⟩ := List.nodup_cons.mp h
    have hc : xs.contains x = false := by
      cases hcx : xs.contains x with
      | false => rfl
      | true => exact absurd (List.contains_iff_mem.mp hcx) hnmem
    rw [hc, hasDuplicate_false_of_nodup hrest]
    rfl

theorem hasDuplicate_false_iff_nodup (xs : List Nat) :
    hasDuplicate xs = false ↔ xs.Nodup :=
  ⟨nodup_of_hasDuplicate_false, hasDuplicate_false_of_nodup⟩

theorem append_fresh_preserves_nodup {x : Nat} {xs : List Nat}
    (hnd : xs.Nodup) (hfresh : x ∉ xs) :
    (x :: xs).Nodup :=
  List.nodup_cons.mpr ⟨hfresh, hnd⟩

/-! ### 3. Directed-Graph Reachability & Orphan-Appendix Closure -/

def stepNeighbors (edges : List (Nat × Nat)) (curr : List Nat) : List Nat :=
  curr ++ (edges.filter (fun e => curr.contains e.1)).map Prod.snd

def reachN : Nat → List (Nat × Nat) → List Nat → List Nat
  | 0, _, roots => roots
  | k + 1, edges, roots => stepNeighbors edges (reachN k edges roots)

def orphanAppendices (edges : List (Nat × Nat)) (roots apps : List Nat) (steps : Nat) : List Nat :=
  apps.filter (fun a => !(reachN steps edges roots).contains a)

theorem reachN_zero (edges : List (Nat × Nat)) (roots : List Nat) :
    reachN 0 edges roots = roots := rfl

theorem mem_stepNeighbors_left {edges : List (Nat × Nat)} {curr : List Nat} {x : Nat}
    (hx : x ∈ curr) : x ∈ stepNeighbors edges curr :=
  List.mem_append_left _ hx

theorem mem_stepNeighbors_of_edge {edges : List (Nat × Nat)} {curr : List Nat} {u v : Nat}
    (hu : u ∈ curr) (he : (u, v) ∈ edges) :
    v ∈ stepNeighbors edges curr := by
  unfold stepNeighbors
  apply List.mem_append_right
  apply List.mem_map.mpr
  refine ⟨(u, v), ?_, rfl⟩
  apply List.mem_filter.mpr
  exact ⟨he, List.contains_iff_mem.mpr hu⟩

theorem reachN_mono_succ (k : Nat) (edges : List (Nat × Nat)) (roots : List Nat) {x : Nat}
    (hx : x ∈ reachN k edges roots) :
    x ∈ reachN (k + 1) edges roots :=
  mem_stepNeighbors_left hx

theorem reachN_mono_steps {k1 k2 : Nat} (edges : List (Nat × Nat)) (roots : List Nat)
    (hle : k1 ≤ k2) {x : Nat} (hx : x ∈ reachN k1 edges roots) :
    x ∈ reachN k2 edges roots := by
  induction hle with
  | refl => exact hx
  | step _ ih => exact reachN_mono_succ _ edges roots ih

theorem mem_reachN_of_mem_roots (k : Nat) (edges : List (Nat × Nat)) (roots : List Nat)
    {r : Nat} (hr : r ∈ roots) :
    r ∈ reachN k edges roots :=
  reachN_mono_steps edges roots (Nat.zero_le k) hr

theorem mem_reachN_succ_of_edge (k : Nat) (edges : List (Nat × Nat)) (roots : List Nat)
    {u v : Nat} (hu : u ∈ reachN k edges roots) (he : (u, v) ∈ edges) :
    v ∈ reachN (k + 1) edges roots :=
  mem_stepNeighbors_of_edge hu he

/-- **Edge-Addition Monotonicity**: adding a reference edge never loses reachability. -/
theorem reachN_mono_edges :
    ∀ (k : Nat) (e : Nat × Nat) (edges : List (Nat × Nat)) (roots : List Nat) {x : Nat},
      x ∈ reachN k edges roots → x ∈ reachN k (e :: edges) roots
  | 0, _, _, _, _, hx => hx
  | k + 1, e, edges, roots, x, hx => by
    unfold reachN stepNeighbors at hx ⊢
    cases List.mem_append.mp hx with
    | inl hleft =>
      exact List.mem_append_left _ (reachN_mono_edges k e edges roots hleft)
    | inr hright =>
      apply List.mem_append_right
      rcases List.mem_map.mp hright with ⟨ed, hed, hfst⟩
      have ⟨hmem, hcontains⟩ := List.mem_filter.mp hed
      have hu : ed.1 ∈ reachN k edges roots := List.contains_iff_mem.mp hcontains
      have hu' : ed.1 ∈ reachN k (e :: edges) roots := reachN_mono_edges k e edges roots hu
      apply List.mem_map.mpr
      refine ⟨ed, ?_, hfst⟩
      apply List.mem_filter.mpr
      exact ⟨List.mem_cons_of_mem e hmem, List.contains_iff_mem.mpr hu'⟩

theorem mem_orphanAppendices_iff (edges : List (Nat × Nat)) (roots apps : List Nat)
    (steps : Nat) (a : Nat) :
    a ∈ orphanAppendices edges roots apps steps ↔
      a ∈ apps ∧ a ∉ reachN steps edges roots := by
  unfold orphanAppendices
  rw [List.mem_filter]
  constructor
  · rintro ⟨ha, hnot⟩
    refine ⟨ha, ?_⟩
    intro hmem
    have hc : (reachN steps edges roots).contains a = true := List.contains_iff_mem.mpr hmem
    rw [hc] at hnot
    cases hnot
  · rintro ⟨ha, hnmem⟩
    refine ⟨ha, ?_⟩
    cases hc : (reachN steps edges roots).contains a with
    | false => rfl
    | true => exact absurd (List.contains_iff_mem.mp hc) hnmem

theorem no_orphans_when_no_appendices (edges : List (Nat × Nat)) (roots : List Nat) (steps : Nat) :
    orphanAppendices edges roots [] steps = [] := rfl

theorem adding_edge_preserves_non_orphan (e : Nat × Nat) (edges : List (Nat × Nat))
    (roots apps : List Nat) (steps : Nat) {a : Nat}
    (hreach : a ∈ reachN steps edges roots) :
    a ∉ orphanAppendices (e :: edges) roots apps steps := by
  intro horph
  have hnot := (mem_orphanAppendices_iff (e :: edges) roots apps steps a).mp horph |>.2
  exact hnot (reachN_mono_edges steps e edges roots hreach)

end SlideStack.DeckIntegrity
