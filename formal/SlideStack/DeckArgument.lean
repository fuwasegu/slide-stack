import SlideStack.RatOrder
import SlideStack.DFQuAD

/-!
# Multi-Slide QBAF DAG Formal Proofs (Layer 2 Deck Argument Solver)

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the core invariants in
`mcp/slide_logic/layer2_deck_argument.py`:
  1. Centered Bipolar Claim Transmission (`bipolarDelta`, `bipolarSupContrib`,
     `bipolarAttContrib`, `bipolarAtkEdgeContrib`):
       - Exact range bounds in `[-1, 1]` and `[0, 1]`.
       - Empty-slide neutrality (`σ = 1/2 ⇒ 0` on all three channels).
       - Mutual exclusion of positive support and negative undermining.
       - Anti-zombie-boost: refuted support premise (`σ < 1/2`) yields zero support,
         strictly positive attack, and strictly lowers `dfquadRaw` below prior `τ`.
       - Refuted attack vanishing: `σ ≤ 1/2` yields zero attack contribution.
       - Full-interval `[0, 1]` monotonicity across the `σ = 1/2` boundary.
  2. Arbitrary-Depth Multi-Slide DAG (`DeckNode`, `DeckEdges`, `evalDeck`):
       - Exact `[0, 1]` bounds for both `σ` and propagated epistemic ground `E`.
       - No active support implies `σ ≤ 1/2` (no fabricated conviction).
       - Universal anti-laundering bound across arbitrary finite depth and fan-in:
         if every leaf has `τ ≤ B` (`B ∈ [0, 1]`), every internal slide uses prior `1/2`,
         and every slide rests on at least one active supporting child, then
         `E ≤ B` and `σ ≤ 1/2 + (1/2) * B`.
       - Universal hypothesis-only corollary (`B = 3/10 ⇒ σ ≤ 13/20 < 7/10`).
  3. 2-Point Affine Normalization (`affineNorm`):
       - Boundary identities (`lo ↦ 0`, `hi ↦ 1`), monotonicity for `lo < hi`,
         and exact invariance under positive affine maps `x ↦ α * x + β` (`α ≠ 0`).
-/

namespace SlideStack.DeckArgument

open SlideStack.RatOrder
open SlideStack.DFQuAD

abbrev isUnit := RatOrder.isUnit

private def halfRat : Rat := (1 : Rat) / (2 : Rat)

private theorem halfRat_nonneg : (0 : Rat) ≤ halfRat :=
  div_nonneg_r (by decide) (by decide)

private theorem halfRat_pos : (0 : Rat) < halfRat :=
  div_pos_r (by decide) (by decide)

private theorem two_mul_half : (2 : Rat) * halfRat = 1 := by
  simp only [halfRat, Rat.div_def]
  rw [← Rat.mul_assoc, Rat.mul_comm (2 : Rat) 1, Rat.mul_assoc, Rat.one_mul]
  exact Rat.mul_inv_cancel 2 (by decide)

/-! ### 1. Centered Bipolar Claim Transmission -/

/-- Centered net signed strength relative to neutral prior `1/2`: `Δ(σ) = 2σ - 1`. -/
def bipolarDelta (sigma : Rat) : Rat := 2 * sigma - 1

/-- Support channel emitted by a `support` edge of weight `w` from slide strength `σ`. -/
def bipolarSupContrib (w sigma : Rat) : Rat :=
  if halfRat ≤ sigma then w * bipolarDelta sigma else 0

/-- Undermining attack channel emitted by a refuted `support` edge (`σ < 1/2`). -/
def bipolarAttContrib (w sigma : Rat) : Rat :=
  if halfRat ≤ sigma then 0 else w * (-bipolarDelta sigma)

/-- Attack channel emitted by an `attack` edge (`σ ≤ 1/2` vanishes to `0`). -/
def bipolarAtkEdgeContrib (w sigma : Rat) : Rat :=
  if halfRat ≤ sigma then w * bipolarDelta sigma else 0

theorem bipolarDelta_half : bipolarDelta halfRat = 0 := by
  simp only [bipolarDelta]
  rw [two_mul_half]
  grind

theorem bipolarDelta_zero : bipolarDelta 0 = -1 := by
  simp only [bipolarDelta]; grind

theorem bipolarDelta_one : bipolarDelta 1 = 1 := by
  simp only [bipolarDelta]; grind

