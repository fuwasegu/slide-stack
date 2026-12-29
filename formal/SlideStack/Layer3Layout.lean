/-!
# Layer 3 Spatial Solver & Typography Invariants Formal Proofs

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the hard guarantees in
`mcp/slide_logic/layer3_schema.py` and `mcp/slide_logic/layer3_solver.py`:
  1. `clamp_body_font_px` always maps into `[8.8px, 12.0px]`, i.e. `[6.6pt, 9.0pt]`.
  2. `clamp_rect` always produces a rectangle strictly inside `[0, 1280] × [0, 720]`
     with minimum size `1 × 1`.
  3. 1D water-filling allocation preserves total budget and satisfies every minimum
     when feasible; proportional scaling preserves total budget when infeasible.
  4. Shrink-to-Fit row height capping always respects the `maxRowH` upper bound.
-/

namespace SlideStack.Layer3Layout

def ratMin (a b : Rat) : Rat := if a ≤ b then a else b
def ratMax (a b : Rat) : Rat := if b ≤ a then a else b

private theorem le_of_not_le_r {a b : Rat} (h : ¬ a ≤ b) : b ≤ a := by
  cases Rat.le_total (a := a) (b := b) with
  | inl hle => exact absurd hle h
  | inr hge => exact hge

theorem ratMin_le_left (a b : Rat) : ratMin a b ≤ a := by
  unfold ratMin
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact Rat.le_refl
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact le_of_not_le_r h

theorem ratMin_le_right (a b : Rat) : ratMin a b ≤ b := by
  unfold ratMin
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact Rat.le_refl

theorem le_ratMax_left (a b : Rat) : a ≤ ratMax a b := by
  unfold ratMax
  by_cases h : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact Rat.le_refl
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact le_of_not_le_r h

theorem le_ratMax_right (a b : Rat) : b ≤ ratMax a b := by
  unfold ratMax
  by_cases h : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact Rat.le_refl

theorem ratMax_le (a b c : Rat) (ha : a ≤ c) (hb : b ≤ c) : ratMax a b ≤ c := by
  unfold ratMax
  by_cases h : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact ha
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact hb

private theorem mul_le_mul_nonneg_right_r {a b c : Rat} (hc : 0 ≤ c) (h : a ≤ b) :
    a * c ≤ b * c := by
  have hsub : 0 ≤ b - a := by
    have h1 := Rat.add_le_add_right (c := -a).mpr h
    have hl : a + -a = 0 := by grind
    have hr : b + -a = b - a := by grind
    rwa [hl, hr] at h1
  have hmul : 0 ≤ (b - a) * c := Rat.mul_nonneg hsub hc
  have hdist : (b - a) * c = b * c - a * c := by grind
  rw [hdist] at hmul
  have h1 := Rat.add_le_add_right (c := a * c).mpr hmul
  have hl : 0 + a * c = a * c := by grind
  have hr : (b * c - a * c) + a * c = b * c := by grind
  rwa [hl, hr] at h1

/-- `clamp_body_font_px`: clamps body font size to `[8.8, 12.0]` px (`[44/5, 12]`). -/
def clampBodyFontPx (px : Rat) : Rat :=
  ratMax (Rat.divInt 44 5) (ratMin 12 px)

theorem clamp_body_font_pt_bounds (px : Rat) :
    Rat.divInt 33 5 ≤ clampBodyFontPx px * Rat.divInt 3 4 ∧
      clampBodyFontPx px * Rat.divInt 3 4 ≤ 9 := by
  have hlo : Rat.divInt 44 5 ≤ clampBodyFontPx px := le_ratMax_left _ _
  have hhi : clampBodyFontPx px ≤ 12 :=
    ratMax_le _ _ _ (by decide) (ratMin_le_left _ _)
  have hpt_lo : Rat.divInt 44 5 * Rat.divInt 3 4 ≤ clampBodyFontPx px * Rat.divInt 3 4 :=
    mul_le_mul_nonneg_right_r (by decide) hlo
  have hpt_hi : clampBodyFontPx px * Rat.divInt 3 4 ≤ 12 * Rat.divInt 3 4 :=
    mul_le_mul_nonneg_right_r (by decide) hhi
  have heq_lo : Rat.divInt 44 5 * Rat.divInt 3 4 = Rat.divInt 33 5 := by
    simp only [Rat.divInt_eq_div, Rat.div_def]; grind
  have heq_hi : (12 : Rat) * Rat.divInt 3 4 = 9 := by
    simp only [Rat.divInt_eq_div, Rat.div_def]; grind
  rw [heq_lo] at hpt_lo
  rw [heq_hi] at hpt_hi
  exact ⟨hpt_lo, hpt_hi⟩

