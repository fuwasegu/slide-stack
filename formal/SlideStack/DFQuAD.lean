import SlideStack.RatOrder

/-!
# DF-QuAD & Epistemic Grounding Ceiling Formal Proofs (Layer 2)

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the core invariants in
`mcp/slide_logic/layer2_argument.py`:
  1. Noisy-OR algebraic laws: `[0, 1]` bounds, monotonicity, identity, zero-weight
     pruning invariance, saturation, associative composition, permutation invariance,
     submodularity (diminishing returns), and union bound.
  2. DF-QuAD combination laws: `[0, 1]` bounds, continuity at `S = A`, boundary
     identities, bipolar support/attack duality, prior monotonicity, weak & strict
     monotonicity/antitonicity, and 1-Lipschitz stability.
  3. Full 2-hop QBAF graph evaluator (`AttackNode`, `evalGraphRaw`, `evalGraphCeiled`):
     bounds, permutation invariance under arbitrary reordering of supports/attacks,
     monotonic counterfactual soundness (adding rebuttal, adding support, removing
     attack, PoC claim calibration polarity flip), universal hypothesis-only epistemic
     ceiling (`≤ 13/20 < 7/10` for arbitrary lists), and ghost attack non-increase.
-/

namespace SlideStack.DFQuAD

open SlideStack.RatOrder

abbrev isUnit := RatOrder.isUnit

/-! ### Noisy-OR Aggregation & Algebraic Laws -/

/-- Multiplicative complement product: `∏ (1 - x_i)`. -/
def prodComplement : List Rat → Rat
  | [] => 1
  | x :: xs => (1 - x) * prodComplement xs

/-- Noisy-OR aggregation: `1 - ∏ (1 - x_i)`. -/
def noisyOr (xs : List Rat) : Rat :=
  1 - prodComplement xs

theorem prodComplement_bounds :
    ∀ xs : List Rat, (∀ x ∈ xs, isUnit x) → isUnit (prodComplement xs)
  | [], _ => ⟨zero_le_one_r, Rat.le_refl⟩
  | x :: xs, h => by
    have hx : isUnit x := h x List.mem_cons_self
    have hxs : isUnit (prodComplement xs) :=
      prodComplement_bounds xs (fun y hy => h y (List.mem_cons_of_mem x hy))
    exact mul_isUnit (one_sub_bounds hx) hxs

theorem noisyOr_bounds (xs : List Rat) (h : ∀ x ∈ xs, isUnit x) :
    isUnit (noisyOr xs) :=
  one_sub_bounds (prodComplement_bounds xs h)

theorem noisyOr_nil : noisyOr [] = 0 := by
  simp only [noisyOr, prodComplement]
  grind

theorem noisyOr_singleton (x : Rat) : noisyOr [x] = x := by
  simp only [noisyOr, prodComplement]
  grind

/-- Zero-weight evidence leaves Noisy-OR unchanged (noise pruning invariance). -/
theorem noisyOr_zero_cons (xs : List Rat) : noisyOr (0 :: xs) = noisyOr xs := by
  simp only [noisyOr, prodComplement]
  grind

/-- Certain evidence (`x = 1`) saturates Noisy-OR to `1` (absorption). -/
theorem noisyOr_one_cons (xs : List Rat) : noisyOr (1 :: xs) = 1 := by
  simp only [noisyOr, prodComplement]
  grind

theorem prodComplement_append :
    ∀ xs ys : List Rat, prodComplement (xs ++ ys) = prodComplement xs * prodComplement ys
  | [], ys => by
    simp only [List.nil_append, prodComplement]
    grind
  | x :: xs, ys => by
    simp only [List.cons_append, prodComplement, prodComplement_append xs ys]
    grind

/-- Associative / compositional decomposition of Noisy-OR over list concatenation. -/
theorem noisyOr_append (xs ys : List Rat) :
    noisyOr (xs ++ ys) = noisyOr [noisyOr xs, noisyOr ys] := by
  simp only [noisyOr, prodComplement, prodComplement_append xs ys]
  grind

theorem prodComplement_perm {xs ys : List Rat} (h : List.Perm xs ys) :
    prodComplement xs = prodComplement ys := by
  induction h with
  | nil => rfl
  | cons x _ ih => simp only [prodComplement, ih]
  | swap x y xs =>
    simp only [prodComplement]
    grind
  | trans _ _ ih1 ih2 => exact Eq.trans ih1 ih2

/-- Input ordering invariance: permuting evidence never changes Noisy-OR aggregation. -/
theorem noisyOr_perm {xs ys : List Rat} (h : List.Perm xs ys) :
    noisyOr xs = noisyOr ys := by
  simp only [noisyOr, prodComplement_perm h]

theorem prodComplement_filter_nonzero :
    ∀ xs : List Rat, prodComplement (xs.filter (fun x => x != 0)) = prodComplement xs
  | [] => rfl
  | x :: xs => by
    have ih := prodComplement_filter_nonzero xs
    by_cases h0 : x = 0
    · subst h0
      simp only [List.filter_cons, bne_self_eq_false, Bool.false_eq_true, ↓reduceIte,
        ih, prodComplement]
      grind
    · have hne : (x != 0) = true := bne_iff_ne.mpr h0
      simp only [List.filter_cons, hne, ↓reduceIte, prodComplement, ih]

/-- Exact zero-weight pruning invariance for arbitrary evidence lists. -/
theorem noisyOr_filter_nonzero (xs : List Rat) :
    noisyOr (xs.filter (fun x => x != 0)) = noisyOr xs := by
  simp only [noisyOr, prodComplement_filter_nonzero xs]