theorem bipolarDelta_bounds (sigma : Rat) (hs : isUnit sigma) :
    -1 ≤ bipolarDelta sigma ∧ bipolarDelta sigma ≤ 1 := by
  simp only [bipolarDelta]
  constructor
  · apply le_of_sub_nonneg
    have h : (2 * sigma - 1) - (-1) = 2 * sigma := by grind
    rw [h]
    exact Rat.mul_nonneg (by decide : (0 : Rat) ≤ 2) hs.1
  · apply le_of_sub_nonneg
    have h : 1 - (2 * sigma - 1) = 2 * (1 - sigma) := by grind
    rw [h]
    exact Rat.mul_nonneg (by decide : (0 : Rat) ≤ 2) (sub_nonneg_of_le hs.2)

theorem bipolarDelta_nonneg_of_ge_half {sigma : Rat} (h : halfRat ≤ sigma) :
    0 ≤ bipolarDelta sigma := by
  simp only [bipolarDelta]
  apply le_of_sub_nonneg
  have heq : (2 * sigma - 1) - 0 = 2 * (sigma - halfRat) := by
    have h2 := two_mul_half
    grind
  rw [heq]
  exact Rat.mul_nonneg (by decide : (0 : Rat) ≤ 2) (sub_nonneg_of_le h)

theorem bipolarDelta_pos_of_gt_half {sigma : Rat} (h : halfRat < sigma) :
    0 < bipolarDelta sigma := by
  simp only [bipolarDelta]
  apply lt_of_sub_pos
  have heq : (2 * sigma - 1) - 0 = 2 * (sigma - halfRat) := by
    have h2 := two_mul_half
    grind
  rw [heq]
  exact mul_pos_r (by decide : (0 : Rat) < 2) (sub_pos_of_lt h)

theorem bipolarDelta_neg_of_lt_half {sigma : Rat} (h : sigma < halfRat) :
    bipolarDelta sigma < 0 := by
  simp only [bipolarDelta]
  apply lt_of_sub_pos
  have heq : 0 - (2 * sigma - 1) = 2 * (halfRat - sigma) := by
    have h2 := two_mul_half
    grind
  rw [heq]
  exact mul_pos_r (by decide : (0 : Rat) < 2) (sub_pos_of_lt h)

theorem bipolarDelta_mono {s1 s2 : Rat} (h : s1 ≤ s2) :
    bipolarDelta s1 ≤ bipolarDelta s2 := by
  simp only [bipolarDelta]
  apply le_of_sub_nonneg
  have heq : (2 * s2 - 1) - (2 * s1 - 1) = 2 * (s2 - s1) := by grind
  rw [heq]
  exact Rat.mul_nonneg (by decide : (0 : Rat) ≤ 2) (sub_nonneg_of_le h)

/-- Empty-slide neutrality: a slide sitting at prior `1/2` emits zero support. -/
theorem bipolarSupContrib_half (w : Rat) : bipolarSupContrib w halfRat = 0 := by
  unfold bipolarSupContrib
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn), bipolarDelta_half]
  grind

/-- Empty-slide neutrality: a slide sitting at prior `1/2` emits zero undermining attack. -/
theorem bipolarAttContrib_half (w : Rat) : bipolarAttContrib w halfRat = 0 := by
  unfold bipolarAttContrib
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn)]

/-- Empty-slide neutrality: a slide sitting at prior `1/2` emits zero attack-edge pull. -/
theorem bipolarAtkEdgeContrib_half (w : Rat) : bipolarAtkEdgeContrib w halfRat = 0 := by
  unfold bipolarAtkEdgeContrib
  rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn), bipolarDelta_half]
  grind

/-- Support and undermining channels from the same edge are mutually exclusive. -/
theorem bipolar_channels_exclusive (w sigma : Rat) :
    bipolarSupContrib w sigma = 0 ∨ bipolarAttContrib w sigma = 0 := by
  unfold bipolarSupContrib bipolarAttContrib
  by_cases h : halfRat ≤ sigma
  · exact Or.inr (ite_eq_left_iff.mpr (fun hn => absurd h hn))
  · exact Or.inl (ite_eq_right_iff.mpr (fun hp => absurd hp h))

theorem bipolarSupContrib_bounds (w sigma : Rat) (hw : isUnit w) (hs : isUnit sigma) :
    isUnit (bipolarSupContrib w sigma) := by
  unfold bipolarSupContrib
  by_cases h : halfRat ≤ sigma
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact mul_isUnit hw ⟨bipolarDelta_nonneg_of_ge_half h, (bipolarDelta_bounds sigma hs).2⟩
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    exact ⟨Rat.le_refl, zero_le_one_r⟩