/-- Canvas bounds matching `CANVAS_W = 1280`, `CANVAS_H = 720`. -/
def canvasW : Rat := 1280
def canvasH : Rat := 720

structure Rect where
  x : Rat
  y : Rat
  w : Rat
  h : Rat

def clampRect (r : Rect) : Rect :=
  let x' := ratMax 0 (ratMin (canvasW - 1) r.x)
  let y' := ratMax 0 (ratMin (canvasH - 1) r.y)
  let w' := ratMax 1 (ratMin (canvasW - x') r.w)
  let h' := ratMax 1 (ratMin (canvasH - y') r.h)
  { x := x', y := y', w := w', h := h' }

private theorem one_le_sub_of_le_sub_one {a c : Rat} (h : a ≤ c - 1) : 1 ≤ c - a := by
  have h1 := Rat.add_le_add_right (c := -a).mpr h
  have h2 := Rat.add_le_add_right (c := 1).mpr h1
  have hl : (a + -a) + 1 = 1 := by grind
  have hr : ((c - 1) + -a) + 1 = c - a := by grind
  rwa [hl, hr] at h2

theorem clamp_rect_inside_canvas (r : Rect) :
    let c := clampRect r
    0 ≤ c.x ∧ 0 ≤ c.y ∧ 1 ≤ c.w ∧ 1 ≤ c.h ∧
      c.x + c.w ≤ canvasW ∧ c.y + c.h ≤ canvasH := by
  dsimp only [clampRect]
  have hx0 : 0 ≤ ratMax 0 (ratMin (canvasW - 1) r.x) := le_ratMax_left _ _
  have hx1 : ratMax 0 (ratMin (canvasW - 1) r.x) ≤ canvasW - 1 :=
    ratMax_le _ _ _ (by unfold canvasW; grind) (ratMin_le_left _ _)
  have hy0 : 0 ≤ ratMax 0 (ratMin (canvasH - 1) r.y) := le_ratMax_left _ _
  have hy1 : ratMax 0 (ratMin (canvasH - 1) r.y) ≤ canvasH - 1 :=
    ratMax_le _ _ _ (by unfold canvasH; grind) (ratMin_le_left _ _)
  have hw1 : 1 ≤ ratMax 1 (ratMin (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) r.w) :=
    le_ratMax_left _ _
  have hw2 : ratMax 1 (ratMin (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) r.w) ≤
      canvasW - ratMax 0 (ratMin (canvasW - 1) r.x) :=
    ratMax_le _ _ _ (one_le_sub_of_le_sub_one hx1) (ratMin_le_left _ _)
  have hh1 : 1 ≤ ratMax 1 (ratMin (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) r.h) :=
    le_ratMax_left _ _
  have hh2 : ratMax 1 (ratMin (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) r.h) ≤
      canvasH - ratMax 0 (ratMin (canvasH - 1) r.y) :=
    ratMax_le _ _ _ (one_le_sub_of_le_sub_one hy1) (ratMin_le_left _ _)
  refine ⟨hx0, hy0, hw1, hh1, ?_, ?_⟩
  · have hsum := Rat.add_le_add_right (c := ratMax 0 (ratMin (canvasW - 1) r.x)).mpr hw2
    have hr : (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) +
        ratMax 0 (ratMin (canvasW - 1) r.x) = canvasW := by grind
    rw [hr, Rat.add_comm] at hsum
    exact hsum
  · have hsum := Rat.add_le_add_right (c := ratMax 0 (ratMin (canvasH - 1) r.y)).mpr hh2
    have hr : (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) +
        ratMax 0 (ratMin (canvasH - 1) r.y) = canvasH := by grind
    rw [hr, Rat.add_comm] at hsum
    exact hsum

/-- Sum of a list of rationals. -/
def sumRat : List Rat → Rat
  | [] => 0
  | x :: xs => x + sumRat xs

theorem sumRat_map_mul (xs : List Rat) (k : Rat) :
    sumRat (xs.map (fun x => x * k)) = sumRat xs * k := by
  induction xs with
  | nil => simp [sumRat]
  | cons x xs ih =>
    simp only [List.map_cons, sumRat, ih, Rat.add_mul]

theorem sumRat_zipWith_waterfill :
    ∀ (mins weights : List Rat) (extra wSum : Rat),
      mins.length = weights.length →
      sumRat (List.zipWith (fun m w => m + extra * (w / wSum)) mins weights) =
        sumRat mins + extra * (sumRat weights / wSum)
  | [], [], extra, wSum, _ => by
    simp only [List.zipWith_nil_left, sumRat, Rat.div_def]
    grind
  | m :: ms, w :: ws, extra, wSum, hlen => by
    simp only [List.length_cons, Nat.succ.injEq] at hlen
    have ih := sumRat_zipWith_waterfill ms ws extra wSum hlen
    simp only [List.zipWith_cons_cons, sumRat, Rat.div_def]
    grind

