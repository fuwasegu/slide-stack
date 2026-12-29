/-!
# DF-QuAD & Epistemic Grounding Ceiling Formal Proofs (Layer 2)

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the core invariants in
`mcp/slide_logic/layer2_argument.py`:
  1. Noisy-OR aggregation bounds (`[0, 1]`) and monotonicity under new evidence.
  2. DF-QuAD raw combination bounds (`[0, 1]`), continuity at `S = A`, support monotonicity,
     and attack antitonicity.
  3. 2-hop rebuttal attenuation and claim strength recovery.
  4. Epistemic Grounding Ceiling: hypothesis-only support (`τ = 3/10`) can NEVER exceed
     `13/20 = 0.65 < 7/10 = 0.70`, no matter how many hypotheses are stacked.
  5. Ghost Attack injection (`τ = 7/10, w = 35/100`) never increases claim strength.
-/

namespace SlideStack.DFQuAD

def isUnit (x : Rat) : Prop := 0 ≤ x ∧ x ≤ 1

/-! ### Minimal pure-Std `Rat` order helpers -/

private theorem add_le_add_left_r {a b c : Rat} (h : a ≤ b) : c + a ≤ c + b := by
  rw [Rat.add_comm c a, Rat.add_comm c b]
  exact Rat.add_le_add_right.mpr h

private theorem le_of_sub_nonneg {a b : Rat} (h : 0 ≤ a - b) : b ≤ a := by
  have h1 := Rat.add_le_add_right (c := b).mpr h
  have hl : 0 + b = b := by grind
  have hr : (a - b) + b = a := by grind
  rwa [hl, hr] at h1

private theorem sub_nonneg_of_le {a b : Rat} (h : b ≤ a) : 0 ≤ a - b := by
  have h1 := Rat.add_le_add_right (c := -b).mpr h
  have hl : b + -b = 0 := by grind
  have hr : a + -b = a - b := by grind
  rwa [hl, hr] at h1

private theorem sub_nonneg_iff {a b : Rat} : 0 ≤ a - b ↔ b ≤ a :=
  ⟨le_of_sub_nonneg, sub_nonneg_of_le⟩

private theorem sub_le_sub_left_r {a b c : Rat} (h : b ≤ a) : c - a ≤ c - b := by
  have h1 : -a ≤ -b := Rat.neg_le_neg h
  have h2 := add_le_add_left_r (c := c) h1
  have hl : c + -a = c - a := by grind
  have hr : c + -b = c - b := by grind
  rwa [hl, hr] at h2

private theorem sub_le_sub_right_r {a b c : Rat} (h : a ≤ b) : a - c ≤ b - c := by
  have h1 := Rat.add_le_add_right (c := -c).mpr h
  have hl : a + -c = a - c := by grind
  have hr : b + -c = b - c := by grind
  rwa [hl, hr] at h1

private theorem mul_le_mul_nonneg_left {a b c : Rat} (hc : 0 ≤ c) (h : a ≤ b) :
    c * a ≤ c * b := by
  have hmul : 0 ≤ c * (b - a) := Rat.mul_nonneg hc (sub_nonneg_of_le h)
  have hdist : c * (b - a) = c * b - c * a := by grind
  rw [hdist] at hmul
  exact le_of_sub_nonneg hmul

private theorem mul_le_mul_nonneg_right {a b c : Rat} (hc : 0 ≤ c) (h : a ≤ b) :
    a * c ≤ b * c := by
  rw [Rat.mul_comm a c, Rat.mul_comm b c]
  exact mul_le_mul_nonneg_left hc h

private theorem le_add_of_nonneg {a b : Rat} (hb : 0 ≤ b) : a ≤ a + b := by
  have h := add_le_add_left_r (c := a) hb
  rwa [Rat.add_zero] at h

private theorem sub_le_self_r {a b : Rat} (hb : 0 ≤ b) : a - b ≤ a := by
  have hneg : -b ≤ 0 := by
    have := Rat.neg_le_neg hb
    have hz : -(0 : Rat) = 0 := by grind
    rwa [hz] at this
  have h := add_le_add_left_r (c := a) hneg
  have hl : a + -b = a - b := by grind
  rwa [hl, Rat.add_zero] at h

