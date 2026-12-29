import SlideStack.RatOrder
import SlideStack.DeckArgument

/-!
# Exact Minimal Argument Fix Search Proofs (Layer 2 Branch-and-Bound)

Pure Lean 4 (NO Mathlib) exact proofs of the core invariants in
`mcp/slide_logic/layer2_fix_search.py`:
  1. Fix subsets & positive costs (`FixItem`, `FixSubseq`, `fixCost`, `allPosCost`):
       - Linearity over append, subsequence cost monotonicity, positivity of nonempty sets.
       - Strict cost drop on any proper subsequence under positive costs.
  2. Polarized monotonicity & Branch-and-Bound pruning soundness (`MonotoneEval`):
       - Root feasibility completeness (`root_unfixable_complete`).
       - Monotone subtree upper-bound pruning (`ub_prune_sound`).
       - Budget-filtered upper-bound pruning (`budget_filtered_ub_prune_sound`).
  3. Exact minimum-cost search (`minPassCost`):
       - Constructive soundness (`minPassCost_achievable`).
       - Global cost optimality (`minPassCost_le_any_passing`).
       - Completeness of `none` (`minPassCost_none_iff_unfixable`).
       - Inclusion-minimality corollary (`minCost_implies_subset_minimal`).
  4. Signed-path parity & bipolar transmission bridge (`PathSign`, `composeSign`, `bipolarDelta_mono`).
-/

namespace SlideStack.DeckFixSearch

open SlideStack.RatOrder
open SlideStack.DeckArgument

/-! ### 1. Fix Items, Subsequences & Positive Costs -/

structure FixItem where
  id : Nat
  cost : Nat

inductive FixSubseq : List FixItem → List FixItem → Prop where
  | nil : FixSubseq [] []
  | skip (x : FixItem) {ys xs : List FixItem} : FixSubseq ys xs → FixSubseq ys (x :: xs)
  | take (x : FixItem) {ys xs : List FixItem} : FixSubseq ys xs → FixSubseq (x :: ys) (x :: xs)

def fixCost : List FixItem → Nat
  | [] => 0
  | x :: xs => x.cost + fixCost xs

def allPosCost (xs : List FixItem) : Prop :=
  ∀ x, x ∈ xs → 0 < x.cost

theorem fixCost_nil : fixCost [] = 0 := rfl

theorem fixCost_cons (x : FixItem) (xs : List FixItem) :
    fixCost (x :: xs) = x.cost + fixCost xs := rfl

theorem fixCost_append (xs ys : List FixItem) :
    fixCost (xs ++ ys) = fixCost xs + fixCost ys := by
  induction xs with
  | nil => simp [fixCost]
  | cons x xs ih => simp [fixCost, ih, Nat.add_assoc]

theorem mem_of_subseq {x : FixItem} :
    ∀ {ys xs : List FixItem}, FixSubseq ys xs → x ∈ ys → x ∈ xs
  | _, _, .nil, h => h
  | y, _ :: _, .skip _ hsub, hx => List.mem_cons_of_mem _ (mem_of_subseq hsub hx)
  | _, _ :: _, .take _ hsub, hx => by
    cases hx with
    | head => exact List.Mem.head _
    | tail _ ht => exact List.mem_cons_of_mem _ (mem_of_subseq hsub ht)

theorem fixCost_subseq_le :
    ∀ {ys xs : List FixItem}, FixSubseq ys xs → fixCost ys ≤ fixCost xs
  | _, _, .nil => Nat.le_refl 0
  | _, x :: xs, .skip _ hsub =>
    Nat.le_trans (fixCost_subseq_le hsub) (by simp [fixCost])
  | _, x :: xs, .take _ hsub => by
    have ih := fixCost_subseq_le hsub
    simp only [fixCost]; omega

theorem length_subseq_le :
    ∀ {ys xs : List FixItem}, FixSubseq ys xs → ys.length ≤ xs.length
  | _, _, .nil => Nat.le_refl 0
  | _, _ :: _, .skip _ hsub => Nat.le_trans (length_subseq_le hsub) (Nat.le_succ _)
  | _, _ :: _, .take _ hsub => Nat.succ_le_succ (length_subseq_le hsub)