/-- Adding a new evidence term in `[0, 1]` never decreases Noisy-OR aggregation. -/
theorem noisyOr_mono_cons (x : Rat) (xs : List Rat)
    (hx : isUnit x) (hxs : ∀ y ∈ xs, isUnit y) :
    noisyOr xs ≤ noisyOr (x :: xs) := by
  have hp : isUnit (prodComplement xs) := prodComplement_bounds xs hxs
  have h1x : 1 - x ≤ 1 := (one_sub_bounds hx).2
  have hmul : (1 - x) * prodComplement xs ≤ prodComplement xs := by
    have h1 := mul_le_mul_nonneg_right hp.1 h1x
    rwa [Rat.one_mul] at h1
  exact sub_le_sub_left_r hmul

/-- Discrete concavity / diminishing returns (submodularity) of Noisy-OR:
    adding evidence `x` to a stronger evidence set yields a smaller marginal gain. -/
theorem noisyOr_submodular (x : Rat) (xs ys : List Rat)
    (hx : isUnit x) (hle : noisyOr xs ≤ noisyOr ys) :
    noisyOr (x :: ys) - noisyOr ys ≤ noisyOr (x :: xs) - noisyOr xs := by
  have hgain_x : noisyOr (x :: xs) - noisyOr xs = x * prodComplement xs := by
    simp only [noisyOr, prodComplement]
    grind
  have hgain_y : noisyOr (x :: ys) - noisyOr ys = x * prodComplement ys := by
    simp only [noisyOr, prodComplement]
    grind
  rw [hgain_x, hgain_y]
  have hp : prodComplement ys ≤ prodComplement xs := by
    simp only [noisyOr] at hle
    have h1 := sub_le_sub_left_r (c := 1) hle
    have hl : 1 - (1 - prodComplement ys) = prodComplement ys := by grind
    have hr : 1 - (1 - prodComplement xs) = prodComplement xs := by grind
    rwa [hl, hr] at h1
  exact mul_le_mul_nonneg_left hx.1 hp

/-- Union bound (Boole's inequality): Noisy-OR never exceeds the linear sum. -/
theorem noisyOr_le_sum :
    ∀ xs : List Rat, (∀ x ∈ xs, isUnit x) → noisyOr xs ≤ sumRat xs
  | [], _ => by
    simp only [noisyOr, prodComplement, sumRat]
    grind
  | x :: xs, h => by
    have hx : isUnit x := h x List.mem_cons_self
    have hxs_mem : ∀ y ∈ xs, isUnit y := fun y hy => h y (List.mem_cons_of_mem x hy)
    have ih : noisyOr xs ≤ sumRat xs := noisyOr_le_sum xs hxs_mem
    have hp : isUnit (prodComplement xs) := prodComplement_bounds xs hxs_mem
    have hstep : noisyOr (x :: xs) = x * prodComplement xs + noisyOr xs := by
      simp only [noisyOr, prodComplement]
      grind
    have hx_le : x * prodComplement xs ≤ x := by
      have h1 := mul_le_mul_nonneg_left hx.1 hp.2
      rwa [Rat.mul_one] at h1
    rw [hstep, sumRat_cons]
    exact add_le_add_r hx_le ih

/-! ### DF-QuAD Combination Function & Stability Laws -/

/-- DF-QuAD discontinuity-free combination function. -/
def dfquadRaw (tau s a : Rat) : Rat :=
  if a ≤ s then
    tau + (1 - tau) * (s - a)
  else
    tau - tau * (a - s)

theorem dfquadRaw_bounds (tau s a : Rat)
    (ht : isUnit tau) (hs : isUnit s) (ha : isUnit a) :
    isUnit (dfquadRaw tau s a) := by
  unfold dfquadRaw
  by_cases h : a ≤ s
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    have hdiff : isUnit (s - a) := ⟨sub_nonneg_of_le h, diff_le_one hs ha⟩
    have h1t : isUnit (1 - tau) := one_sub_bounds ht
    have hprod_nn : 0 ≤ (1 - tau) * (s - a) := Rat.mul_nonneg h1t.1 hdiff.1
    have hprod_le : (1 - tau) * (s - a) ≤ 1 - tau := by
      have h1 := mul_le_mul_nonneg_left h1t.1 hdiff.2
      rwa [Rat.mul_one] at h1
    refine ⟨Rat.le_trans ht.1 (le_add_of_nonneg hprod_nn), ?_⟩
    have hsum := add_le_add_left_r (c := tau) hprod_le
    have hcancel : tau + (1 - tau) = 1 := by grind
    rwa [hcancel] at hsum
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hal : s ≤ a := le_of_not_le_r h
    have hdiff : isUnit (a - s) := ⟨sub_nonneg_of_le hal, diff_le_one ha hs⟩
    have hprod_nn : 0 ≤ tau * (a - s) := Rat.mul_nonneg ht.1 hdiff.1
    have hprod_le : tau * (a - s) ≤ tau := by
      have h1 := mul_le_mul_nonneg_left ht.1 hdiff.2
      rwa [Rat.mul_one] at h1
    refine ⟨sub_nonneg_of_le hprod_le, Rat.le_trans (sub_le_self_r hprod_nn) ht.2⟩

/-- Both branches agree exactly at `S = A` (discontinuity-free balance point). -/
theorem dfquadRaw_continuous_at_balance (tau s : Rat) :
    tau + (1 - tau) * (s - s) = tau ∧ tau - tau * (s - s) = tau := by
  grind

theorem dfquadRaw_eq_tau_of_eq (tau s : Rat) :
    dfquadRaw tau s s = tau := by
  unfold dfquadRaw
  rw [ite_eq_left_iff.mpr (fun hn => absurd (Rat.le_refl (a := s)) hn)]
  grind

theorem dfquadRaw_zero_zero (tau : Rat) : dfquadRaw tau 0 0 = tau :=
  dfquadRaw_eq_tau_of_eq tau 0

theorem dfquadRaw_full_support (tau : Rat) : dfquadRaw tau 1 0 = 1 := by
  unfold dfquadRaw
  rw [ite_eq_left_iff.mpr (fun hn => absurd zero_le_one_r hn)]
  grind

theorem dfquadRaw_full_attack (tau : Rat) : dfquadRaw tau 0 1 = 0 := by
  unfold dfquadRaw
  have hnot : ¬ ((1 : Rat) ≤ 0) := by decide
  rw [ite_eq_right_iff.mpr (fun hp => absurd hp hnot)]
  grind

/-- Exact bipolar duality between support and attack under negation of prior strength. -/
theorem dfquadRaw_duality (tau s a : Rat) :
    1 - dfquadRaw tau s a = dfquadRaw (1 - tau) a s := by
  unfold dfquadRaw
  by_cases h1 : a ≤ s
  · by_cases h2 : s ≤ a
    · have heq : a = s := Rat.le_antisymm h1 h2
      subst heq
      rw [ite_eq_left_iff.mpr (fun hn => absurd (Rat.le_refl (a := a)) hn),
          ite_eq_left_iff.mpr (fun hn => absurd (Rat.le_refl (a := a)) hn)]
      grind
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
          ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
      grind
  · have h2 : s ≤ a := le_of_not_le_r h1
    rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
        ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    grind

/-- DF-QuAD is monotonically non-decreasing in the base score (prior) `τ`. -/
theorem dfquadRaw_mono_tau (tau1 tau2 s a : Rat)
    (hs : isUnit s) (ha : isUnit a) (hle : tau1 ≤ tau2) :
    dfquadRaw tau1 s a ≤ dfquadRaw tau2 s a := by
  unfold dfquadRaw
  by_cases h : a ≤ s
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn),
        ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    have hdiff_le : s - a ≤ 1 := diff_le_one hs ha
    have hfac : 0 ≤ 1 - (s - a) := sub_nonneg_of_le hdiff_le
    have hmul : 0 ≤ (1 - (s - a)) * (tau2 - tau1) :=
      Rat.mul_nonneg hfac (sub_nonneg_of_le hle)
    have heq : (tau2 + (1 - tau2) * (s - a)) - (tau1 + (1 - tau1) * (s - a)) =
        (1 - (s - a)) * (tau2 - tau1) := by grind
    apply le_of_sub_nonneg
    rwa [heq]
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h),
        ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hdiff_le : a - s ≤ 1 := diff_le_one ha hs
    have hfac : 0 ≤ 1 - (a - s) := sub_nonneg_of_le hdiff_le
    have hmul : 0 ≤ (1 - (a - s)) * (tau2 - tau1) :=
      Rat.mul_nonneg hfac (sub_nonneg_of_le hle)
    have heq : (tau2 - tau2 * (a - s)) - (tau1 - tau1 * (a - s)) =
        (1 - (a - s)) * (tau2 - tau1) := by grind
    apply le_of_sub_nonneg
    rwa [heq]