private theorem le_of_not_le_r {a b : Rat} (h : ¬ a ≤ b) : b ≤ a := by
  cases Rat.le_total (a := a) (b := b) with
  | inl hle => exact absurd hle h
  | inr hge => exact hge

private theorem lt_of_sub_pos {a b : Rat} (h : 0 < a - b) : b < a := by
  rw [Rat.lt_iff_le_and_ne] at h ⊢
  refine ⟨le_of_sub_nonneg h.1, ?_⟩
  intro heq
  apply h.2
  grind

private theorem mul_pos_r {a b : Rat} (ha : 0 < a) (hb : 0 < b) : 0 < a * b := by
  have hnn : 0 ≤ a * b := Rat.mul_nonneg (Rat.le_of_lt ha) (Rat.le_of_lt hb)
  rw [Rat.lt_iff_le_and_ne]
  refine ⟨hnn, ?_⟩
  intro heq
  cases Rat.mul_eq_zero.mp heq.symm with
  | inl ha0 => exact (Rat.lt_iff_le_and_ne.mp ha).2 ha0.symm
  | inr hb0 => exact (Rat.lt_iff_le_and_ne.mp hb).2 hb0.symm

private theorem one_sub_bounds {x : Rat} (hx : isUnit x) : isUnit (1 - x) :=
  ⟨sub_nonneg_of_le hx.2, sub_le_self_r hx.1⟩

private theorem mul_isUnit {a b : Rat} (ha : isUnit a) (hb : isUnit b) : isUnit (a * b) := by
  refine ⟨Rat.mul_nonneg ha.1 hb.1, ?_⟩
  have h1 : a * b ≤ 1 * b := mul_le_mul_nonneg_right hb.1 ha.2
  rw [Rat.one_mul] at h1
  exact Rat.le_trans h1 hb.2

private theorem diff_le_one {a b : Rat} (ha : isUnit a) (hb : isUnit b) : a - b ≤ 1 :=
  Rat.le_trans (sub_le_self_r hb.1) ha.2

private theorem zero_le_one_r : (0 : Rat) ≤ 1 := by
  grind

/-! ### Noisy-OR Aggregation -/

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

/-! ### DF-QuAD Combination Function -/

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

/-! ### 2-Hop Rebuttal Dynamics -/

/-- 2-hop rebuttal strictly attenuates any positive attack when rebuttal strength > 0. -/
theorem rebuttal_attenuates_attack (tauAtt wReb tauReb : Rat)
    (ht : 0 < tauAtt) (hw : 0 < wReb) (hr : 0 < tauReb) :
    dfquadRaw tauAtt 0 (wReb * tauReb) < tauAtt := by
  have hprod : 0 < wReb * tauReb := mul_pos_r hw hr
  have hnot : ¬ (wReb * tauReb ≤ 0) := fun hle =>
    (Rat.lt_iff_le_and_ne.mp hprod).2 (Rat.le_antisymm hle (Rat.le_of_lt hprod)).symm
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

/-! ### Epistemic Grounding Ceiling & Ghost Attack -/

/-- Epistemic Grounding Ceiling applied to a claim. -/
def dfquadCeiled (tauC s a maxRealTau : Rat) : Rat :=
  let raw := dfquadRaw tauC s a
  if a ≤ s then
    let ceil := tauC + (1 - tauC) * maxRealTau
    if ceil < raw then ceil else raw
  else
    raw

private theorem le_of_eq_rat {a b : Rat} (h : a = b) : a ≤ b := by
  rw [h]; exact Rat.le_refl

private theorem inv_nonneg_of_pos {x : Rat} (hx : 0 < x) : 0 ≤ x⁻¹ := by
  cases Rat.le_total (a := 0) (b := x⁻¹) with
  | inl h => exact h
  | inr hle =>
    have hprod : x * x⁻¹ ≤ x * 0 := by
      have hmul : 0 ≤ x * (0 - x⁻¹) := Rat.mul_nonneg (Rat.le_of_lt hx) (sub_nonneg_of_le hle)
      have hd : x * (0 - x⁻¹) = x * 0 - x * x⁻¹ := by grind
      rw [hd] at hmul
      exact le_of_sub_nonneg hmul
    have hne : x ≠ 0 := (Rat.lt_iff_le_and_ne.mp hx).2.symm
    rw [Rat.mul_inv_cancel x hne, Rat.mul_zero] at hprod
    exact absurd hprod (by decide)