theorem bipolarAttContrib_bounds (w sigma : Rat) (hw : isUnit w) (hs : isUnit sigma) :
    isUnit (bipolarAttContrib w sigma) := by
  unfold bipolarAttContrib
  by_cases h : halfRat ≤ sigma
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact ⟨Rat.le_refl, zero_le_one_r⟩
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hneg_nn : 0 ≤ -bipolarDelta sigma := by
      have hlt := bipolarDelta_neg_of_lt_half (lt_of_not_le_r h)
      apply le_of_sub_nonneg
      have heq : -bipolarDelta sigma - 0 = 0 - bipolarDelta sigma := by grind
      rw [heq]
      exact Rat.le_of_lt (sub_pos_of_lt hlt)
    have hneg_le : -bipolarDelta sigma ≤ 1 := by
      have hlo := (bipolarDelta_bounds sigma hs).1
      apply le_of_sub_nonneg
      have heq : 1 - (-bipolarDelta sigma) = bipolarDelta sigma - (-1) := by grind
      rw [heq]
      exact sub_nonneg_of_le hlo
    exact mul_isUnit hw ⟨hneg_nn, hneg_le⟩

theorem bipolarAtkEdgeContrib_bounds (w sigma : Rat) (hw : isUnit w) (hs : isUnit sigma) :
    isUnit (bipolarAtkEdgeContrib w sigma) :=
  bipolarSupContrib_bounds w sigma hw hs

/-- Refuted-attack vanishing: an attack slide with `σ ≤ 1/2` exerts zero attack. -/
theorem bipolarAtkEdgeContrib_vanishes_of_le_half (w sigma : Rat) (h : sigma ≤ halfRat) :
    bipolarAtkEdgeContrib w sigma = 0 := by
  unfold bipolarAtkEdgeContrib
  by_cases hge : halfRat ≤ sigma
  · have heq : sigma = halfRat := Rat.le_antisymm h hge
    subst heq
    rw [ite_eq_left_iff.mpr (fun hn => absurd Rat.le_refl hn), bipolarDelta_half]
    grind
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hge)]

/-- Anti-zombie-boost: a refuted support premise (`σ < 1/2`, `w > 0`) emits zero support
    and strictly positive undermining attack. -/
theorem bipolar_refuted_support_no_zombie (w sigma : Rat) (hw : 0 < w) (h : sigma < halfRat) :
    bipolarSupContrib w sigma = 0 ∧ 0 < bipolarAttContrib w sigma := by
  have hnot : ¬ (halfRat ≤ sigma) := not_le_of_lt_r h
  constructor
  · unfold bipolarSupContrib
    exact ite_eq_right_iff.mpr (fun hp => absurd hp hnot)
  · unfold bipolarAttContrib
    rw [ite_eq_right_iff.mpr (fun hp => absurd hp hnot)]
    have hpos : 0 < -bipolarDelta sigma := by
      apply lt_of_sub_pos
      have heq : -bipolarDelta sigma - 0 = 0 - bipolarDelta sigma := by grind
      rw [heq]
      exact sub_pos_of_lt (bipolarDelta_neg_of_lt_half h)
    exact mul_pos_r hw hpos

/-- Anti-zombie-boost end-to-end: feeding a refuted premise (`σ < 1/2`) into a single-edge
    DF-QuAD slide strictly lowers its strength below prior `τ` (for `τ > 0`, `w > 0`). -/
theorem bipolar_refuted_support_lowers_claim (tau w sigma : Rat)
    (ht : 0 < tau) (hw : 0 < w) (h : sigma < halfRat) :
    dfquadRaw tau (bipolarSupContrib w sigma) (bipolarAttContrib w sigma) < tau := by
  have ⟨hsup, hatt⟩ := bipolar_refuted_support_no_zombie w sigma hw h
  rw [hsup]
  have hnot : ¬ (bipolarAttContrib w sigma ≤ 0) := not_le_of_lt_r hatt
  unfold dfquadRaw
  rw [ite_eq_right_iff.mpr (fun hp => absurd hp hnot)]
  apply lt_of_sub_pos
  have heq : tau - (tau - tau * (bipolarAttContrib w sigma - 0)) =
      tau * bipolarAttContrib w sigma := by grind
  rw [heq]
  exact mul_pos_r ht hatt

theorem bipolarSupContrib_mono (w s1 s2 : Rat) (hw : 0 ≤ w) (hle : s1 ≤ s2) :
    bipolarSupContrib w s1 ≤ bipolarSupContrib w s2 := by
  unfold bipolarSupContrib
  by_cases h1 : halfRat ≤ s1
  · have h2 : halfRat ≤ s2 := Rat.le_trans h1 hle
    rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
        ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    exact mul_le_mul_nonneg_left hw (bipolarDelta_mono hle)
  · by_cases h2 : halfRat ≤ s2
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
      exact Rat.mul_nonneg hw (bipolarDelta_nonneg_of_ge_half h2)
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1),
          ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
      exact Rat.le_refl

