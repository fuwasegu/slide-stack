import SlideStack.RatOrder
import SlideStack.DeckRhythm

/-!
# Numeric, Unit Conversion & Arithmetic Consistency Formal Proofs (Layer 1)

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the core invariants in
`mcp/slide_logic/layer1_numbers.py`:
  1. Unit conversion homomorphism (`scaleUnit`): zero, additivity, subtractivity,
     multiplicative composition, monotonicity under positive scale factors, ratio
     invariance, and concrete canonical identities (`1200万円 = 0.12億円`, `1.5年 = 18ヶ月`).
  2. Breakdown sum conservation: linearity of `sumRat` under unit conversion and
     exact complement share (`a + (100 - a) = 100`).
  3. Financial formula invariants (`paybackMonths`, `reductionPct`, `roiPct`):
     unit-conversion invariance, cost recovery identity, bounds, and monotonicity.
  4. Tolerance relation (`withinAbsTol`): reflexivity, symmetry, monotonicity, and
     exact equality characterization at `ε = 0`.
-/

namespace SlideStack.DeckNumbers

open SlideStack.RatOrder
open SlideStack.DeckRhythm

/-! ### 1. Unit Conversion Homomorphism -/

def scaleUnit (f x : Rat) : Rat := f * x

theorem scaleUnit_zero (f : Rat) : scaleUnit f 0 = 0 := by
  simp only [scaleUnit]; grind

theorem scaleUnit_one (x : Rat) : scaleUnit 1 x = x := by
  simp only [scaleUnit]; grind

theorem scaleUnit_add (f a b : Rat) :
    scaleUnit f (a + b) = scaleUnit f a + scaleUnit f b := by
  simp only [scaleUnit]; grind

theorem scaleUnit_sub (f a b : Rat) :
    scaleUnit f (a - b) = scaleUnit f a - scaleUnit f b := by
  simp only [scaleUnit]; grind

theorem scaleUnit_compose (f g x : Rat) :
    scaleUnit f (scaleUnit g x) = scaleUnit (f * g) x := by
  simp only [scaleUnit]; grind

theorem scaleUnit_mono_pos (f a b : Rat) (hf : 0 ≤ f) (hle : a ≤ b) :
    scaleUnit f a ≤ scaleUnit f b :=
  mul_le_mul_nonneg_left hf hle

/-- Converting numerator and denominator to the same base unit leaves ratios unchanged. -/
theorem scaleUnit_ratio_invariant (f a b : Rat) (hf : f ≠ 0) :
    scaleUnit f a / scaleUnit f b = a / b := by
  simp only [scaleUnit, Rat.div_def]
  rw [Rat.inv_mul_rev]
  calc f * a * (b⁻¹ * f⁻¹)
      = (f * f⁻¹) * (a * b⁻¹) := by grind
    _ = 1 * (a * b⁻¹) := by rw [Rat.mul_inv_cancel f hf]
    _ = a * b⁻¹ := by rw [Rat.one_mul]

/-- Exact JPY equivalence: `1,200 万円 = 0.12 億円`. -/
theorem jpy_man_oku_equiv :
    scaleUnit 10000 1200 = scaleUnit 100000000 (Rat.divInt 12 100) := by
  simp only [scaleUnit]
  rw [Rat.divInt_eq_div]
  simp only [Rat.div_def]
  grind

/-- Exact duration equivalence: `1.5 年 = 18 ヶ月`. -/
theorem duration_year_month_equiv :
    scaleUnit 12 (Rat.divInt 3 2) = 18 := by
  simp only [scaleUnit]
  rw [Rat.divInt_eq_div]
  simp only [Rat.div_def]
  grind

/-! ### 2. Breakdown Sum Conservation -/

theorem sumRat_scaleUnit (f : Rat) :
    ∀ xs : List Rat, sumRat (xs.map (scaleUnit f)) = scaleUnit f (sumRat xs)
  | [] => by simp only [List.map_nil, sumRat, scaleUnit_zero]
  | x :: xs => by
    simp only [List.map_cons, sumRat_cons, sumRat_scaleUnit f xs, scaleUnit_add]