/-- DF-QuAD is monotonically non-decreasing in aggregate support `S`. -/
theorem dfquadRaw_mono_support (tau s1 s2 a : Rat)
    (ht : isUnit tau) (hle : s1 ≤ s2) :
    dfquadRaw tau s1 a ≤ dfquadRaw tau s2 a := by
  unfold dfquadRaw
  by_cases h1 : a ≤ s1
  · have h2 : a ≤ s2 := Rat.le_trans h1 hle
    rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
        ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    apply add_le_add_left_r
    exact mul_le_mul_nonneg_left (one_sub_bounds ht).1 (sub_le_sub_right_r hle)
  · by_cases h2 : a ≤ s2
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
      have hleft : tau - tau * (a - s1) ≤ tau :=
        sub_le_self_r (Rat.mul_nonneg ht.1 (sub_nonneg_of_le (le_of_not_le_r h1)))
      have hright : tau ≤ tau + (1 - tau) * (s2 - a) :=
        le_add_of_nonneg (Rat.mul_nonneg (one_sub_bounds ht).1 (sub_nonneg_of_le h2))
      exact Rat.le_trans hleft hright
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
      apply sub_le_sub_left_r
      exact mul_le_mul_nonneg_left ht.1 (sub_le_sub_left_r hle)

/-- DF-QuAD is monotonically non-increasing in aggregate attack `A`. -/
theorem dfquadRaw_anti_attack (tau s a1 a2 : Rat)
    (ht : isUnit tau) (hle : a1 ≤ a2) :
    dfquadRaw tau s a2 ≤ dfquadRaw tau s a1 := by
  unfold dfquadRaw
  by_cases h2 : a2 ≤ s
  · have h1 : a1 ≤ s := Rat.le_trans hle h2
    rw [ite_eq_left_iff.mpr (fun hn => absurd h2 hn),
        ite_eq_left_iff.mpr (fun hn => absurd h1 hn)]
    apply add_le_add_left_r
    exact mul_le_mul_nonneg_left (one_sub_bounds ht).1 (sub_le_sub_left_r hle)
  · by_cases h1 : a1 ≤ s
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h2),
          ite_eq_left_iff.mpr (fun hn => absurd h1 hn)]
      have hleft : tau - tau * (a2 - s) ≤ tau :=
        sub_le_self_r (Rat.mul_nonneg ht.1 (sub_nonneg_of_le (le_of_not_le_r h2)))
      have hright : tau ≤ tau + (1 - tau) * (s - a1) :=
        le_add_of_nonneg (Rat.mul_nonneg (one_sub_bounds ht).1 (sub_nonneg_of_le h1))
      exact Rat.le_trans hleft hright
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h2),
          ite_eq_right_iff.mpr (fun hp => absurd hp h1)]
      apply sub_le_sub_left_r
      exact mul_le_mul_nonneg_left ht.1 (sub_le_sub_right_r hle)