theorem bipolarAttContrib_anti (w s1 s2 : Rat) (hw : 0 ≤ w) (hle : s1 ≤ s2) :
    bipolarAttContrib w s2 ≤ bipolarAttContrib w s1 := by
  unfold bipolarAttContrib
  by_cases h2 : halfRat ≤ s2
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
    by_cases h1 : halfRat ≤ s1
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn)]
      exact Rat.le_refl
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1)]
      have hpos : 0 ≤ -bipolarDelta s1 := by
        apply le_of_sub_nonneg
        have heq : -bipolarDelta s1 - 0 = 0 - bipolarDelta s1 := by grind
        rw [heq]
        exact Rat.le_of_lt (sub_pos_of_lt (bipolarDelta_neg_of_lt_half (lt_of_not_le_r h1)))
      exact Rat.mul_nonneg hw hpos
  · have h1 : ¬ (halfRat ≤ s1) := fun hp => h2 (Rat.le_trans hp hle)
    rw [ite_eq_right_iff.mpr (fun hp => absurd hp h2),
        ite_eq_right_iff.mpr (fun hp => absurd hp h1)]
    have hnd : -bipolarDelta s2 ≤ -bipolarDelta s1 := by
      apply le_of_sub_nonneg
      have heq : (-bipolarDelta s1) - (-bipolarDelta s2) = bipolarDelta s2 - bipolarDelta s1 := by grind
      rw [heq]
      exact sub_nonneg_of_le (bipolarDelta_mono hle)
    exact mul_le_mul_nonneg_left hw hnd

/-- Full-interval `[0, 1]` monotonicity of single-edge bipolar DF-QuAD across `σ = 1/2`. -/
theorem bipolar_dfquad_mono (tau w s1 s2 : Rat)
    (ht : isUnit tau) (hw : 0 ≤ w) (hle : s1 ≤ s2) :
    dfquadRaw tau (bipolarSupContrib w s1) (bipolarAttContrib w s1) ≤
      dfquadRaw tau (bipolarSupContrib w s2) (bipolarAttContrib w s2) := by
  have h1 := dfquadRaw_mono_support tau (bipolarSupContrib w s1) (bipolarSupContrib w s2)
    (bipolarAttContrib w s1) ht (bipolarSupContrib_mono w s1 s2 hw hle)
  have h2 := dfquadRaw_anti_attack tau (bipolarSupContrib w s2)
    (bipolarAttContrib w s2) (bipolarAttContrib w s1) ht (bipolarAttContrib_anti w s1 s2 hw hle)
  exact Rat.le_trans h1 h2

/-! ### 2. Arbitrary-Depth Multi-Slide DAG & Anti-Laundering Theorem -/

mutual
/-- Two-sorted finite multi-slide DAG (100% structural recursion, zero nested containers). -/
inductive DeckNode where
  | leaf (tau : Rat)
  | slide (tau : Rat) (sups : DeckEdges) (atts : DeckEdges)

inductive DeckEdges where
  | nil
  | cons (w : Rat) (src : DeckNode) (rest : DeckEdges)
end

/-- Summary of a list of evaluated edges: `(supContribs, supUndermines, atkContribs, maxActiveGround)`. -/
structure EdgeSummary where
  sups : List Rat
  undermines : List Rat
  atks : List Rat
  maxGround : Option Rat

def combineOptMax (g : Rat) : Option Rat → Option Rat
  | none => some g
  | some m => some (ratMax g m)

mutual
/-- Exact evaluator returning `(sigma, epistemic_ground)` for any finite `DeckNode`. -/
def evalDeck : DeckNode → Rat × Rat
  | .leaf tau => (tau, tau)
  | .slide tau sups atts =>
    let sSum := evalSupEdges sups
    let aList := evalAtkEdges atts
    let sVal := noisyOr sSum.sups
    let aVal := noisyOr (sSum.undermines ++ aList)
    let rawSig := dfquadRaw tau sVal aVal
    match sSum.maxGround with
    | some eSup =>
      let sig := if aVal ≤ sVal then ratMin rawSig (tau + (1 - tau) * eSup) else rawSig
      (sig, ratMin sig eSup)
    | none =>
      (rawSig, ratMin rawSig tau)

def evalSupEdges : DeckEdges → EdgeSummary
  | .nil => ⟨[], [], [], none⟩
  | .cons w src rest =>
    let p := evalDeck src
    let tl := evalSupEdges rest
    let mg := if halfRat ≤ p.1 then combineOptMax p.2 tl.maxGround else tl.maxGround
    ⟨bipolarSupContrib w p.1 :: tl.sups, bipolarAttContrib w p.1 :: tl.undermines, [], mg⟩

def evalAtkEdges : DeckEdges → List Rat
  | .nil => []
  | .cons w src rest =>
    let p := evalDeck src
    bipolarAtkEdgeContrib w p.1 :: evalAtkEdges rest
end

