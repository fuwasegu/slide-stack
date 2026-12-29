import SlideStack.RatOrder

/-!
# WCAG 2.1 Relative Luminance, Contrast Ratio & Universal AA Fixability Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact rational proofs of the core mathematical invariants in
`mcp/slide_logic/layer3_accessibility.py`:
  1. Relative luminance `luminance r g b`:
       - Exact weight sum `2126/10000 + 7152/10000 + 722/10000 = 1`.
       - Bounds `[0, 1]`, endpoints (`0, 0, 0 -> 0`, `1, 1, 1 -> 1`), monotonicity.
  2. WCAG 2.1 contrast ratio `contrastRatio l1 l2 := (max l1 l2 + 1/20) / (min l1 l2 + 1/20)`:
       - Symmetry, reflexivity (`CR(l, l) = 1`), extremes (`CR(0, 1) = CR(1, 0) = 21`).
       - Global bounds (`1 ≤ CR(l1, l2) ≤ 21`) on `[0, 1] × [0, 1]`.
       - Monotonicity in brighter argument (`contrastRatio_ordered_mono_hi`).
  3. **Universal AA Fixability Theorem (`wcag_aa_universal_fixable`)**:
       - For EVERY background luminance `l ∈ [0, 1]`, at least one of `#000000` (`0`) or
         `#FFFFFF` (`1`) achieves WCAG AA normal text contrast `≥ 9/2 = 4.5:1`.
       - Corollary for AA large/UI `≥ 3:1` (`wcag_aa_large_universal_fixable`).
       - Counterexample proving AAA `7:1` is NOT universally fixable
         (`wcag_aaa_midgray_unfixable` at `l = 18/100`).
  4. Hue-preserving linear mixing (`darkenMix`, `lightenMix`):
       - Unit interval closure `[0, 1]` and monotonicity in mixing factor `t`.
-/

namespace SlideStack.DeckAccessibility

open SlideStack.RatOrder

def wR : Rat := 2126 / 10000
def wG : Rat := 7152 / 10000
def wB : Rat := 722 / 10000
def off : Rat := 1 / 20

def luminance (r g b : Rat) : Rat :=
  wR * r + wG * g + wB * b

def rmax (a b : Rat) : Rat := if a ≤ b then b else a
def rmin (a b : Rat) : Rat := if a ≤ b then a else b

def contrastRatio (l1 l2 : Rat) : Rat :=
  (rmax l1 l2 + off) / (rmin l1 l2 + off)

def darkenMix (c t : Rat) : Rat := (1 - t) * c
def lightenMix (c t : Rat) : Rat := c + t * (1 - c)

private theorem ne_zero_of_pos_r {x : Rat} (h : 0 < x) : x ≠ 0 :=
  (Rat.lt_iff_le_and_ne.mp h).2.symm

/-! ### 1. Relative Luminance Invariants -/

theorem weights_sum_one : wR + wG + wB = 1 := by
  unfold wR wG wB
  grind

theorem wR_nonneg : (0 : Rat) ≤ wR := by unfold wR; grind
theorem wG_nonneg : (0 : Rat) ≤ wG := by unfold wG; grind
theorem wB_nonneg : (0 : Rat) ≤ wB := by unfold wB; grind
theorem off_pos : (0 : Rat) < off := by unfold off; grind

theorem luminance_zero : luminance 0 0 0 = 0 := by
  unfold luminance
  grind

theorem luminance_one : luminance 1 1 1 = 1 := by
  unfold luminance wR wG wB
  grind

theorem luminance_nonneg {r g b : Rat} (hr : 0 ≤ r) (hg : 0 ≤ g) (hb : 0 ≤ b) :
    0 ≤ luminance r g b := by
  unfold luminance
  exact add_nonneg_r
    (add_nonneg_r (Rat.mul_nonneg wR_nonneg hr) (Rat.mul_nonneg wG_nonneg hg))
    (Rat.mul_nonneg wB_nonneg hb)