/-- Strict monotonicity in support whenever `τ ∈ (0, 1)`. -/
theorem dfquadRaw_strict_mono_support (tau s1 s2 a : Rat)
    (ht0 : 0 < tau) (ht1 : tau < 1) (hlt : s1 < s2) :
    dfquadRaw tau s1 a < dfquadRaw tau s2 a := by
  have h1t : 0 < 1 - tau := sub_pos_of_lt ht1
  unfold dfquadRaw
  by_cases h1 : a ≤ s1
  · have h2 : a ≤ s2 := Rat.le_trans h1 (Rat.le_of_lt hlt)
    rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
        ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    apply lt_of_sub_pos
    have heq : (tau + (1 - tau) * (s2 - a)) - (tau + (1 - tau) * (s1 - a)) =
        (1 - tau) * (s2 - s1) := by grind
    rw [heq]
    exact mul_pos_r h1t (sub_pos_of_lt hlt)
  · by_cases h2 : a ≤ s2
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
      have hlt_tau : tau - tau * (a - s1) < tau := by
        apply lt_of_sub_pos
        have heq : tau - (tau - tau * (a - s1)) = tau * (a - s1) := by grind
        rw [heq]
        exact mul_pos_r ht0 (sub_pos_of_lt (lt_of_not_le_r h1))
      have hle_tau : tau ≤ tau + (1 - tau) * (s2 - a) :=
        le_add_of_nonneg (Rat.mul_nonneg (Rat.le_of_lt h1t) (sub_nonneg_of_le h2))
      exact lt_of_lt_of_le_r hlt_tau hle_tau
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
      apply lt_of_sub_pos
      have heq : (tau - tau * (a - s2)) - (tau - tau * (a - s1)) =
          tau * (s2 - s1) := by grind
      rw [heq]
      exact mul_pos_r ht0 (sub_pos_of_lt hlt)

/-- Strict antitonicity in attack whenever `τ ∈ (0, 1)`. -/
theorem dfquadRaw_strict_anti_attack (tau s a1 a2 : Rat)
    (ht0 : 0 < tau) (ht1 : tau < 1) (hlt : a1 < a2) :
    dfquadRaw tau s a2 < dfquadRaw tau s a1 := by
  have hdual1 := dfquadRaw_duality tau s a1
  have hdual2 := dfquadRaw_duality tau s a2
  have h1t0 : 0 < 1 - tau := sub_pos_of_lt ht1
  have h1t1 : 1 - tau < 1 := by
    apply lt_of_sub_pos
    have heq : 1 - (1 - tau) = tau := by grind
    rwa [heq]
  have hstrict : dfquadRaw (1 - tau) a1 s < dfquadRaw (1 - tau) a2 s :=
    dfquadRaw_strict_mono_support (1 - tau) a1 a2 s h1t0 h1t1 hlt
  rw [← hdual1, ← hdual2] at hstrict
  apply lt_of_sub_pos
  have heq : dfquadRaw tau s a1 - dfquadRaw tau s a2 =
      (1 - dfquadRaw tau s a2) - (1 - dfquadRaw tau s a1) := by grind
  rw [heq]
  exact sub_pos_of_lt hstrict

/-- 1-Lipschitz stability in support: small perturbations in `S` cannot amplify. -/
theorem dfquadRaw_lipschitz_support (tau s1 s2 a : Rat)
    (ht : isUnit tau) (hle : s1 ≤ s2) :
    dfquadRaw tau s2 a - dfquadRaw tau s1 a ≤ s2 - s1 := by
  have h1t : isUnit (1 - tau) := one_sub_bounds ht
  unfold dfquadRaw
  by_cases h1 : a ≤ s1
  · have h2 : a ≤ s2 := Rat.le_trans h1 hle
    rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
        ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    have heq : (tau + (1 - tau) * (s2 - a)) - (tau + (1 - tau) * (s1 - a)) =
        (1 - tau) * (s2 - s1) := by grind
    rw [heq]
    have hm := mul_le_mul_nonneg_right (sub_nonneg_of_le hle) h1t.2
    rwa [Rat.one_mul] at hm
  · by_cases h2 : a ≤ s2
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
      have heq : (tau + (1 - tau) * (s2 - a)) - (tau - tau * (a - s1)) =
          (1 - tau) * (s2 - a) + tau * (a - s1) := by grind
      rw [heq]
      have hpart1 : (1 - tau) * (s2 - a) ≤ s2 - a := by
        have hm := mul_le_mul_nonneg_right (sub_nonneg_of_le h2) h1t.2
        rwa [Rat.one_mul] at hm
      have hpart2 : tau * (a - s1) ≤ a - s1 := by
        have hm := mul_le_mul_nonneg_right (sub_nonneg_of_le (le_of_not_le_r h1)) ht.2
        rwa [Rat.one_mul] at hm
      have hsum := add_le_add_r hpart1 hpart2
      have hsplit : (s2 - a) + (a - s1) = s2 - s1 := by grind
      rwa [hsplit] at hsum
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
      have heq : (tau - tau * (a - s2)) - (tau - tau * (a - s1)) =
          tau * (s2 - s1) := by grind
      rw [heq]
      have hm := mul_le_mul_nonneg_right (sub_nonneg_of_le hle) ht.2
      rwa [Rat.one_mul] at hm

/-- 1-Lipschitz stability in attack: small perturbations in `A` cannot amplify. -/
theorem dfquadRaw_lipschitz_attack (tau s a1 a2 : Rat)
    (ht : isUnit tau) (hle : a1 ≤ a2) :
    dfquadRaw tau s a1 - dfquadRaw tau s a2 ≤ a2 - a1 := by
  have heq : dfquadRaw tau s a1 - dfquadRaw tau s a2 =
      dfquadRaw (1 - tau) a2 s - dfquadRaw (1 - tau) a1 s := by
    rw [← dfquadRaw_duality tau s a2, ← dfquadRaw_duality tau s a1]
    grind
  rw [heq]
  exact dfquadRaw_lipschitz_support (1 - tau) a1 a2 s (one_sub_bounds ht) hle

/-! ### 2-Hop Rebuttal Dynamics -/