mutual
def validDeck : DeckNode → Prop
  | .leaf tau => isUnit tau
  | .slide tau sups atts => isUnit tau ∧ validEdges sups ∧ validEdges atts

def validEdges : DeckEdges → Prop
  | .nil => True
  | .cons w src rest => isUnit w ∧ validDeck src ∧ validEdges rest
end

mutual
def leavesBounded (B : Rat) : DeckNode → Prop
  | .leaf tau => tau ≤ B
  | .slide _ sups atts => leavesBoundedEdges B sups ∧ leavesBoundedEdges B atts

def leavesBoundedEdges (B : Rat) : DeckEdges → Prop
  | .nil => True
  | .cons _ src rest => leavesBounded B src ∧ leavesBoundedEdges B rest
end

mutual
def neutralSlidePriors : DeckNode → Prop
  | .leaf _ => True
  | .slide tau sups atts => tau = halfRat ∧ neutralEdges sups ∧ neutralEdges atts

def neutralEdges : DeckEdges → Prop
  | .nil => True
  | .cons _ src rest => neutralSlidePriors src ∧ neutralEdges rest
end

mutual
def hasActiveSupport : DeckNode → Prop
  | .leaf _ => True
  | .slide _ sups atts =>
    (∃ m, (evalSupEdges sups).maxGround = some m) ∧ activeEdges sups ∧ activeEdges atts

def activeEdges : DeckEdges → Prop
  | .nil => True
  | .cons _ src rest => hasActiveSupport src ∧ activeEdges rest
end

private theorem combineOptMax_spec (P : Rat → Prop) (g : Rat) (opt : Option Rat)
    (hg : P g) (hopt : ∀ m, opt = some m → P m) :
    ∀ res, combineOptMax g opt = some res → P res := by
  intro res hres
  cases opt with
  | none =>
    simp only [combineOptMax] at hres
    injection hres with heq
    subst heq
    exact hg
  | some m =>
    simp only [combineOptMax] at hres
    injection hres with heq
    subst heq
    unfold ratMax
    by_cases hle : m ≤ g
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)]; exact hg
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hle)]; exact hopt m rfl

mutual
/-- Mutual soundness theorem: for any valid finite DAG, `σ ∈ [0, 1]` and `E ∈ [0, 1]`. -/
theorem evalDeck_bounds : ∀ d : DeckNode, validDeck d → isUnit (evalDeck d).1 ∧ isUnit (evalDeck d).2
  | .leaf tau, ht => by
    simp only [evalDeck]
    exact ⟨ht, ht⟩
  | .slide tau sups atts, ⟨ht, hsups, hatts⟩ => by
    have ⟨hs_b, hu_b, hmg_b⟩ := evalSupEdges_bounds sups hsups
    have ha_b := evalAtkEdges_bounds atts hatts
    have hs_u : isUnit (noisyOr (evalSupEdges sups).sups) := noisyOr_bounds _ hs_b
    have ha_mem : ∀ x ∈ (evalSupEdges sups).undermines ++ evalAtkEdges atts, isUnit x := by
      intro x hx
      rw [List.mem_append] at hx
      rcases hx with h1 | h2
      · exact hu_b x h1
      · exact ha_b x h2
    have ha_u : isUnit (noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts)) :=
      noisyOr_bounds _ ha_mem
    have hraw_u : isUnit (dfquadRaw tau (noisyOr (evalSupEdges sups).sups)
        (noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts))) :=
      dfquadRaw_bounds tau _ _ ht hs_u ha_u
    simp only [evalDeck]
    cases hm : (evalSupEdges sups).maxGround with
    | none =>
      exact ⟨hraw_u, ⟨le_ratMin hraw_u.1 ht.1, Rat.le_trans (ratMin_le_left _ _) hraw_u.2⟩⟩
    | some eSup =>
      have he_u : isUnit eSup := hmg_b eSup hm
      have hcap_u : isUnit (tau + (1 - tau) * eSup) := by
        have h1t := one_sub_bounds ht
        have hprod_nn : 0 ≤ (1 - tau) * eSup := Rat.mul_nonneg h1t.1 he_u.1
        have hprod_le : (1 - tau) * eSup ≤ 1 - tau := by
          have hm1 := mul_le_mul_nonneg_left h1t.1 he_u.2
          rwa [Rat.mul_one] at hm1
        refine ⟨Rat.le_trans ht.1 (le_add_of_nonneg hprod_nn), ?_⟩
        have hsum := add_le_add_left_r (c := tau) hprod_le
        have hcancel : tau + (1 - tau) = 1 := by grind
        rwa [hcancel] at hsum
      dsimp only
      by_cases has : noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) ≤
          noisyOr (evalSupEdges sups).sups
      · rw [ite_eq_left_iff.mpr (fun hn => absurd has hn)]
        have hsig_u : isUnit (ratMin (dfquadRaw tau (noisyOr (evalSupEdges sups).sups)
            (noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts)))
            (tau + (1 - tau) * eSup)) :=
          ⟨le_ratMin hraw_u.1 hcap_u.1, Rat.le_trans (ratMin_le_left _ _) hraw_u.2⟩
        exact ⟨hsig_u, ⟨le_ratMin hsig_u.1 he_u.1, Rat.le_trans (ratMin_le_left _ _) hsig_u.2⟩⟩
      · rw [ite_eq_right_iff.mpr (fun hp => absurd hp has)]
        exact ⟨hraw_u, ⟨le_ratMin hraw_u.1 he_u.1, Rat.le_trans (ratMin_le_left _ _) hraw_u.2⟩⟩