theorem luminance_mono {r1 g1 b1 r2 g2 b2 : Rat}
    (hr : r1 ≤ r2) (hg : g1 ≤ g2) (hb : b1 ≤ b2) :
    luminance r1 g1 b1 ≤ luminance r2 g2 b2 := by
  unfold luminance
  exact add_le_add_r
    (add_le_add_r
      (mul_le_mul_nonneg_left wR_nonneg hr)
      (mul_le_mul_nonneg_left wG_nonneg hg))
    (mul_le_mul_nonneg_left wB_nonneg hb)

theorem luminance_le_one {r g b : Rat} (hr : r ≤ 1) (hg : g ≤ 1) (hb : b ≤ 1) :
    luminance r g b ≤ 1 := by
  have h := luminance_mono hr hg hb
  rwa [luminance_one] at h

/-! ### 2. `rmax` / `rmin` Helpers -/

theorem rmax_comm (a b : Rat) : rmax a b = rmax b a := by
  unfold rmax
  by_cases h1 : a ≤ b <;> by_cases h2 : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn), ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    exact Rat.le_antisymm h2 h1
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn), ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1), ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
  · exact absurd (le_of_not_le_r h1) h2

theorem rmin_comm (a b : Rat) : rmin a b = rmin b a := by
  unfold rmin
  by_cases h1 : a ≤ b <;> by_cases h2 : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn), ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    exact Rat.le_antisymm h1 h2
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn), ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1), ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
  · exact absurd (le_of_not_le_r h1) h2

theorem rmin_le_rmax (a b : Rat) : rmin a b ≤ rmax a b := by
  unfold rmin rmax
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn), ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h), ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    exact le_of_not_le_r h

theorem rmax_self (a : Rat) : rmax a a = a := by
  unfold rmax
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn)]

theorem rmin_self (a : Rat) : rmin a a = a := by
  unfold rmin
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn)]

theorem rmax_of_le {a b : Rat} (h : a ≤ b) : rmax a b = b := by
  unfold rmax
  exact ite_eq_left_iff.mpr (fun hn => absurd h hn)

theorem rmin_of_le {a b : Rat} (h : a ≤ b) : rmin a b = a := by
  unfold rmin
  exact ite_eq_left_iff.mpr (fun hn => absurd h hn)

theorem rmin_nonneg {a b : Rat} (ha : 0 ≤ a) (hb : 0 ≤ b) : 0 ≤ rmin a b := by
  unfold rmin
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact ha
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact hb

theorem rmax_le_one {a b : Rat} (ha : a ≤ 1) (hb : b ≤ 1) : rmax a b ≤ 1 := by
  unfold rmax
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact hb
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact ha

/-! ### 3. Contrast Ratio Invariants -/

private theorem denom_pos {l : Rat} (hl : 0 ≤ l) : 0 < l + off := by
  have h := add_lt_add_left_r (c := l) off_pos
  rw [Rat.add_zero] at h
  exact lt_of_le_of_lt_r hl h

theorem contrastRatio_symm (l1 l2 : Rat) :
    contrastRatio l1 l2 = contrastRatio l2 l1 := by
  unfold contrastRatio
  rw [rmax_comm, rmin_comm]

theorem contrastRatio_self {l : Rat} (hl : 0 ≤ l) :
    contrastRatio l l = 1 := by
  unfold contrastRatio
  rw [rmax_self, rmin_self]
  rw [Rat.div_def, Rat.mul_inv_cancel _ (ne_zero_of_pos_r (denom_pos hl))]

theorem contrastRatio_black_white : contrastRatio 0 1 = 21 := by
  unfold contrastRatio off
  rw [rmax_of_le zero_le_one_r, rmin_of_le zero_le_one_r]
  grind

theorem contrastRatio_white_black : contrastRatio 1 0 = 21 := by
  rw [contrastRatio_symm]
  exact contrastRatio_black_white

theorem contrastRatio_ge_one {l1 l2 : Rat} (h1 : 0 ≤ l1) (h2 : 0 ≤ l2) :
    1 ≤ contrastRatio l1 l2 := by
  unfold contrastRatio
  have hd : 0 < rmin l1 l2 + off := denom_pos (rmin_nonneg h1 h2)
  have hnum : rmin l1 l2 + off ≤ rmax l1 l2 + off :=
    Rat.add_le_add_right.mpr (rmin_le_rmax l1 l2)
  have h := div_le_div_of_nonneg_right hnum hd
  have hself : (rmin l1 l2 + off) / (rmin l1 l2 + off) = 1 := by
    rw [Rat.div_def, Rat.mul_inv_cancel _ (ne_zero_of_pos_r hd)]
  rwa [hself] at h