theorem fixCost_pos_of_nonempty {x : FixItem} {xs : List FixItem}
    (hpos : allPosCost (x :: xs)) : 0 < fixCost (x :: xs) := by
  have hx : 0 < x.cost := hpos x (List.Mem.head _)
  simp only [fixCost]; omega

theorem fixCost_strict_proper_subseq :
    ∀ {ys xs : List FixItem}, FixSubseq ys xs → allPosCost xs → ys.length < xs.length →
      fixCost ys < fixCost xs
  | _, _, .nil, _, hlt => by simp at hlt
  | ys, x :: xs, .skip _ hsub, hpos, _ => by
    have hx : 0 < x.cost := hpos x (List.Mem.head _)
    have hle : fixCost ys ≤ fixCost xs := fixCost_subseq_le hsub
    simp only [fixCost]; omega
  | x :: ys, _ :: xs, .take _ hsub, hpos, hlt => by
    have hpos' : allPosCost xs := fun z hz => hpos z (List.mem_cons_of_mem _ hz)
    have hlt' : ys.length < xs.length := by simp only [List.length_cons] at hlt; omega
    have ih := fixCost_strict_proper_subseq hsub hpos' hlt'
    simp only [fixCost]; omega

/-! ### 2. Polarized Monotonicity & Branch-and-Bound Pruning Soundness -/

/-- Monotonicity predicate: adding more candidate fixes never lowers target strength. -/
def MonotoneEval (eval : List FixItem → Rat) : Prop :=
  ∀ s₁ s₂ : List FixItem, (∀ x, x ∈ s₁ → x ∈ s₂) → eval s₁ ≤ eval s₂

private theorem lt_of_le_lt_r {a b c : Rat} (h1 : a ≤ b) (h2 : b < c) : a < c := by
  grind

private theorem lt_of_not_le_r {a b : Rat} (h : ¬(a ≤ b)) : b < a := by
  grind

private theorem not_le_of_lt_r {a b : Rat} (h : a < b) : ¬(b ≤ a) := by
  grind

/-- **Root Unfixability Completeness**: if even the full candidate set fails `th`,
    no subset can ever reach `th`. -/
theorem root_unfixable_complete {eval : List FixItem → Rat} (hmono : MonotoneEval eval)
    {allFixes s : List FixItem} {th : Rat}
    (hfull : eval allFixes < th) (hsub : FixSubseq s allFixes) : eval s < th :=
  lt_of_le_lt_r (hmono s allFixes (fun _ hx => mem_of_subseq hsub hx)) hfull

/-- **Subtree Upper-Bound Pruning Soundness**: if `sel ++ rem` fails `th`,
    every extension `sel ++ ext` (`ext ⊆ rem`) also fails `th`. -/
theorem ub_prune_sound {eval : List FixItem → Rat} (hmono : MonotoneEval eval)
    {sel rem ext : List FixItem} {th : Rat}
    (hub : eval (sel ++ rem) < th) (hsub : FixSubseq ext rem) : eval (sel ++ ext) < th := by
  have hmem : ∀ x, x ∈ sel ++ ext → x ∈ sel ++ rem := fun x hx => by
    rcases List.mem_append.mp hx with hl | hr
    · exact List.mem_append_left _ hl
    · exact List.mem_append_right _ (mem_of_subseq hsub hr)
  exact lt_of_le_lt_r (hmono _ _ hmem) hub

/-- **Budget-Filtered Upper-Bound Pruning Soundness**: omitting remaining candidates whose
    individual cost exceeds `budget - fixCost sel` preserves exact pruning soundness
    for every budget-feasible extension. -/