private theorem divInt_nonneg {a b : Rat} (ha : 0 ≤ a) (hb : 0 < b) : 0 ≤ a / b := by
  rw [Rat.div_def]
  exact Rat.mul_nonneg ha (inv_nonneg_of_pos hb)

private theorem divInt_le_one {a b : Rat} (hab : a ≤ b) (hb : 0 < b) : a / b ≤ 1 := by
  rw [Rat.div_def]
  have h1 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hb) hab
  rwa [Rat.mul_inv_cancel b (Rat.lt_iff_le_and_ne.mp hb).2.symm] at h1

private theorem rat_div_le_div {a b c d : Rat} (hb : 0 < b) (hd : 0 < d)
    (h : a * d ≤ c * b) : a / b ≤ c / d := by
  have h1 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hb) h
  have h2 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hd) h1
  have hbne : b ≠ 0 := (Rat.lt_iff_le_and_ne.mp hb).2.symm
  have hdne : d ≠ 0 := (Rat.lt_iff_le_and_ne.mp hd).2.symm
  have hl : a * d * b⁻¹ * d⁻¹ = a / b := by
    rw [Rat.div_def]
    calc a * d * b⁻¹ * d⁻¹ = (d * d⁻¹) * (a * b⁻¹) := by grind
      _ = 1 * (a * b⁻¹) := by rw [Rat.mul_inv_cancel d hdne]
      _ = a * b⁻¹ := by rw [Rat.one_mul]
  have hr : c * b * b⁻¹ * d⁻¹ = c / d := by
    rw [Rat.div_def]
    calc c * b * b⁻¹ * d⁻¹ = (b * b⁻¹) * (c * d⁻¹) := by grind
      _ = 1 * (c * d⁻¹) := by rw [Rat.mul_inv_cancel b hbne]
      _ = c * d⁻¹ := by rw [Rat.one_mul]
  rwa [hl, hr] at h2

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
      exact divInt_nonneg (by decide) (by decide)
    have hhalf_le : Rat.divInt 1 2 ≤ Rat.divInt 13 20 := by
      rw [Rat.divInt_eq_div, Rat.divInt_eq_div]
      exact rat_div_le_div (by decide) (by decide) (by grind)
    have hnn : 0 ≤ Rat.divInt 1 2 * (a - s) := Rat.mul_nonneg hhalf_nn (sub_nonneg_of_le hal)
    exact Rat.le_trans (sub_le_self_r hnn) hhalf_le

/-- Ghost Attack (`τ = 7/10, w = 35/100`) never increases raw claim strength. -/
theorem ghost_attack_non_increasing (tauC s : Rat) (xs : List Rat)
    (htC : isUnit tauC) (hxs : ∀ x ∈ xs, isUnit x) :
    dfquadRaw tauC s (noisyOr ((Rat.divInt 7 10 * Rat.divInt 35 100) :: xs)) ≤
      dfquadRaw tauC s (noisyOr xs) := by
  have hg7 : isUnit (Rat.divInt 7 10) := by
    rw [Rat.divInt_eq_div]
    exact ⟨divInt_nonneg (by decide) (by decide), divInt_le_one (by decide) (by decide)⟩
  have hg35 : isUnit (Rat.divInt 35 100) := by
    rw [Rat.divInt_eq_div]
    exact ⟨divInt_nonneg (by decide) (by decide), divInt_le_one (by decide) (by decide)⟩
  have hg : isUnit (Rat.divInt 7 10 * Rat.divInt 35 100) := mul_isUnit hg7 hg35
  exact dfquadRaw_anti_attack tauC s (noisyOr xs)
    (noisyOr ((Rat.divInt 7 10 * Rat.divInt 35 100) :: xs))
    htC (noisyOr_mono_cons _ xs hg hxs)

end SlideStack.DFQuAD