theorem evalSupEdges_bounds : ∀ es : DeckEdges, validEdges es →
    (∀ x ∈ (evalSupEdges es).sups, isUnit x) ∧
    (∀ x ∈ (evalSupEdges es).undermines, isUnit x) ∧
    (∀ m, (evalSupEdges es).maxGround = some m → isUnit m)
  | .nil, _ => ⟨(fun _ h => nomatch h), (fun _ h => nomatch h), (fun _ h => nomatch h)⟩
  | .cons w src rest, ⟨hw, hsrc, hrest⟩ => by
    have ⟨hs_u, hg_u⟩ := evalDeck_bounds src hsrc
    have ⟨ihs, ihu, ihmg⟩ := evalSupEdges_bounds rest hrest
    refine ⟨?_, ?_, ?_⟩
    · intro x hx
      simp only [evalSupEdges, List.mem_cons] at hx
      rcases hx with rfl | htl
      · exact bipolarSupContrib_bounds w (evalDeck src).1 hw hs_u
      · exact ihs x htl
    · intro x hx
      simp only [evalSupEdges, List.mem_cons] at hx
      rcases hx with rfl | htl
      · exact bipolarAttContrib_bounds w (evalDeck src).1 hw hs_u
      · exact ihu x htl
    · intro m hm
      simp only [evalSupEdges] at hm
      by_cases hge : halfRat ≤ (evalDeck src).1
      · rw [ite_eq_left_iff.mpr (fun hn => absurd hge hn)] at hm
        exact combineOptMax_spec isUnit (evalDeck src).2 (evalSupEdges rest).maxGround hg_u ihmg m hm
      · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hge)] at hm
        exact ihmg m hm

theorem evalAtkEdges_bounds : ∀ es : DeckEdges, validEdges es →
    ∀ x ∈ evalAtkEdges es, isUnit x
  | .nil, _ => fun _ h => nomatch h
  | .cons w src rest, ⟨hw, hsrc, hrest⟩ => by
    have ⟨hs_u, _⟩ := evalDeck_bounds src hsrc
    have ih := evalAtkEdges_bounds rest hrest
    intro x hx
    simp only [evalAtkEdges, List.mem_cons] at hx
    rcases hx with rfl | htl
    · exact bipolarAtkEdgeContrib_bounds w (evalDeck src).1 hw hs_u
    · exact ih x htl
end

/-- If no supporting child is active (`maxGround = none`), total support aggregation is `0`. -/
private theorem supEdges_none_zero : ∀ es : DeckEdges,
    (evalSupEdges es).maxGround = none → noisyOr (evalSupEdges es).sups = 0
  | .nil, _ => noisyOr_nil
  | .cons w src rest, hnone => by
    simp only [evalSupEdges] at hnone ⊢
    by_cases hge : halfRat ≤ (evalDeck src).1
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hge hn)] at hnone
      cases htl : (evalSupEdges rest).maxGround with
      | none => rw [htl] at hnone; simp only [combineOptMax] at hnone; cases hnone
      | some m => rw [htl] at hnone; simp only [combineOptMax] at hnone; cases hnone
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hge)] at hnone
      have h0 : bipolarSupContrib w (evalDeck src).1 = 0 := by
        unfold bipolarSupContrib
        exact ite_eq_right_iff.mpr (fun hp => absurd hp hge)
      rw [h0, noisyOr_zero_cons]
      exact supEdges_none_zero rest hnone