/-- 2-hop rebuttal strictly attenuates any positive attack when rebuttal strength > 0. -/
theorem rebuttal_attenuates_attack (tauAtt wReb tauReb : Rat)
    (ht : 0 < tauAtt) (hw : 0 < wReb) (hr : 0 < tauReb) :
    dfquadRaw tauAtt 0 (wReb * tauReb) < tauAtt := by
  have hprod : 0 < wReb * tauReb := mul_pos_r hw hr
  have hnot : ¬ (wReb * tauReb ≤ 0) := not_le_of_lt_r hprod
  unfold dfquadRaw
  rw [ite_eq_right_iff.mpr (fun hp => absurd hp hnot)]
  have hsub0 : wReb * tauReb - 0 = wReb * tauReb := by grind
  rw [hsub0]
  have hdec : 0 < tauAtt * (wReb * tauReb) := mul_pos_r ht hprod
  apply lt_of_sub_pos
  have heq : tauAtt - (tauAtt - tauAtt * (wReb * tauReb)) = tauAtt * (wReb * tauReb) := by grind
  rwa [heq]

/-- 2-hop rebuttal never decreases claim strength (weakening an attack strengthens the claim). -/
theorem rebuttal_recovers_claim (tauC sC wAtt tauAtt wReb tauReb : Rat)
    (htC : isUnit tauC) (htA : isUnit tauAtt) (hwA : 0 ≤ wAtt)
    (hwr : 0 ≤ wReb * tauReb) :
    dfquadRaw tauC sC (wAtt * tauAtt) ≤
      dfquadRaw tauC sC (wAtt * dfquadRaw tauAtt 0 (wReb * tauReb)) := by
  have h_att_le : dfquadRaw tauAtt 0 (wReb * tauReb) ≤ tauAtt := by
    unfold dfquadRaw
    by_cases hle : wReb * tauReb ≤ 0
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)]
      have h0 : wReb * tauReb = 0 := Rat.le_antisymm hle hwr
      rw [h0]
      have : tauAtt + (1 - tauAtt) * (0 - 0) = tauAtt := by grind
      rw [this]
      exact Rat.le_refl
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hle)]
      have hsub0 : wReb * tauReb - 0 = wReb * tauReb := by grind
      rw [hsub0]
      exact sub_le_self_r (Rat.mul_nonneg htA.1 hwr)
  exact dfquadRaw_anti_attack tauC sC _ _ htC (mul_le_mul_nonneg_left hwA h_att_le)

/-! ### Full 2-Hop QBAF Graph Semantics & Counterfactual Theorems -/

/-- Weighted contribution `w * τ` of a single edge. -/
def edgeContrib (e : Rat × Rat) : Rat := e.1 * e.2

/-- A valid edge has both weight `w` and base score `τ` in `[0, 1]`. -/
def validEdge (e : Rat × Rat) : Prop := isUnit e.1 ∧ isUnit e.2

/-- A 2-hop attack node with its own base score, attack weight, and incoming rebuttals. -/
structure AttackNode where
  tau : Rat
  weight : Rat
  rebuttals : List (Rat × Rat)

def AttackNode.valid (n : AttackNode) : Prop :=
  isUnit n.tau ∧ isUnit n.weight ∧ ∀ e ∈ n.rebuttals, validEdge e

/-- Effective attack contribution after aggregating incoming 2-hop rebuttals via Noisy-OR. -/
def evalAttackNode (att : AttackNode) : Rat :=
  let r := noisyOr (att.rebuttals.map edgeContrib)
  att.weight * dfquadRaw att.tau 0 r

/-- Raw DF-QuAD evaluation of a claim node with supports and 2-hop attacks. -/
def evalGraphRaw (tauC : Rat) (sups : List (Rat × Rat)) (atts : List AttackNode) : Rat :=
  let s := noisyOr (sups.map edgeContrib)
  let a := noisyOr (atts.map evalAttackNode)
  dfquadRaw tauC s a

/-- Maximum base score `τ` among all direct supports (0 when no supports exist). -/
def maxSupportTau : List (Rat × Rat) → Rat
  | [] => 0
  | e :: es => ratMax e.2 (maxSupportTau es)

/-- Epistemic Grounding Ceiling applied to a raw score. -/
def dfquadCeiled (tauC s a maxRealTau : Rat) : Rat :=
  let raw := dfquadRaw tauC s a
  if a ≤ s then
    let ceil := tauC + (1 - tauC) * maxRealTau
    if ceil < raw then ceil else raw
  else
    raw

/-- Full ceiled DF-QuAD evaluation of a 2-hop QBAF claim graph. -/
def evalGraphCeiled (tauC : Rat) (sups : List (Rat × Rat)) (atts : List AttackNode) : Rat :=
  let s := noisyOr (sups.map edgeContrib)
  let a := noisyOr (atts.map evalAttackNode)
  dfquadCeiled tauC s a (maxSupportTau sups)

theorem evalAttackNode_bounds (att : AttackNode) (h : att.valid) :
    isUnit (evalAttackNode att) := by
  have hrebs : ∀ x ∈ att.rebuttals.map edgeContrib, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨e, he, rfl⟩
    exact mul_isUnit (h.2.2 e he).1 (h.2.2 e he).2
  have hr : isUnit (noisyOr (att.rebuttals.map edgeContrib)) := noisyOr_bounds _ hrebs
  have hd : isUnit (dfquadRaw att.tau 0 (noisyOr (att.rebuttals.map edgeContrib))) :=
    dfquadRaw_bounds att.tau 0 _ h.1 ⟨Rat.le_refl, zero_le_one_r⟩ hr
  exact mul_isUnit h.2.1 hd