theorem contrastRatio_le_21 {l1 l2 : Rat}
    (h1l : 0 ≤ l1) (h1u : l1 ≤ 1) (h2l : 0 ≤ l2) (h2u : l2 ≤ 1) :
    contrastRatio l1 l2 ≤ 21 := by
  unfold contrastRatio
  have hd : 0 < rmin l1 l2 + off := denom_pos (rmin_nonneg h1l h2l)
  have hmax : rmax l1 l2 + off ≤ 1 + off := Rat.add_le_add_right.mpr (rmax_le_one h1u h2u)
  have hmin : off ≤ rmin l1 l2 + off := le_add_of_nonneg_left (rmin_nonneg h1l h2l)
  have h1 : (rmax l1 l2 + off) / (rmin l1 l2 + off) ≤ (1 + off) / (rmin l1 l2 + off) :=
    div_le_div_of_nonneg_right hmax hd
  have h2 : (1 + off) / (rmin l1 l2 + off) ≤ 21 := by
    have hmul : (1 + off) ≤ 21 * (rmin l1 l2 + off) := by
      have : (1 + off) = 21 * off := by unfold off; grind
      rw [this]
      exact mul_le_mul_nonneg_left (by grind : (0 : Rat) ≤ 21) hmin
    have hdiv := div_le_div_of_nonneg_right hmul hd
    have hsimp : (21 * (rmin l1 l2 + off)) / (rmin l1 l2 + off) = 21 := by
      rw [Rat.div_def, Rat.mul_assoc, Rat.mul_inv_cancel _ (ne_zero_of_pos_r hd), Rat.mul_one]
    rwa [hsimp] at hdiv
  exact Rat.le_trans h1 h2

theorem contrastRatio_black_eq {l : Rat} (hl : 0 ≤ l) :
    contrastRatio 0 l = (l + off) / off := by
  unfold contrastRatio
  rw [rmax_of_le hl, rmin_of_le hl]
  have h0 : (0 : Rat) + off = off := by grind
  rw [h0]

theorem contrastRatio_white_eq {l : Rat} (hl : l ≤ 1) :
    contrastRatio 1 l = (1 + off) / (l + off) := by
  rw [contrastRatio_symm]
  unfold contrastRatio
  rw [rmax_of_le hl, rmin_of_le hl]

theorem contrastRatio_ordered_mono_hi {lo hi1 hi2 : Rat}
    (hlo : 0 ≤ lo) (hle1 : lo ≤ hi1) (hh : hi1 ≤ hi2) :
    contrastRatio lo hi1 ≤ contrastRatio lo hi2 := by
  have hle2 : lo ≤ hi2 := Rat.le_trans hle1 hh
  unfold contrastRatio
  rw [rmax_of_le hle1, rmin_of_le hle1, rmax_of_le hle2, rmin_of_le hle2]
  exact div_le_div_of_nonneg_right (Rat.add_le_add_right.mpr hh) (denom_pos hlo)