theorem complement_share_100 (a : Rat) : a + (100 - a) = 100 := by
  grind

theorem breakdown_zero_deviation_iff (total expected : Rat) :
    total - expected = 0 ↔ total = expected := by
  constructor
  · intro h; grind
  · intro h; subst h; grind

/-! ### 3. Business Formula Invariants -/

/-- Payback period in months: `cost / (annualBenefit / 12)`. -/
def paybackMonths (cost annualBenefit : Rat) : Rat :=
  cost / (annualBenefit / 12)

/-- Reduction percentage: `(before - after) / before * 100`. -/
def reductionPct (before after : Rat) : Rat :=
  (before - after) / before * 100

/-- Return on investment percentage: `(benefit - cost) / cost * 100`. -/
def roiPct (cost benefit : Rat) : Rat :=
  (benefit - cost) / cost * 100

theorem paybackMonths_unit_invariant (f cost annualBenefit : Rat) (hf : f ≠ 0) :
    paybackMonths (scaleUnit f cost) (scaleUnit f annualBenefit) =
      paybackMonths cost annualBenefit := by
  unfold paybackMonths
  have hden : scaleUnit f annualBenefit / 12 = scaleUnit f (annualBenefit / 12) := by
    simp only [scaleUnit, Rat.div_def]; grind
  rw [hden]
  exact scaleUnit_ratio_invariant f cost (annualBenefit / 12) hf

theorem paybackMonths_recover_cost (cost annualBenefit : Rat) (hben : annualBenefit ≠ 0) :
    paybackMonths cost annualBenefit * (annualBenefit / 12) = cost := by
  unfold paybackMonths
  have hden_ne : annualBenefit / 12 ≠ 0 := by
    intro h0
    have hmul : (annualBenefit / 12) * 12 = 0 := by rw [h0, Rat.zero_mul]
    rw [div_mul_cancel_r annualBenefit 12 (by decide)] at hmul
    exact hben hmul
  exact div_mul_cancel_r cost (annualBenefit / 12) hden_ne

theorem paybackMonths_nonneg (cost annualBenefit : Rat)
    (hc : 0 ≤ cost) (hb : 0 < annualBenefit) :
    0 ≤ paybackMonths cost annualBenefit := by
  unfold paybackMonths
  exact div_nonneg_r hc (div_pos_r hb (by decide))

theorem paybackMonths_mono_cost (c1 c2 annualBenefit : Rat)
    (hb : 0 < annualBenefit) (hle : c1 ≤ c2) :
    paybackMonths c1 annualBenefit ≤ paybackMonths c2 annualBenefit := by
  unfold paybackMonths
  exact div_le_div_of_nonneg_right hle (div_pos_r hb (by decide))

theorem paybackMonths_anti_benefit (cost b1 b2 : Rat)
    (hc : 0 ≤ cost) (hb1 : 0 < b1) (hle : b1 ≤ b2) :
    paybackMonths cost b2 ≤ paybackMonths cost b1 := by
  unfold paybackMonths
  have hd1 : 0 < b1 / 12 := div_pos_r hb1 (by decide)
  have hd2 : 0 < b2 / 12 := div_pos_r (lt_of_lt_of_le_r hb1 hle) (by decide)
  apply rat_div_le_div hd2 hd1
  have hdle : b1 / 12 ≤ b2 / 12 := div_le_div_of_nonneg_right hle (by decide)
  exact mul_le_mul_nonneg_left hc hdle

theorem reductionPct_unit_invariant (f before after : Rat) (hf : f ≠ 0) :
    reductionPct (scaleUnit f before) (scaleUnit f after) =
      reductionPct before after := by
  unfold reductionPct
  rw [← scaleUnit_sub, scaleUnit_ratio_invariant f (before - after) before hf]

theorem reductionPct_zero_change (x : Rat) :
    reductionPct x x = 0 := by
  unfold reductionPct
  have h : x - x = 0 := by grind
  rw [h, Rat.div_def, Rat.zero_mul, Rat.zero_mul]