theorem budget_filtered_ub_prune_sound {eval : List FixItem → Rat} (hmono : MonotoneEval eval)
    {sel rem ext : List FixItem} {budget : Nat} {th : Rat}
    (hsub : FixSubseq ext rem)
    (hbud : fixCost (sel ++ ext) ≤ budget)
    (hub : eval (sel ++ rem.filter (fun f => decide (fixCost sel + f.cost ≤ budget))) < th) :
    eval (sel ++ ext) < th := by
  have hmem : ∀ x, x ∈ sel ++ ext →
      x ∈ sel ++ rem.filter (fun f => decide (fixCost sel + f.cost ≤ budget)) := fun x hx => by
    rcases List.mem_append.mp hx with hl | hr
    · exact List.mem_append_left _ hl
    · apply List.mem_append_right
      apply List.mem_filter.mpr
      refine ⟨mem_of_subseq hsub hr, ?_⟩
      have hsingle : x.cost ≤ fixCost ext := by
        clear hsub hub hbud hx
        induction ext with
        | nil => cases hr
        | cons y ys ih =>
          cases hr with
          | head => simp [fixCost]
          | tail _ ht =>
            have hle := ih ht
            simp only [fixCost]; omega
      rw [fixCost_append] at hbud
      exact decide_eq_true (by omega)
  exact lt_of_le_lt_r (hmono _ _ hmem) hub

/-! ### 3. Exact Minimum-Cost Search & Inclusion-Minimality -/

def optMin : Option Nat → Option Nat → Option Nat
  | none, b => b
  | a, none => a
  | some x, some y => some (Nat.min x y)

theorem optMin_eq_none_iff (a b : Option Nat) :
    optMin a b = none ↔ a = none ∧ b = none := by
  cases a <;> cases b <;> simp [optMin]

theorem optMin_le_left {a b : Option Nat} {x y : Nat}
    (hopt : optMin a b = some x) (ha : a = some y) : x ≤ y := by
  subst ha
  cases b with
  | none => simp [optMin] at hopt; omega
  | some z => simp [optMin, Nat.min_def] at hopt; split at hopt <;> omega

theorem optMin_le_right {a b : Option Nat} {x y : Nat}
    (hopt : optMin a b = some x) (hb : b = some y) : x ≤ y := by
  subst hb
  cases a with
  | none => simp [optMin] at hopt; omega
  | some z => simp [optMin, Nat.min_def] at hopt; split at hopt <;> omega

/-- Exact recursive specification of the minimum total cost among passing extensions of `sel`. -/
def minPassCost (eval : List FixItem → Rat) (th : Rat) (sel : List FixItem) : List FixItem → Option Nat
  | [] => if th ≤ eval sel then some (fixCost sel) else none
  | x :: xs => optMin (minPassCost eval th sel xs) (minPassCost eval th (sel ++ [x]) xs)

/-- **Soundness (Achievability)**: if `minPassCost` returns `some c`, there exists a
    passing extension `ext ⊆ rem` with exact total cost `c`. -/
theorem minPassCost_achievable (eval : List FixItem → Rat) (th : Rat) :
    ∀ (rem sel : List FixItem) (c : Nat),
      minPassCost eval th sel rem = some c →
      ∃ ext : List FixItem, FixSubseq ext rem ∧ th ≤ eval (sel ++ ext) ∧ fixCost (sel ++ ext) = c
  | [], sel, c, h => by
    simp only [minPassCost] at h
    by_cases hle : th ≤ eval sel
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)] at h
      have hc : fixCost sel = c := Option.some.inj h
      exact ⟨[], .nil, by simpa using hle, by simpa using hc⟩
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hle)] at h
      cases h
  | x :: xs, sel, c, h => by
    simp only [minPassCost] at h
    cases hl : minPassCost eval th sel xs with
    | none =>
      cases hr : minPassCost eval th (sel ++ [x]) xs with
      | none => rw [hl, hr] at h; simp [optMin] at h
      | some cr =>
        rw [hl, hr] at h
        have hcr : cr = c := Option.some.inj h
        have ⟨ext, hsub, hpass, hcost⟩ := minPassCost_achievable eval th xs (sel ++ [x]) cr hr
        refine ⟨x :: ext, .take x hsub, ?_, ?_⟩
        · simpa [List.append_assoc] using hpass
        · have : fixCost (sel ++ x :: ext) = fixCost ((sel ++ [x]) ++ ext) := by simp [List.append_assoc]
          rw [this, hcost, hcr]
    | some cl =>
      cases hr : minPassCost eval th (sel ++ [x]) xs with
      | none =>
        rw [hl, hr] at h
        have hcl : cl = c := Option.some.inj h
        have ⟨ext, hsub, hpass, hcost⟩ := minPassCost_achievable eval th xs sel cl hl
        exact ⟨ext, .skip x hsub, hpass, by rw [hcost, hcl]⟩
      | some cr =>
        rw [hl, hr] at h
        simp only [optMin, Nat.min_def] at h
        by_cases hcmp : cl ≤ cr
        · rw [ite_eq_left_iff.mpr (fun hn => absurd hcmp hn)] at h
          have hcl : cl = c := Option.some.inj h
          have ⟨ext, hsub, hpass, hcost⟩ := minPassCost_achievable eval th xs sel cl hl
          exact ⟨ext, .skip x hsub, hpass, by rw [hcost, hcl]⟩
        · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hcmp)] at h
          have hcr : cr = c := Option.some.inj h
          have ⟨ext, hsub, hpass, hcost⟩ := minPassCost_achievable eval th xs (sel ++ [x]) cr hr
          refine ⟨x :: ext, .take x hsub, ?_, ?_⟩
          · simpa [List.append_assoc] using hpass
          · have : fixCost (sel ++ x :: ext) = fixCost ((sel ++ [x]) ++ ext) := by simp [List.append_assoc]
            rw [this, hcost, hcr]