/-- When a slide has no active (`σ ≥ 1/2`) supporting child, its strength never exceeds `1/2`. -/
theorem evalDeck_no_active_sup_le_half (sups atts : DeckEdges)
    (hsups : validEdges sups) (hatts : validEdges atts)
    (hnone : (evalSupEdges sups).maxGround = none) :
    (evalDeck (.slide halfRat sups atts)).1 ≤ halfRat := by
  have ⟨_, hu_b, _⟩ := evalSupEdges_bounds sups hsups
  have ha_b := evalAtkEdges_bounds atts hatts
  have ha_nn : 0 ≤ noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) := by
    refine (noisyOr_bounds _ ?_).1
    intro x hx
    rw [List.mem_append] at hx
    rcases hx with h1 | h2
    · exact hu_b x h1
    · exact ha_b x h2
  simp only [evalDeck, hnone, supEdges_none_zero sups hnone]
  unfold dfquadRaw
  by_cases hle : noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) ≤ 0
  · rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)]
    have h0 : noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) = 0 :=
      Rat.le_antisymm hle ha_nn
    rw [h0]; grind
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hle)]
    exact sub_le_self_r (Rat.mul_nonneg halfRat_nonneg (sub_nonneg_of_le (le_of_not_le_r hle)))

mutual
/-- **Universal Anti-Laundering Theorem**: for any finite DAG of arbitrary depth and fan-in,
    if every leaf has `τ ≤ B` (`B ∈ [0, 1]`), every slide has prior `1/2`, and every slide
    rests on at least one active supporting child, then `E ≤ B` and `σ ≤ 1/2 + (1/2) * B`. -/
theorem evalDeck_anti_laundering_bound (B : Rat) (hB : isUnit B) :
    ∀ d : DeckNode, validDeck d → leavesBounded B d → neutralSlidePriors d → hasActiveSupport d →
      (evalDeck d).2 ≤ B ∧ (evalDeck d).1 ≤ halfRat + halfRat * B
  | .leaf tau, _, hlb, _, _ => by
    simp only [evalDeck]
    refine ⟨hlb, ?_⟩
    apply le_of_sub_nonneg
    have h2 := two_mul_half
    have hdiff : (halfRat + halfRat * B) - tau = halfRat * (1 - B) + (B - tau) := by grind
    rw [hdiff]
    exact add_nonneg_r (Rat.mul_nonneg halfRat_nonneg (sub_nonneg_of_le hB.2)) (sub_nonneg_of_le hlb)
  | .slide tau sups atts, ⟨_, hsups, _⟩, ⟨hlbs, _⟩, ⟨htau, hns, _⟩, ⟨hact, hacts, _⟩ => by
    subst htau
    have hsup_mg := evalSupEdges_maxGround_le B hB sups hsups hlbs hns hacts
    simp only [evalDeck]
    cases hm : (evalSupEdges sups).maxGround with
    | none =>
      rcases hact with ⟨m, hm'⟩
      rw [hm] at hm'
      cases hm'
    | some eSup =>
      have he_le : eSup ≤ B := hsup_mg eSup hm
      dsimp only
      by_cases has : noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) ≤
          noisyOr (evalSupEdges sups).sups
      · rw [ite_eq_left_iff.mpr (fun hn => absurd has hn)]
        have hcap_le : halfRat + (1 - halfRat) * eSup ≤ halfRat + halfRat * B := by
          have h2 := two_mul_half
          have heq : (1 - halfRat) * eSup = halfRat * eSup := by grind
          rw [heq]
          exact add_le_add_left_r (mul_le_mul_nonneg_left halfRat_nonneg he_le)
        exact ⟨Rat.le_trans (ratMin_le_right _ _) he_le,
               Rat.le_trans (ratMin_le_right _ _) hcap_le⟩
      · rw [ite_eq_right_iff.mpr (fun hp => absurd hp has)]
        have hlt : noisyOr (evalSupEdges sups).sups <
            noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts) :=
          lt_of_not_le_r has
        have hraw_le_half : dfquadRaw halfRat (noisyOr (evalSupEdges sups).sups)
            (noisyOr ((evalSupEdges sups).undermines ++ evalAtkEdges atts)) ≤ halfRat := by
          unfold dfquadRaw
          rw [ite_eq_right_iff.mpr (fun hp => absurd hp has)]
          exact sub_le_self_r (Rat.mul_nonneg halfRat_nonneg (sub_nonneg_of_le (Rat.le_of_lt hlt)))
        have hhalf_le : halfRat ≤ halfRat + halfRat * B :=
          le_add_of_nonneg (Rat.mul_nonneg halfRat_nonneg hB.1)
        exact ⟨Rat.le_trans (ratMin_le_right _ _) he_le,
               Rat.le_trans hraw_le_half hhalf_le⟩