theorem reductionPct_full_reduction (before : Rat) (hne : before ≠ 0) :
    reductionPct before 0 = 100 := by
  unfold reductionPct
  have h : before - 0 = before := by grind
  rw [h, Rat.div_def, Rat.mul_inv_cancel before hne, Rat.one_mul]

theorem reductionPct_bounds (before after : Rat)
    (hb : 0 < before) (ha0 : 0 ≤ after) (hab : after ≤ before) :
    0 ≤ reductionPct before after ∧ reductionPct before after ≤ 100 := by
  unfold reductionPct
  constructor
  · exact Rat.mul_nonneg (div_nonneg_r (sub_nonneg_of_le hab) hb) (by decide : (0 : Rat) ≤ 100)
  · have hratio : (before - after) / before ≤ 1 := div_le_one_r (sub_le_self_r ha0) hb
    have hm := mul_le_mul_nonneg_right (by decide : (0 : Rat) ≤ 100) hratio
    rwa [Rat.one_mul] at hm

theorem roiPct_unit_invariant (f cost benefit : Rat) (hf : f ≠ 0) :
    roiPct (scaleUnit f cost) (scaleUnit f benefit) = roiPct cost benefit := by
  unfold roiPct
  rw [← scaleUnit_sub, scaleUnit_ratio_invariant f (benefit - cost) cost hf]

theorem roiPct_breakeven (cost : Rat) : roiPct cost cost = 0 := by
  unfold roiPct
  have h : cost - cost = 0 := by grind
  rw [h, Rat.div_def, Rat.zero_mul, Rat.zero_mul]

theorem roiPct_mono_benefit (cost b1 b2 : Rat) (hc : 0 < cost) (hle : b1 ≤ b2) :
    roiPct cost b1 ≤ roiPct cost b2 := by
  unfold roiPct
  have hratio : (b1 - cost) / cost ≤ (b2 - cost) / cost :=
    div_le_div_of_nonneg_right (sub_le_sub_right_r hle) hc
  exact mul_le_mul_nonneg_right (by decide : (0 : Rat) ≤ 100) hratio

/-! ### 4. Tolerance Relation Properties -/

def withinAbsTol (eps a b : Rat) : Prop := absDiffRat a b ≤ eps

theorem withinAbsTol_refl (eps a : Rat) (he : 0 ≤ eps) : withinAbsTol eps a a := by
  unfold withinAbsTol absDiffRat
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn)]
  have h : a - a = 0 := by grind
  rwa [h]

theorem withinAbsTol_symm (eps a b : Rat) :
    withinAbsTol eps a b ↔ withinAbsTol eps b a := by
  have heq : absDiffRat a b = absDiffRat b a := by
    unfold absDiffRat
    by_cases h1 : a ≤ b
    · by_cases h2 : b ≤ a
      · have hab : a = b := Rat.le_antisymm h1 h2
        subst hab
        rfl
      · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
            ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
    · have h2 : b ≤ a := le_of_not_le_r h1
      rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
  simp only [withinAbsTol, heq]

theorem withinAbsTol_mono {e1 e2 a b : Rat} (hle : e1 ≤ e2) (h : withinAbsTol e1 a b) :
    withinAbsTol e2 a b :=
  Rat.le_trans h hle

theorem withinAbsTol_zero_iff_eq (a b : Rat) :
    withinAbsTol 0 a b ↔ a = b := by
  constructor
  · intro h
    unfold withinAbsTol absDiffRat at h
    by_cases hab : a ≤ b
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hab hn)] at h
      have h0 : b - a = 0 := Rat.le_antisymm h (sub_nonneg_of_le hab)
      grind
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hab)] at h
      have h0 : a - b = 0 := Rat.le_antisymm h (sub_nonneg_of_le (le_of_not_le_r hab))
      grind
  · intro h
    subst h
    exact withinAbsTol_refl 0 a Rat.le_refl

end SlideStack.DeckNumbers