theorem minPassCost_ne_none_of_passing (eval : List FixItem → Rat) (th : Rat) :
    ∀ {ext rem : List FixItem} (sel : List FixItem),
      FixSubseq ext rem → th ≤ eval (sel ++ ext) → minPassCost eval th sel rem ≠ none
  | [], [], sel, .nil, hpass => by
    simp only [List.append_nil] at hpass
    simp [minPassCost, ite_eq_left_iff.mpr (fun hn => absurd hpass hn)]
  | ext, x :: xs, sel, .skip _ hsub, hpass => by
    intro hn
    simp only [minPassCost] at hn
    exact minPassCost_ne_none_of_passing eval th sel hsub hpass ((optMin_eq_none_iff _ _).mp hn).1
  | x :: ext, _ :: xs, sel, .take _ hsub, hpass => by
    intro hn
    simp only [minPassCost] at hn
    exact minPassCost_ne_none_of_passing eval th (sel ++ [x]) hsub
      (by simpa [List.append_assoc] using hpass) ((optMin_eq_none_iff _ _).mp hn).2

/-- **Global Optimality**: if `minPassCost` returns `some c`, every passing extension has cost ≥ `c`. -/
theorem minPassCost_le_any_passing (eval : List FixItem → Rat) (th : Rat) :
    ∀ {ext rem : List FixItem} (sel : List FixItem) {c : Nat},
      FixSubseq ext rem →
      th ≤ eval (sel ++ ext) →
      minPassCost eval th sel rem = some c →
      c ≤ fixCost (sel ++ ext)
  | [], [], sel, c, .nil, hpass, h => by
    simp only [List.append_nil] at hpass ⊢
    simp only [minPassCost, ite_eq_left_iff.mpr (fun hn => absurd hpass hn)] at h
    have hc : fixCost sel = c := Option.some.inj h
    omega
  | ext, x :: xs, sel, c, .skip _ hsub, hpass, h => by
    simp only [minPassCost] at h
    cases hl : minPassCost eval th sel xs with
    | none => exact absurd hl (minPassCost_ne_none_of_passing eval th sel hsub hpass)
    | some cl =>
      have hle : c ≤ cl := optMin_le_left h hl
      have hih : cl ≤ fixCost (sel ++ ext) := minPassCost_le_any_passing eval th sel hsub hpass hl
      exact Nat.le_trans hle hih
  | x :: ext, _ :: xs, sel, c, .take _ hsub, hpass, h => by
    simp only [minPassCost] at h
    have hpass' : th ≤ eval ((sel ++ [x]) ++ ext) := by simpa [List.append_assoc] using hpass
    cases hr : minPassCost eval th (sel ++ [x]) xs with
    | none => exact absurd hr (minPassCost_ne_none_of_passing eval th (sel ++ [x]) hsub hpass')
    | some cr =>
      have hle : c ≤ cr := optMin_le_right h hr
      have hih : cr ≤ fixCost ((sel ++ [x]) ++ ext) :=
        minPassCost_le_any_passing eval th (sel ++ [x]) hsub hpass' hr
      have heq : fixCost (sel ++ x :: ext) = fixCost ((sel ++ [x]) ++ ext) := by simp [List.append_assoc]
      rw [heq]
      exact Nat.le_trans hle hih

/-- **Unfixable Completeness**: `minPassCost` returns `none` iff NO extension reaches `th`. -/
theorem minPassCost_none_iff_unfixable (eval : List FixItem → Rat) (th : Rat) :
    ∀ (rem sel : List FixItem),
      minPassCost eval th sel rem = none ↔
      ∀ ext : List FixItem, FixSubseq ext rem → eval (sel ++ ext) < th
  | [], sel => by
    constructor
    · intro h ext hsub
      cases hsub
      simp only [List.append_nil]
      simp only [minPassCost] at h
      by_cases hle : th ≤ eval sel
      · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)] at h; cases h
      · exact lt_of_not_le_r hle
    · intro hall
      have hlt : eval sel < th := by simpa using hall [] .nil
      have hnot : ¬(th ≤ eval sel) := not_le_of_lt_r hlt
      simp only [minPassCost, ite_eq_right_iff.mpr (fun hp => absurd hp hnot)]
  | x :: xs, sel => by
    rw [minPassCost, optMin_eq_none_iff,
        minPassCost_none_iff_unfixable eval th xs sel,
        minPassCost_none_iff_unfixable eval th xs (sel ++ [x])]
    constructor
    · intro ⟨hl, hr⟩ ext hsub
      cases hsub with
      | skip _ hs => exact hl _ hs
      | take _ hs => simpa [List.append_assoc] using hr _ hs
    · intro hall
      refine ⟨fun ext hs => hall ext (.skip x hs), fun ext hs => ?_⟩
      simpa [List.append_assoc] using hall (x :: ext) (.take x hs)