theorem evalGraphRaw_bounds (tauC : Rat) (sups : List (Rat × Rat)) (atts : List AttackNode)
    (htC : isUnit tauC)
    (hsups : ∀ e ∈ sups, validEdge e)
    (hatts : ∀ n ∈ atts, n.valid) :
    isUnit (evalGraphRaw tauC sups atts) := by
  have hs_mem : ∀ x ∈ sups.map edgeContrib, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨e, he, rfl⟩
    exact mul_isUnit (hsups e he).1 (hsups e he).2
  have ha_mem : ∀ x ∈ atts.map evalAttackNode, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨n, hn, rfl⟩
    exact evalAttackNode_bounds n (hatts n hn)
  exact dfquadRaw_bounds tauC _ _ htC (noisyOr_bounds _ hs_mem) (noisyOr_bounds _ ha_mem)

/-- Permuting supports and attacks leaves raw DF-QuAD graph strength strictly invariant. -/
theorem evalGraphRaw_perm_invariance (tauC : Rat)
    {sups1 sups2 : List (Rat × Rat)} {atts1 atts2 : List AttackNode}
    (hs : List.Perm sups1 sups2) (ha : List.Perm atts1 atts2) :
    evalGraphRaw tauC sups1 atts1 = evalGraphRaw tauC sups2 atts2 := by
  unfold evalGraphRaw
  rw [noisyOr_perm (hs.map edgeContrib), noisyOr_perm (ha.map evalAttackNode)]

theorem maxSupportTau_perm {sups1 sups2 : List (Rat × Rat)} (h : List.Perm sups1 sups2) :
    maxSupportTau sups1 = maxSupportTau sups2 := by
  induction h with
  | nil => rfl
  | cons e _ ih => simp only [maxSupportTau, ih]
  | swap e1 e2 es =>
    simp only [maxSupportTau]
    have assoc_swap (a b c : Rat) : ratMax a (ratMax b c) = ratMax b (ratMax a c) := by
      apply Rat.le_antisymm
      · exact ratMax_le _ _ _
          (Rat.le_trans (le_ratMax_left a c) (le_ratMax_right b _))
          (ratMax_le _ _ _ (le_ratMax_left b _)
            (Rat.le_trans (le_ratMax_right a c) (le_ratMax_right b _)))
      · exact ratMax_le _ _ _
          (Rat.le_trans (le_ratMax_left b c) (le_ratMax_right a _))
          (ratMax_le _ _ _ (le_ratMax_left a _)
            (Rat.le_trans (le_ratMax_right b c) (le_ratMax_right a _)))
    exact assoc_swap e2.2 e1.2 (maxSupportTau es)
  | trans _ _ ih1 ih2 => exact Eq.trans ih1 ih2

/-- Full ceiled graph evaluation is strictly invariant under any permutation of inputs. -/
theorem evalGraphCeiled_perm_invariance (tauC : Rat)
    {sups1 sups2 : List (Rat × Rat)} {atts1 atts2 : List AttackNode}
    (hs : List.Perm sups1 sups2) (ha : List.Perm atts1 atts2) :
    evalGraphCeiled tauC sups1 atts1 = evalGraphCeiled tauC sups2 atts2 := by
  unfold evalGraphCeiled
  rw [noisyOr_perm (hs.map edgeContrib),
      noisyOr_perm (ha.map evalAttackNode),
      maxSupportTau_perm hs]

/-- Counterfactual soundness: adding a valid support never decreases claim strength. -/
theorem counterfactual_add_support_nonneg (tauC : Rat) (sup : Rat × Rat)
    (sups : List (Rat × Rat)) (atts : List AttackNode)
    (htC : isUnit tauC) (hsup : validEdge sup) (hsups : ∀ e ∈ sups, validEdge e) :
    evalGraphRaw tauC sups atts ≤ evalGraphRaw tauC (sup :: sups) atts := by
  unfold evalGraphRaw
  have hs_mem : ∀ x ∈ sups.map edgeContrib, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨e, he, rfl⟩
    exact mul_isUnit (hsups e he).1 (hsups e he).2
  have hmono : noisyOr (sups.map edgeContrib) ≤ noisyOr ((sup :: sups).map edgeContrib) :=
    noisyOr_mono_cons (edgeContrib sup) (sups.map edgeContrib)
      (mul_isUnit hsup.1 hsup.2) hs_mem
  exact dfquadRaw_mono_support tauC _ _ _ htC hmono

/-- Counterfactual soundness: removing an attack never decreases claim strength. -/
theorem counterfactual_remove_attack_nonneg (tauC : Rat) (sups : List (Rat × Rat))
    (att : AttackNode) (atts : List AttackNode)
    (htC : isUnit tauC) (hatt : att.valid) (hatts : ∀ n ∈ atts, n.valid) :
    evalGraphRaw tauC sups (att :: atts) ≤ evalGraphRaw tauC sups atts := by
  unfold evalGraphRaw
  have ha_mem : ∀ x ∈ atts.map evalAttackNode, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨n, hn, rfl⟩
    exact evalAttackNode_bounds n (hatts n hn)
  have hmono : noisyOr (atts.map evalAttackNode) ≤ noisyOr ((att :: atts).map evalAttackNode) :=
    noisyOr_mono_cons (evalAttackNode att) (atts.map evalAttackNode)
      (evalAttackNode_bounds att hatt) ha_mem
  exact dfquadRaw_anti_attack tauC _ _ _ htC hmono