theorem contrastRatio_ordered_antitone_lo {lo1 lo2 hi : Rat}
    (hlo1 : 0 ≤ lo1) (hll : lo1 ≤ lo2) (hle2 : lo2 ≤ hi) :
    contrastRatio lo2 hi ≤ contrastRatio lo1 hi := by
  have hle1 : lo1 ≤ hi := Rat.le_trans hll hle2
  unfold contrastRatio
  rw [rmax_of_le hle2, rmin_of_le hle2, rmax_of_le hle1, rmin_of_le hle1]
  have hd1 : 0 < lo1 + off := denom_pos hlo1
  have hd2 : 0 < lo2 + off := denom_pos (Rat.le_trans hlo1 hll)
  have hnum_nn : 0 ≤ hi + off := Rat.le_of_lt (denom_pos (Rat.le_trans (Rat.le_trans hlo1 hll) hle2))
  have hden_le : lo1 + off ≤ lo2 + off := Rat.add_le_add_right.mpr hll
  have hinv_le : (lo2 + off)⁻¹ ≤ (lo1 + off)⁻¹ := by
    have hmul := mul_le_mul_nonneg_left (inv_nonneg_of_pos hd2) hden_le
    have hleft : (lo2 + off)⁻¹ * (lo1 + off) ≤ 1 := by
      rwa [Rat.mul_comm (lo2 + off)⁻¹ (lo2 + off), Rat.mul_inv_cancel _ (ne_zero_of_pos_r hd2)] at hmul
    have hmul2 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hd1) hleft
    rw [Rat.one_mul, Rat.mul_assoc, Rat.mul_inv_cancel _ (ne_zero_of_pos_r hd1), Rat.mul_one] at hmul2
    exact hmul2
  rw [Rat.div_def, Rat.div_def]
  exact mul_le_mul_nonneg_left hnum_nn hinv_le

/-- **Multi-Background Darken Soundness**: passing against the darkest light-mode background
    `l_lo` guarantees passing against every brighter background `b ≥ l_lo` simultaneously. -/
theorem multi_bg_darken_sound {l_fg l_lo b target : Rat}
    (hfg : 0 ≤ l_fg) (hle : l_fg ≤ l_lo) (hb : l_lo ≤ b)
    (hpass : target ≤ contrastRatio l_fg l_lo) :
    target ≤ contrastRatio l_fg b :=
  Rat.le_trans hpass (contrastRatio_ordered_mono_hi hfg hle hb)

/-- **Multi-Background Lighten Soundness**: passing against the brightest dark-mode background
    `l_hi` guarantees passing against every darker background `b ≤ l_hi` simultaneously. -/
theorem multi_bg_lighten_sound {b l_hi l_fg target : Rat}
    (hb0 : 0 ≤ b) (hb : b ≤ l_hi) (hle : l_hi ≤ l_fg)
    (hpass : target ≤ contrastRatio l_hi l_fg) :
    target ≤ contrastRatio b l_fg :=
  Rat.le_trans hpass (contrastRatio_ordered_antitone_lo hb0 hb hle)

/-! ### 4. Universal WCAG AA Fixability Theorems -/

/-- **Universal WCAG AA (4.5:1) Fixability Theorem**:
    For every background luminance `l ∈ [0, 1]`, either pure black (`0`) or
    pure white (`1`) achieves contrast ratio `≥ 9/2 = 4.5`. -/
theorem wcag_aa_universal_fixable {l : Rat} (hl0 : 0 ≤ l) (hl1 : l ≤ 1) :
    (9 / 2 : Rat) ≤ contrastRatio 0 l ∨ (9 / 2 : Rat) ≤ contrastRatio 1 l := by
  by_cases hsplit : (18 / 100 : Rat) ≤ l
  · left
    rw [contrastRatio_black_eq hl0]
    have hmul : (9 / 2 : Rat) * off ≤ l + off := by
      have h1 : (9 / 2 : Rat) * off = 9 / 40 := by unfold off; grind
      have h2 : (9 / 40 : Rat) ≤ 18 / 100 + off := by unfold off; grind
      have h3 : (18 / 100 : Rat) + off ≤ l + off := Rat.add_le_add_right.mpr hsplit
      rw [h1]
      exact Rat.le_trans h2 h3
    have hdiv := div_le_div_of_nonneg_right hmul off_pos
    have hsimp : ((9 / 2 : Rat) * off) / off = 9 / 2 := by
      rw [Rat.div_def, Rat.mul_assoc, Rat.mul_inv_cancel _ (ne_zero_of_pos_r off_pos), Rat.mul_one]
    rwa [hsimp] at hdiv
  · right
    rw [contrastRatio_white_eq hl1]
    have hlt : l ≤ 18 / 100 := le_of_not_le_r hsplit
    have hd : 0 < l + off := denom_pos hl0
    have hmul : (9 / 2 : Rat) * (l + off) ≤ 1 + off := by
      have h1 : l + off ≤ 18 / 100 + off := Rat.add_le_add_right.mpr hlt
      have h2 : (9 / 2 : Rat) * (l + off) ≤ (9 / 2 : Rat) * (18 / 100 + off) :=
        mul_le_mul_nonneg_left (by grind : (0 : Rat) ≤ 9 / 2) h1
      have h3 : (9 / 2 : Rat) * (18 / 100 + off) ≤ 1 + off := by unfold off; grind
      exact Rat.le_trans h2 h3
    have hdiv := div_le_div_of_nonneg_right hmul hd
    have hsimp : ((9 / 2 : Rat) * (l + off)) / (l + off) = 9 / 2 := by
      rw [Rat.div_def, Rat.mul_assoc, Rat.mul_inv_cancel _ (ne_zero_of_pos_r hd), Rat.mul_one]
    rwa [hsimp] at hdiv