/-- **Inclusion-Minimality Corollary**: under positive fix costs, any optimal-cost passing
    subset has NO proper subsequence that also passes `th`. -/
theorem minCost_implies_subset_minimal {eval : List FixItem → Rat} {th : Rat}
    {allFixes opt proper : List FixItem} {c : Nat}
    (hopt : minPassCost eval th [] allFixes = some c)
    (hcost : fixCost opt = c)
    (hpos : allPosCost opt)
    (hsub_all : FixSubseq proper allFixes)
    (hsub_opt : FixSubseq proper opt)
    (hproper : proper.length < opt.length) :
    eval proper < th := by
  by_cases hpass0 : th ≤ eval proper
  · have hpass : th ≤ eval ([] ++ proper) := by simpa using hpass0
    have hle : c ≤ fixCost proper := by
      simpa using minPassCost_le_any_passing eval th [] hsub_all hpass hopt
    have hlt : fixCost proper < fixCost opt := fixCost_strict_proper_subseq hsub_opt hpos hproper
    omega
  · exact lt_of_not_le_r hpass0

/-! ### 4. Signed-Path Parity & Bipolar Monotonicity Bridge -/

inductive PathSign where
  | pos
  | neg
  deriving DecidableEq

def composeSign : PathSign → PathSign → PathSign
  | .pos, s => s
  | .neg, .pos => .neg
  | .neg, .neg => .pos

theorem composeSign_pos_left (s : PathSign) : composeSign .pos s = s := rfl

theorem composeSign_pos_right (s : PathSign) : composeSign s .pos = s := by
  cases s <;> rfl

theorem composeSign_neg_invol (s : PathSign) : composeSign .neg (composeSign .neg s) = s := by
  cases s <;> rfl

theorem composeSign_assoc (a b c : PathSign) :
    composeSign (composeSign a b) c = composeSign a (composeSign b c) := by
  cases a <;> cases b <;> cases c <;> rfl

/-- `bipolarDelta σ = 2σ - 1` is strictly order-preserving on all rationals. -/
theorem bipolarDelta_mono {s₁ s₂ : Rat} (h : s₁ ≤ s₂) :
    bipolarDelta s₁ ≤ bipolarDelta s₂ := by
  simp only [bipolarDelta]
  apply le_of_sub_nonneg
  have heq : (2 * s₂ - 1) - (2 * s₁ - 1) = 2 * (s₂ - s₁) := by grind
  rw [heq]
  exact Rat.mul_nonneg (by decide : (0 : Rat) ≤ 2) (sub_nonneg_of_le h)

end SlideStack.DeckFixSearch