/-- Counterfactual soundness: adding a valid rebuttal to any attack never decreases `σ_raw(C)`. -/
theorem counterfactual_add_rebuttal_nonneg (tauC : Rat) (sups : List (Rat × Rat))
    (att : AttackNode) (reb : Rat × Rat) (atts : List AttackNode)
    (htC : isUnit tauC) (hatt : att.valid) (hreb : validEdge reb)
    (hatts : ∀ n ∈ atts, n.valid) :
    evalGraphRaw tauC sups (att :: atts) ≤
      evalGraphRaw tauC sups ({ att with rebuttals := reb :: att.rebuttals } :: atts) := by
  have hr_mem : ∀ x ∈ att.rebuttals.map edgeContrib, isUnit x := by
    intro x hx
    rcases List.mem_map.mp hx with ⟨e, he, rfl⟩
    exact mul_isUnit (hatt.2.2 e he).1 (hatt.2.2 e he).2
  have hr_le : noisyOr (att.rebuttals.map edgeContrib) ≤
      noisyOr ((reb :: att.rebuttals).map edgeContrib) :=
    noisyOr_mono_cons (edgeContrib reb) (att.rebuttals.map edgeContrib)
      (mul_isUnit hreb.1 hreb.2) hr_mem
  have hatt_le : evalAttackNode { att with rebuttals := reb :: att.rebuttals } ≤
      evalAttackNode att := by
    unfold evalAttackNode
    dsimp only
    exact mul_le_mul_nonneg_left hatt.2.1.1
      (dfquadRaw_anti_attack att.tau 0 _ _ hatt.1 hr_le)
  have htail_bounds : isUnit (prodComplement (atts.map evalAttackNode)) := by
    apply prodComplement_bounds
    intro x hx
    rcases List.mem_map.mp hx with ⟨n, hn, rfl⟩
    exact evalAttackNode_bounds n (hatts n hn)
  have hA_le : noisyOr (({ att with rebuttals := reb :: att.rebuttals } :: atts).map evalAttackNode) ≤
      noisyOr ((att :: atts).map evalAttackNode) := by
    simp only [List.map_cons, noisyOr, prodComplement]
    apply sub_le_sub_left_r
    exact mul_le_mul_nonneg_right htail_bounds.1 (sub_le_sub_left_r hatt_le)
  exact dfquadRaw_anti_attack tauC _ _ _ htC hA_le

/-- PoC Claim Calibration theorem: flipping an unrebutted attack into a support
    never decreases raw claim strength. -/
theorem counterfactual_claim_calibration_flip (tauC : Rat)
    (sups : List (Rat × Rat)) (att : AttackNode) (atts : List AttackNode)
    (htC : isUnit tauC) (hatt : att.valid) (hunreb : att.rebuttals = [])
    (hsups : ∀ e ∈ sups, validEdge e) (hatts : ∀ n ∈ atts, n.valid) :
    evalGraphRaw tauC sups (att :: atts) ≤
      evalGraphRaw tauC ((att.weight, att.tau) :: sups) atts := by
  have h1 := counterfactual_remove_attack_nonneg tauC sups att atts htC hatt hatts
  have h2 := counterfactual_add_support_nonneg tauC (att.weight, att.tau) sups atts
    htC ⟨hatt.2.1, hatt.1⟩ hsups
  have _ := hunreb
  exact Rat.le_trans h1 h2

/-! ### Epistemic Grounding Ceiling & Ghost Attack -/

theorem maxSupportTau_le_of_forall :
    ∀ (sups : List (Rat × Rat)) (bound : Rat),
      0 ≤ bound → (∀ e ∈ sups, e.2 ≤ bound) → maxSupportTau sups ≤ bound
  | [], _, hb, _ => hb
  | e :: es, bound, hb, h =>
    ratMax_le e.2 (maxSupportTau es) bound
      (h e List.mem_cons_self)
      (maxSupportTau_le_of_forall es bound hb (fun y hy => h y (List.mem_cons_of_mem e hy)))

/-- Core soundness theorem:
    With claim prior `τ(C) = 1/2` and hypothesis-only evidence (`τ_max = 3/10`),
    stacking arbitrarily many hypotheses NEVER reaches the pass threshold `7/10`. -/
theorem epistemic_ceiling_blocks_hypothesis_only (s a : Rat) :
    dfquadCeiled (Rat.divInt 1 2) s a (Rat.divInt 3 10) ≤ Rat.divInt 13 20 ∧
      Rat.divInt 13 20 < Rat.divInt 7 10 := by
  refine ⟨?_, by decide⟩
  have hceil_eq : Rat.divInt 1 2 + (1 - Rat.divInt 1 2) * Rat.divInt 3 10 = Rat.divInt 13 20 := by
    rw [Rat.divInt_eq_div, Rat.divInt_eq_div, Rat.divInt_eq_div]
    simp only [Rat.div_def]
    grind
  unfold dfquadCeiled
  by_cases h : a ≤ s
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    dsimp only
    rw [hceil_eq]
    by_cases hgt : Rat.divInt 13 20 < dfquadRaw (Rat.divInt 1 2) s a
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hgt hn)]
      exact Rat.le_refl
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hgt)]
      cases Rat.le_total (a := dfquadRaw (Rat.divInt 1 2) s a) (b := Rat.divInt 13 20) with
      | inl hle => exact hle
      | inr hge =>
        by_cases heq : Rat.divInt 13 20 = dfquadRaw (Rat.divInt 1 2) s a
        · rw [← heq]; exact Rat.le_refl
        · exact absurd (Rat.lt_iff_le_and_ne.mpr ⟨hge, heq⟩) hgt
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    unfold dfquadRaw
    rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hal : s ≤ a := le_of_not_le_r h
    have hhalf_nn : 0 ≤ Rat.divInt 1 2 := by
      rw [Rat.divInt_eq_div]
      exact div_nonneg_r (by decide) (by decide)
    have hhalf_le : Rat.divInt 1 2 ≤ Rat.divInt 13 20 := by
      rw [Rat.divInt_eq_div, Rat.divInt_eq_div]
      exact rat_div_le_div (by decide) (by decide) (by grind)
    have hnn : 0 ≤ Rat.divInt 1 2 * (a - s) := Rat.mul_nonneg hhalf_nn (sub_nonneg_of_le hal)
    exact Rat.le_trans (sub_le_self_r hnn) hhalf_le

/-- Universal list-level Epistemic Grounding Ceiling soundness theorem:
    for ANY list of hypothesis-only supports (`τ ≤ 3/10`) and ANY list of attacks,
    full graph evaluation stays strictly below `7/10` (`≤ 13/20 < 7/10`). -/
