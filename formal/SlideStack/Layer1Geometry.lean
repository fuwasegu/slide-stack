/-!
# Layer 1 Geometry & Logit Prior Mean-Centering Formal Proofs

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs for:
  1. Model-independent 1 AU relative abstraction depth (`layer1_geometry.py`):
     - shift invariance (`x ↦ x + c, p ↦ p + c`)
     - non-zero scale invariance (`x, p, u ↦ α·x, α·p, α·u`)
     - reflexivity (`depth(p | p) = 0`) and cocycle additivity
  2. 4-class logit Prior Mean-Centering (`layer2_argument.py`):
     - invariance to constant logit offset across choices `(A, B, C, D)`
     - exact cancellation of additive class prior bias
-/

namespace SlideStack.Layer1Geometry

/-- Relative abstraction depth in Anchor Units (1 AU). -/
def depthAU (xProj pProj auScale : Rat) : Rat :=
  (xProj - pProj) / auScale

theorem au_shift_invariance (x p c au : Rat) :
    depthAU (x + c) (p + c) au = depthAU x p au := by
  simp only [depthAU]
  have h : (x + c) - (p + c) = x - p := by grind
  rw [h]

theorem au_scale_invariance (x p alpha au : Rat) (hα : alpha ≠ 0) :
    depthAU (alpha * x) (alpha * p) (alpha * au) = depthAU x p au := by
  simp only [depthAU]
  by_cases hau : au = 0
  · subst hau
    simp [Rat.div_def]
  · have hmul_ne : alpha * au ≠ 0 := fun h0 =>
      match Rat.mul_eq_zero.mp h0 with
      | Or.inl h1 => hα h1
      | Or.inr h2 => hau h2
    have hinv_eq : (alpha * au)⁻¹ = alpha⁻¹ * au⁻¹ := by
      have hprod : (alpha * au) * (alpha⁻¹ * au⁻¹) = 1 := by
        calc (alpha * au) * (alpha⁻¹ * au⁻¹)
            = (alpha * alpha⁻¹) * (au * au⁻¹) := by grind
          _ = 1 * 1 := by rw [Rat.mul_inv_cancel alpha hα, Rat.mul_inv_cancel au hau]
          _ = 1 := by rw [Rat.one_mul]
      have hL := congrArg ((alpha * au)⁻¹ * ·) hprod
      rw [← Rat.mul_assoc, Rat.inv_mul_cancel (alpha * au) hmul_ne, Rat.one_mul, Rat.mul_one] at hL
      exact hL.symm
    rw [Rat.div_def, Rat.div_def, hinv_eq]
    calc (alpha * x - alpha * p) * (alpha⁻¹ * au⁻¹)
        = (alpha * alpha⁻¹) * ((x - p) * au⁻¹) := by grind
      _ = 1 * ((x - p) * au⁻¹) := by rw [Rat.mul_inv_cancel alpha hα]
      _ = (x - p) * au⁻¹ := by rw [Rat.one_mul]

theorem au_self_zero (p au : Rat) :
    depthAU p p au = 0 := by
  simp only [depthAU, Rat.div_def]
  have h : p - p = 0 := by grind
  rw [h, Rat.zero_mul]

theorem au_cocycle (x y z au : Rat) :
    depthAU x y au + depthAU y z au = depthAU x z au := by
  simp only [depthAU, Rat.div_def, ← Rat.add_mul]
  have h : (x - y) + (y - z) = x - z := by grind
  rw [h]

/-- Mean of 4-class logits `(zA, zB, zC, zD)`. -/
def mean4 (z : Rat × Rat × Rat × Rat) : Rat :=
  (z.1 + z.2.1 + z.2.2.1 + z.2.2.2) / 4

/-- Center a 4-class logit vector by subtracting its own mean. -/
def center4 (z : Rat × Rat × Rat × Rat) : Rat × Rat × Rat × Rat :=
  let m := mean4 z
  (z.1 - m, z.2.1 - m, z.2.2.1 - m, z.2.2.2 - m)

/-- Add a constant offset to all 4 choices. -/
def addConst4 (z : Rat × Rat × Rat × Rat) (c : Rat) : Rat × Rat × Rat × Rat :=
  (z.1 + c, z.2.1 + c, z.2.2.1 + c, z.2.2.2 + c)

/-- Componentwise addition of 4-class vectors. -/
def add4 (z b : Rat × Rat × Rat × Rat) : Rat × Rat × Rat × Rat :=
  (z.1 + b.1, z.2.1 + b.2.1, z.2.2.1 + b.2.2.1, z.2.2.2 + b.2.2.2)

/-- Componentwise subtraction of 4-class vectors. -/
def sub4 (z b : Rat × Rat × Rat × Rat) : Rat × Rat × Rat × Rat :=
  (z.1 - b.1, z.2.1 - b.2.1, z.2.2.1 - b.2.2.1, z.2.2.2 - b.2.2.2)

/-- Adding any constant offset `c` across choices leaves centered logits strictly unchanged. -/
theorem prior_mean_centering_shift_invariant (z : Rat × Rat × Rat × Rat) (c : Rat) :
    center4 (addConst4 z c) = center4 z := by
  rcases z with ⟨a, b, d, e⟩
  simp only [center4, addConst4, mean4, Rat.div_def]
  grind

/-- Subtracting an estimated additive prior bias `b` cancels it exactly after centering. -/
theorem prior_mean_centering_cancels_bias (z b : Rat × Rat × Rat × Rat) :
    sub4 (center4 (add4 z b)) (center4 b) = center4 z := by
  rcases z with ⟨z1, z2, z3, z4⟩
  rcases b with ⟨b1, b2, b3, b4⟩
  simp only [add4, sub4, center4, mean4, Rat.div_def]
  grind

end SlideStack.Layer1Geometry