theorem evalSupEdges_maxGround_le (B : Rat) (hB : isUnit B) :
    ∀ es : DeckEdges, validEdges es → leavesBoundedEdges B es → neutralEdges es → activeEdges es →
      ∀ m, (evalSupEdges es).maxGround = some m → m ≤ B
  | .nil, _, _, _, _ => fun _ h => nomatch h
  | .cons _ src rest, ⟨_, hsrc, hrest⟩, ⟨hlbs, hlbr⟩, ⟨hns, hnr⟩, ⟨hacts, hactr⟩ => by
    have hg := (evalDeck_anti_laundering_bound B hB src hsrc hlbs hns hacts).1
    have ih := evalSupEdges_maxGround_le B hB rest hrest hlbr hnr hactr
    intro m hm
    simp only [evalSupEdges] at hm
    by_cases hge : halfRat ≤ (evalDeck src).1
    · rw [ite_eq_left_iff.mpr (fun hn => absurd hge hn)] at hm
      exact combineOptMax_spec (fun x => x ≤ B) (evalDeck src).2 (evalSupEdges rest).maxGround hg ih m hm
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hge)] at hm
      exact ih m hm
end

/-- **Hypothesis-Only Corollary**: at any finite DAG depth and fan-in, if every leaf is a
    hypothesis (`τ ≤ 3/10`), then the final slide strength satisfies `σ ≤ 13/20 < 7/10`. -/
theorem evalDeck_hypothesis_only_never_passes (d : DeckNode)
    (hv : validDeck d) (hlb : leavesBounded (Rat.divInt 3 10) d)
    (hnp : neutralSlidePriors d) (hact : hasActiveSupport d) :
    (evalDeck d).1 ≤ Rat.divInt 13 20 ∧ (evalDeck d).1 < Rat.divInt 7 10 := by
  have hB : isUnit (Rat.divInt 3 10) := by
    rw [Rat.divInt_eq_div]
    exact ⟨div_nonneg_r (by decide) (by decide), div_le_one_r (by decide) (by decide)⟩
  have hbound := (evalDeck_anti_laundering_bound (Rat.divInt 3 10) hB d hv hlb hnp hact).2
  have heq : halfRat + halfRat * Rat.divInt 3 10 = Rat.divInt 13 20 := by
    rw [Rat.divInt_eq_div, Rat.divInt_eq_div]
    simp only [halfRat, Rat.div_def]
    grind
  rw [heq] at hbound
  have hlt : Rat.divInt 13 20 < Rat.divInt 7 10 := by decide
  exact ⟨hbound, lt_of_le_of_lt_r hbound hlt⟩

/-! ### 3. 2-Point Affine Normalization -/

/-- Scale- and offset-free 2-point affine calibration: `(x - lo) / (hi - lo)`. -/
def affineNorm (lo hi x : Rat) : Rat := (x - lo) / (hi - lo)

theorem affineNorm_at_lo (lo hi : Rat) :
    affineNorm lo hi lo = 0 := by
  unfold affineNorm
  have h : lo - lo = 0 := by grind
  rw [h, Rat.div_def, Rat.zero_mul]

theorem affineNorm_at_hi (lo hi : Rat) (hne : hi - lo ≠ 0) :
    affineNorm lo hi hi = 1 := by
  unfold affineNorm
  rw [Rat.div_def, Rat.mul_inv_cancel (hi - lo) hne]

theorem affineNorm_mono (lo hi x1 x2 : Rat) (hlt : lo < hi) (hx : x1 ≤ x2) :
    affineNorm lo hi x1 ≤ affineNorm lo hi x2 := by
  unfold affineNorm
  have hden : 0 < hi - lo := sub_pos_of_lt hlt
  have hnum : x1 - lo ≤ x2 - lo := sub_le_sub_right_r hx
  exact div_le_div_of_nonneg_right hnum hden

/-- Exact invariance under any strictly positive affine transformation `x ↦ α * x + β`. -/
theorem affineNorm_positive_affine_invariant (lo hi x alpha beta : Rat)
    (halpha : alpha ≠ 0) :
    affineNorm (alpha * lo + beta) (alpha * hi + beta) (alpha * x + beta) =
      affineNorm lo hi x := by
  unfold affineNorm
  have hn : (alpha * x + beta) - (alpha * lo + beta) = alpha * (x - lo) := by grind
  have hd : (alpha * hi + beta) - (alpha * lo + beta) = alpha * (hi - lo) := by grind
  rw [hn, hd]
  rw [Rat.div_def, Rat.div_def]
  have hinv : (alpha * (hi - lo))⁻¹ = (hi - lo)⁻¹ * alpha⁻¹ := by
    rw [Rat.inv_mul_rev]
  rw [hinv]
  calc alpha * (x - lo) * ((hi - lo)⁻¹ * alpha⁻¹)
      = (alpha * alpha⁻¹) * ((x - lo) * (hi - lo)⁻¹) := by grind
    _ = 1 * ((x - lo) * (hi - lo)⁻¹) := by rw [Rat.mul_inv_cancel alpha halpha]
    _ = (x - lo) * (hi - lo)⁻¹ := by rw [Rat.one_mul]

end SlideStack.DeckArgument