/-- Corollary: Every background luminance `l ∈ [0, 1]` is fixable for AA Large/UI `3:1`. -/
theorem wcag_aa_large_universal_fixable {l : Rat} (hl0 : 0 ≤ l) (hl1 : l ≤ 1) :
    (3 : Rat) ≤ contrastRatio 0 l ∨ (3 : Rat) ≤ contrastRatio 1 l := by
  have hle : (3 : Rat) ≤ 9 / 2 := by grind
  cases wcag_aa_universal_fixable hl0 hl1 with
  | inl h => exact Or.inl (Rat.le_trans hle h)
  | inr h => exact Or.inr (Rat.le_trans hle h)

/-- Counterexample: WCAG AAA `7:1` is mathematically unachievable on mid-gray `l = 18/100`. -/
theorem wcag_aaa_midgray_unfixable :
    contrastRatio 0 (18 / 100) < 7 ∧ contrastRatio 1 (18 / 100) < 7 := by
  constructor
  · rw [contrastRatio_black_eq (by grind : (0 : Rat) ≤ 18 / 100)]
    unfold off; grind
  · rw [contrastRatio_white_eq (by grind : (18 / 100 : Rat) ≤ 1)]
    unfold off; grind

/-! ### 5. Hue-Preserving Linear Mixing Invariants -/

theorem darkenMix_nonneg {c t : Rat} (hc : 0 ≤ c) (ht : t ≤ 1) :
    0 ≤ darkenMix c t :=
  Rat.mul_nonneg (sub_nonneg_of_le ht) hc

theorem darkenMix_le_self {c t : Rat} (hc : 0 ≤ c) (ht : 0 ≤ t) :
    darkenMix c t ≤ c := by
  unfold darkenMix
  have h1 : 1 - t ≤ 1 := sub_le_self_r ht
  have h2 := mul_le_mul_nonneg_right hc h1
  rwa [Rat.one_mul] at h2

theorem darkenMix_anti {c t1 t2 : Rat} (hc : 0 ≤ c) (ht : t1 ≤ t2) :
    darkenMix c t2 ≤ darkenMix c t1 :=
  mul_le_mul_nonneg_right hc (sub_le_sub_left_r ht)

theorem lightenMix_ge_self {c t : Rat} (hc : c ≤ 1) (ht : 0 ≤ t) :
    c ≤ lightenMix c t :=
  le_add_of_nonneg (Rat.mul_nonneg ht (sub_nonneg_of_le hc))

theorem lightenMix_le_one {c t : Rat} (hc : c ≤ 1) (ht : t ≤ 1) :
    lightenMix c t ≤ 1 := by
  unfold lightenMix
  have h1 : t * (1 - c) ≤ 1 * (1 - c) := mul_le_mul_nonneg_right (sub_nonneg_of_le hc) ht
  have h2 : c + t * (1 - c) ≤ c + 1 * (1 - c) := add_le_add_left_r h1
  have h3 : c + 1 * (1 - c) = 1 := by grind
  rwa [h3] at h2

theorem lightenMix_mono {c t1 t2 : Rat} (hc : c ≤ 1) (ht : t1 ≤ t2) :
    lightenMix c t1 ≤ lightenMix c t2 :=
  add_le_add_left_r (mul_le_mul_nonneg_right (sub_nonneg_of_le hc) ht)

end SlideStack.DeckAccessibility