/-- Water-filling allocation (feasible branch) sums exactly to `total`. -/
theorem allocate1D_feasible_sum (mins weights : List Rat) (total : Rat)
    (hlen : mins.length = weights.length)
    (hwPos : 0 < sumRat weights) :
    sumRat (List.zipWith (fun m w => m + (total - sumRat mins) * (w / sumRat weights)) mins weights) = total := by
  have h := sumRat_zipWith_waterfill mins weights (total - sumRat mins) (sumRat weights) hlen
  have hne : sumRat weights ≠ 0 := (Rat.lt_iff_le_and_ne.mp hwPos).2.symm
  rw [h, Rat.div_def, Rat.mul_inv_cancel _ hne, Rat.mul_one]
  grind

/-- Proportional scaling (infeasible branch) preserves total budget exactly. -/
theorem allocate1D_infeasible_sum (mins : List Rat) (total : Rat)
    (hmPos : 0 < sumRat mins) :
    sumRat (mins.map (fun m => m * (total / sumRat mins))) = total := by
  rw [sumRat_map_mul]
  have hne : sumRat mins ≠ 0 := (Rat.lt_iff_le_and_ne.mp hmPos).2.symm
  rw [Rat.div_def, ← Rat.mul_assoc, Rat.mul_comm (sumRat mins) total,
      Rat.mul_assoc, Rat.mul_inv_cancel _ hne, Rat.mul_one]

/-- Positive rational has non-negative inverse. -/
private theorem inv_nonneg_of_pos {x : Rat} (hx : 0 < x) : 0 ≤ x⁻¹ := by
  cases Rat.le_total (a := 0) (b := x⁻¹) with
  | inl h => exact h
  | inr hle =>
    have hprod : x * x⁻¹ ≤ x * 0 := by
      have hsub : 0 ≤ 0 - x⁻¹ := by
        have h1 := Rat.add_le_add_right (c := -x⁻¹).mpr hle
        have hl : x⁻¹ + -x⁻¹ = 0 := by grind
        have hr : 0 + -x⁻¹ = 0 - x⁻¹ := by grind
        rwa [hl, hr] at h1
      have hmul : 0 ≤ x * (0 - x⁻¹) := Rat.mul_nonneg (Rat.le_of_lt hx) hsub
      have hd : x * (0 - x⁻¹) = x * 0 - x * x⁻¹ := by grind
      rw [hd] at hmul
      have h1 := Rat.add_le_add_right (c := x * x⁻¹).mpr hmul
      have hl : 0 + x * x⁻¹ = x * x⁻¹ := by grind
      have hr : (x * 0 - x * x⁻¹) + x * x⁻¹ = x * 0 := by grind
      rwa [hl, hr] at h1
    have hne : x ≠ 0 := (Rat.lt_iff_le_and_ne.mp hx).2.symm
    rw [Rat.mul_inv_cancel x hne, Rat.mul_zero] at hprod
    exact absurd hprod (by decide)

/-- Water-filling slot never falls below its declared minimum when feasible and `w ≥ 0`. -/
theorem allocate1D_slot_ge_min (m w extra wSum : Rat)
    (hextra : 0 ≤ extra) (hw : 0 ≤ w) (hws : 0 < wSum) :
    m ≤ m + extra * (w / wSum) := by
  have hd : 0 ≤ w / wSum := by
    rw [Rat.div_def]
    exact Rat.mul_nonneg hw (inv_nonneg_of_pos hws)
  have hm : 0 ≤ extra * (w / wSum) := Rat.mul_nonneg hextra hd
  have h := Rat.add_le_add_right (c := m).mpr hm
  rw [Rat.add_comm (extra * (w / wSum)) m, Rat.zero_add] at h
  exact h

/-- Shrink-to-Fit row height cap for non-nested Matrix rows. -/
def shrinkToFitRowH (reqH extraPerRow capRatio minCap maxRowH : Rat) : Rat :=
  let capH := ratMin (ratMax (reqH * capRatio) minCap) maxRowH
  ratMin (reqH + extraPerRow) capH

theorem shrink_to_fit_respects_cap (reqH extraPerRow : Rat) :
    shrinkToFitRowH reqH extraPerRow (Rat.divInt 29 20) 34 68 ≤ 68 := by
  unfold shrinkToFitRowH
  exact Rat.le_trans (ratMin_le_right _ _) (ratMin_le_right _ _)

end SlideStack.Layer3Layout