theorem epistemic_ceiling_universal_hypothesis
    (sups : List (Rat × Rat)) (atts : List AttackNode)
    (hsups : ∀ e ∈ sups, e.2 ≤ Rat.divInt 3 10) :
    evalGraphCeiled (Rat.divInt 1 2) sups atts ≤ Rat.divInt 13 20 ∧
      Rat.divInt 13 20 < Rat.divInt 7 10 := by
  have h3_nn : 0 ≤ Rat.divInt 3 10 := by
    rw [Rat.divInt_eq_div]
    exact div_nonneg_r (by decide) (by decide)
  have hmax : maxSupportTau sups ≤ Rat.divInt 3 10 :=
    maxSupportTau_le_of_forall sups (Rat.divInt 3 10) h3_nn hsups
  have hmono_ceil : ∀ s a : Rat,
      dfquadCeiled (Rat.divInt 1 2) s a (maxSupportTau sups) ≤
        dfquadCeiled (Rat.divInt 1 2) s a (Rat.divInt 3 10) := by
    intro s a
    unfold dfquadCeiled
    by_cases h : a ≤ s
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn),
          ite_eq_left_iff.mpr (fun hn => absurd h hn)]
      dsimp only
      have h1h_nn : 0 ≤ 1 - Rat.divInt 1 2 := by
        have : (1 : Rat) - Rat.divInt 1 2 = Rat.divInt 1 2 := by
          simp only [Rat.divInt_eq_div, Rat.div_def]; grind
        rw [this, Rat.divInt_eq_div]
        exact div_nonneg_r (by decide) (by decide)
      have hc_le : Rat.divInt 1 2 + (1 - Rat.divInt 1 2) * maxSupportTau sups ≤
          Rat.divInt 1 2 + (1 - Rat.divInt 1 2) * Rat.divInt 3 10 :=
        add_le_add_left_r (mul_le_mul_nonneg_left h1h_nn hmax)
      have hmin_eq : ∀ c raw : Rat, (if c < raw then c else raw) = ratMin c raw := by
        intro c raw
        unfold ratMin
        by_cases hlt : c < raw
        · rw [ite_eq_left_iff.mpr (fun hn => absurd hlt hn),
              ite_eq_left_iff.mpr (fun hn => absurd (Rat.le_of_lt hlt) hn)]
        · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hlt)]
          by_cases hle : c ≤ raw
          · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)]
            have heq : c = raw := by
              by_cases hne : c = raw
              · exact hne
              · exact absurd (Rat.lt_iff_le_and_ne.mpr ⟨hle, hne⟩) hlt
            exact heq.symm
          · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hle)]
      rw [hmin_eq, hmin_eq]
      exact ratMin_le_ratMin hc_le Rat.le_refl
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h),
          ite_eq_right_iff.mpr (fun hp => absurd hp h)]
      exact Rat.le_refl
  have hbase := epistemic_ceiling_blocks_hypothesis_only
    (noisyOr (sups.map edgeContrib)) (noisyOr (atts.map evalAttackNode))
  refine ⟨Rat.le_trans ?_ hbase.1, hbase.2⟩
  exact hmono_ceil (noisyOr (sups.map edgeContrib)) (noisyOr (atts.map evalAttackNode))

/-- Ghost Attack (`τ = 7/10, w = 35/100`) never increases raw claim strength. -/
theorem ghost_attack_non_increasing (tauC s : Rat) (xs : List Rat)
    (htC : isUnit tauC) (hxs : ∀ x ∈ xs, isUnit x) :
    dfquadRaw tauC s (noisyOr ((Rat.divInt 7 10 * Rat.divInt 35 100) :: xs)) ≤
      dfquadRaw tauC s (noisyOr xs) := by
  have hg7 : isUnit (Rat.divInt 7 10) := by
    rw [Rat.divInt_eq_div]
    exact ⟨div_nonneg_r (by decide) (by decide), div_le_one_r (by decide) (by decide)⟩
  have hg35 : isUnit (Rat.divInt 35 100) := by
    rw [Rat.divInt_eq_div]
    exact ⟨div_nonneg_r (by decide) (by decide), div_le_one_r (by decide) (by decide)⟩
  have hg : isUnit (Rat.divInt 7 10 * Rat.divInt 35 100) := mul_isUnit hg7 hg35
  exact dfquadRaw_anti_attack tauC s (noisyOr xs)
    (noisyOr ((Rat.divInt 7 10 * Rat.divInt 35 100) :: xs))
    htC (noisyOr_mono_cons _ xs hg hxs)

/-- Graph-level Ghost Attack theorem: prepending an unrebutted Ghost Attack node
    never increases full 2-hop graph evaluation. -/
theorem ghost_attack_graph_non_increasing (tauC : Rat)
    (sups : List (Rat × Rat)) (atts : List AttackNode)
    (htC : isUnit tauC) (hatts : ∀ n ∈ atts, n.valid) :
    evalGraphRaw tauC sups
      ({ tau := Rat.divInt 7 10, weight := Rat.divInt 35 100, rebuttals := [] } :: atts) ≤
    evalGraphRaw tauC sups atts := by
  have hg7 : isUnit (Rat.divInt 7 10) := by
    rw [Rat.divInt_eq_div]
    exact ⟨div_nonneg_r (by decide) (by decide), div_le_one_r (by decide) (by decide)⟩
  have hg35 : isUnit (Rat.divInt 35 100) := by
    rw [Rat.divInt_eq_div]
    exact ⟨div_nonneg_r (by decide) (by decide), div_le_one_r (by decide) (by decide)⟩
  have hghost_valid : ({ tau := Rat.divInt 7 10, weight := Rat.divInt 35 100, rebuttals := [] } : AttackNode).valid :=
    ⟨hg7, hg35, fun _ h => nomatch h⟩
  exact counterfactual_remove_attack_nonneg tauC sups _ atts htC hghost_valid hatts

end SlideStack.DFQuAD
