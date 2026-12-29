import SlideStack.RatOrder
import SlideStack.Layer1Geometry

/-!
# Layer 1 Global & Structural Math Formal Proofs

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs for the 4 scale-free
Layer 1 analysis tools in `mcp/slide_logic/layer1_geometry.py`:
  1. Positive scale invariance of dimensionless ratios (jump, detour, ANOVA energy).
  2. Facility Location objective (`rank_information_contribution`):
     non-negativity, monotonicity, subset monotonicity, submodularity (diminishing returns),
     zero marginal gain on duplicates, and leave-one-out non-negativity.
  3. Gram matrix positive semi-definiteness & Covering Radius monotonicity
     (`audit_mece_coverage`).
  4. Two-Way ANOVA double-centering (`lint_matrix_axes`):
     exact zero row/column sums for effects and residuals, and exact rational
     sum-of-squares decomposition `SST = SS_row + SS_col + SS_resid`.
  5. Discrete 1D trajectory geometry (`lint_deck_flow`):
     triangle inequality (`pathLen >= disp`), tortuosity `>= 1`, exact equality `= 1`
     on monotone paths, and translation invariance.
-/

namespace SlideStack.Layer1Global

open SlideStack.RatOrder
open SlideStack.Layer1Geometry

/-! ### 1. Positive Scale Invariance of Dimensionless Ratios -/

private theorem cancel_mul_div (alpha a b : Rat) (hα : alpha ≠ 0) :
    (alpha * a) / (alpha * b) = a / b := by
  by_cases hb : b = 0
  · subst hb
    simp only [Rat.mul_zero, Rat.div_def]
    grind
  · have hab : alpha * b ≠ 0 := fun h0 =>
      match Rat.mul_eq_zero.mp h0 with
      | Or.inl h1 => hα h1
      | Or.inr h2 => hb h2
    have hinv : (alpha * b)⁻¹ = alpha⁻¹ * b⁻¹ := by
      have hp : (alpha * b) * (alpha⁻¹ * b⁻¹) = 1 := by
        calc (alpha * b) * (alpha⁻¹ * b⁻¹)
            = (alpha * alpha⁻¹) * (b * b⁻¹) := by grind
          _ = 1 * 1 := by rw [Rat.mul_inv_cancel alpha hα, Rat.mul_inv_cancel b hb]
          _ = 1 := by rw [Rat.one_mul]
      have hL := congrArg ((alpha * b)⁻¹ * ·) hp
      rw [← Rat.mul_assoc, Rat.inv_mul_cancel (alpha * b) hab, Rat.one_mul, Rat.mul_one] at hL
      exact hL.symm
    rw [Rat.div_def, Rat.div_def, hinv]
    calc (alpha * a) * (alpha⁻¹ * b⁻¹)
        = (alpha * alpha⁻¹) * (a * b⁻¹) := by grind
      _ = 1 * (a * b⁻¹) := by rw [Rat.mul_inv_cancel alpha hα]
      _ = a * b⁻¹ := by rw [Rat.one_mul]

/-- Any dimensionless ratio `a / b` is invariant under uniform non-zero scaling. -/
theorem ratio_scale_invariant (alpha a b : Rat) (hα : alpha ≠ 0) :
    (alpha * a) / (alpha * b) = a / b :=
  cancel_mul_div alpha a b hα

/-- Local geometric detour ratio `(d1 + d2) / (2 * d3)` is strictly scale invariant. -/
theorem detour_ratio_scale_invariant (alpha d1 d2 d3 : Rat) (hα : alpha ≠ 0) :
    (alpha * d1 + alpha * d2) / (2 * (alpha * d3)) = (d1 + d2) / (2 * d3) := by
  have hnum : alpha * d1 + alpha * d2 = alpha * (d1 + d2) := by grind
  have hden : (2 : Rat) * (alpha * d3) = alpha * (2 * d3) := by grind
  rw [hnum, hden]
  exact cancel_mul_div alpha (d1 + d2) (2 * d3) hα

/-- Two-Way ANOVA energy concentration ratio `e / mean_e` is invariant under vector scaling `α`. -/
theorem anova_energy_ratio_scale_invariant (alpha e m : Rat) (hα : alpha ≠ 0) :
    ((alpha * alpha) * e) / ((alpha * alpha) * m) = e / m := by
  have hα2 : alpha * alpha ≠ 0 := fun h0 =>
    match Rat.mul_eq_zero.mp h0 with
    | Or.inl h => hα h
    | Or.inr h => hα h
  exact cancel_mul_div (alpha * alpha) e m hα2

/-! ### 2. Facility Location Submodularity (`rank_information_contribution`) -/

/-- Coverage of target `j` by subset `S` under non-negative similarity `sim`. -/
def flCov (sim : Nat → Nat → Rat) : List Nat → Nat → Rat
  | [], _ => 0
  | a :: as, j => ratMax (sim a j) (flCov sim as j)

/-- Facility Location objective `F(S) = ∑_{j ∈ V} max_{a ∈ S} sim(a, j)`. -/
def flVal (sim : Nat → Nat → Rat) (V S : List Nat) : Rat :=
  sumRat (V.map (flCov sim S))

theorem flCov_nonneg (sim : Nat → Nat → Rat) (hnn : ∀ i j, 0 ≤ sim i j) :
    ∀ (S : List Nat) (j : Nat), 0 ≤ flCov sim S j
  | [], _ => Rat.le_refl
  | a :: _, j => Rat.le_trans (hnn a j) (le_ratMax_left _ _)

theorem flVal_nonneg (sim : Nat → Nat → Rat) (hnn : ∀ i j, 0 ≤ sim i j)
    (V S : List Nat) : 0 ≤ flVal sim V S := by
  apply sumRat_nonneg
  intro x hx
  rcases List.mem_map.mp hx with ⟨j, _, rfl⟩
  exact flCov_nonneg sim hnn S j

theorem flCov_mono_cons (sim : Nat → Nat → Rat) (x : Nat) (S : List Nat) (j : Nat) :
    flCov sim S j ≤ flCov sim (x :: S) j :=
  le_ratMax_right (sim x j) (flCov sim S j)

private theorem sumRat_map_le {α : Type} (f g : α → Rat) :
    ∀ xs : List α, (∀ x ∈ xs, f x ≤ g x) → sumRat (xs.map f) ≤ sumRat (xs.map g)
  | [], _ => Rat.le_refl
  | x :: xs, h =>
    add_le_add_r (h x List.mem_cons_self)
      (sumRat_map_le f g xs (fun y hy => h y (List.mem_cons_of_mem x hy)))

private theorem sumRat_map_sub {α : Type} (f g : α → Rat) :
    ∀ xs : List α,
      sumRat (xs.map (fun x => f x - g x)) = sumRat (xs.map f) - sumRat (xs.map g)
  | [] => by simp only [List.map_nil, sumRat_nil]; grind
  | x :: xs => by
    simp only [List.map_cons, sumRat_cons, sumRat_map_sub f g xs]
    grind

/-- Monotonicity of Facility Location objective under element insertion. -/
theorem flVal_mono_cons (sim : Nat → Nat → Rat) (V : List Nat) (x : Nat) (S : List Nat) :
    flVal sim V S ≤ flVal sim V (x :: S) :=
  sumRat_map_le _ _ V (fun j _ => flCov_mono_cons sim x S j)

/-- Leave-one-out marginal contribution is always non-negative. -/
theorem flVal_loo_nonneg (sim : Nat → Nat → Rat) (V : List Nat) (x : Nat) (S : List Nat) :
    0 ≤ flVal sim V (x :: S) - flVal sim V S :=
  sub_nonneg_of_le (flVal_mono_cons sim V x S)

theorem flCov_mem_le (sim : Nat → Nat → Rat) {a : Nat} :
    ∀ {S : List Nat}, a ∈ S → ∀ j : Nat, sim a j ≤ flCov sim S j
  | [], h, _ => nomatch h
  | b :: bs, h, j => by
    cases h with
    | head => exact le_ratMax_left (sim a j) (flCov sim bs j)
    | tail _ ht => exact Rat.le_trans (flCov_mem_le sim ht j) (le_ratMax_right _ _)

theorem flCov_subset_le_nonneg (sim : Nat → Nat → Rat) (hnn : ∀ i j, 0 ≤ sim i j) :
    ∀ {A B : List Nat}, (∀ a ∈ A, a ∈ B) → ∀ j : Nat, flCov sim A j ≤ flCov sim B j
  | [], B, _, j => flCov_nonneg sim hnn B j
  | a :: _, _, hsub, j =>
    ratMax_le _ _ _
      (flCov_mem_le sim (hsub a List.mem_cons_self) j)
      (flCov_subset_le_nonneg sim hnn (fun y hy => hsub y (List.mem_cons_of_mem a hy)) j)

private theorem ratMax_gain_antitone {s a b : Rat} (hle : a ≤ b) :
    ratMax s b - b ≤ ratMax s a - a := by
  by_cases hsb : s ≤ b
  · rw [ratMax_eq_right hsb]
    have h0 : b - b = 0 := by grind
    rw [h0]
    exact sub_nonneg_of_le (le_ratMax_right s a)
  · have hbt : b ≤ s := le_of_not_le_r hsb
    have hat : a ≤ s := Rat.le_trans hle hbt
    rw [ratMax_eq_left hbt, ratMax_eq_left hat]
    exact sub_le_sub_left_r hle

/-- Pointwise submodularity (diminishing returns) of Facility Location coverage. -/
theorem flCov_submodular_pointwise (sim : Nat → Nat → Rat) (x : Nat) (A B : List Nat) (j : Nat)
    (hle : flCov sim A j ≤ flCov sim B j) :
    flCov sim (x :: B) j - flCov sim B j ≤ flCov sim (x :: A) j - flCov sim A j :=
  ratMax_gain_antitone hle

/-- **Submodularity of Facility Location**: adding `x` to a larger set `B` yields
    a marginal gain no greater than adding `x` to a smaller set `A`. -/
theorem flVal_submodular_subset (sim : Nat → Nat → Rat) (hnn : ∀ i j, 0 ≤ sim i j)
    (V A B : List Nat) (x : Nat) (hsub : ∀ a ∈ A, a ∈ B) :
    flVal sim V (x :: B) - flVal sim V B ≤ flVal sim V (x :: A) - flVal sim V A := by
  unfold flVal
  rw [← sumRat_map_sub, ← sumRat_map_sub]
  apply sumRat_map_le
  intro j _
  exact flCov_submodular_pointwise sim x A B j (flCov_subset_le_nonneg sim hnn hsub j)

/-- Exact zero marginal information gain when adding a duplicate item already in `S`. -/
theorem flVal_duplicate_zero_gain (sim : Nat → Nat → Rat) (V S : List Nat) (x : Nat)
    (hmem : x ∈ S) :
    flVal sim V (x :: S) - flVal sim V S = 0 := by
  have heq : V.map (flCov sim (x :: S)) = V.map (flCov sim S) := by
    apply List.map_congr_left
    intro j _
    exact ratMax_eq_right (flCov_mem_le sim hmem j)
  unfold flVal
  rw [heq]
  grind

/-! ### 3. Gram Matrix Positive Semi-Definiteness & Covering Radius (`audit_mece_coverage`) -/

/-- Linear combination `∑ c_i • v_i` in `ℚ^d`. -/
def linComb (d : Nat) : List (Rat × List Rat) → List Rat
  | [] => vecZero d
  | (c, v) :: rest => vecAdd (vecScale c v) (linComb d rest)

/-- Gram quadratic form `∑_i ∑_j c_i c_j ⟨v_i, v_j⟩`. -/
def gramQuadForm (pairs : List (Rat × List Rat)) : Rat :=
  sumRat (pairs.map (fun p =>
    sumRat (pairs.map (fun q => p.1 * q.1 * dot p.2 q.2))))

theorem linComb_length (d : Nat) :
    ∀ ps : List (Rat × List Rat), (∀ p ∈ ps, p.2.length = d) → (linComb d ps).length = d
  | [], _ => vecZero_length d
  | (c, v) :: rest, h => by
    have hv : (vecScale c v).length = d := by
      rw [vecScale_length, (h (c, v) List.mem_cons_self)]
    have hrest : (linComb d rest).length = d :=
      linComb_length d rest (fun p hp => h p (List.mem_cons_of_mem _ hp))
    simp only [linComb]
    rw [vecAdd_length (vecScale c v) (linComb d rest) (Eq.trans hv hrest.symm), hv]

theorem dot_linComb_right (d : Nat) (u : List Rat) :
    ∀ ps : List (Rat × List Rat), (∀ p ∈ ps, p.2.length = d) →
      dot u (linComb d ps) = sumRat (ps.map (fun p => p.1 * dot u p.2))
  | [], _ => by
    simp only [linComb, List.map_nil, sumRat_nil]
    exact dot_zero_right u d
  | (c, v) :: rest, h => by
    have hv : (vecScale c v).length = d := by
      rw [vecScale_length, (h (c, v) List.mem_cons_self)]
    have hrest : (linComb d rest).length = d :=
      linComb_length d rest (fun p hp => h p (List.mem_cons_of_mem _ hp))
    simp only [linComb, List.map_cons, sumRat_cons]
    rw [dot_add_right u (vecScale c v) (linComb d rest) (Eq.trans hv hrest.symm),
        dot_scale_right c u v,
        dot_linComb_right d u rest (fun p hp => h p (List.mem_cons_of_mem _ hp))]

private theorem gramRow_eq (d : Nat) (full : List (Rat × List Rat))
    (hfull : ∀ p ∈ full, p.2.length = d) :
    ∀ row : List (Rat × List Rat), (∀ p ∈ row, p.2.length = d) →
      sumRat (row.map (fun p =>
        sumRat (full.map (fun q => p.1 * q.1 * dot p.2 q.2)))) =
      dot (linComb d row) (linComb d full)
  | [], _ => by
    simp only [List.map_nil, sumRat_nil, linComb]
    exact (dot_zero_left d (linComb d full)).symm
  | (c, v) :: rest, hrow => by
    have hv : (vecScale c v).length = d := by
      rw [vecScale_length, (hrow (c, v) List.mem_cons_self)]
    have hrest : (linComb d rest).length = d :=
      linComb_length d rest (fun p hp => hrow p (List.mem_cons_of_mem _ hp))
    simp only [List.map_cons, sumRat_cons, linComb]
    rw [dot_add_left (vecScale c v) (linComb d rest) (linComb d full) (Eq.trans hv hrest.symm),
        dot_scale_left c v (linComb d full),
        dot_linComb_right d v full hfull,
        ← gramRow_eq d full hfull rest (fun p hp => hrow p (List.mem_cons_of_mem _ hp))]
    have hpull : ∀ xs : List (Rat × List Rat),
        sumRat (xs.map (fun q => c * q.1 * dot v q.2)) =
          c * sumRat (xs.map (fun q => q.1 * dot v q.2)) := by
      intro xs; induction xs with
      | nil => simp only [List.map_nil, sumRat_nil]; grind
      | cons q qs ih => simp only [List.map_cons, sumRat_cons, ih]; grind
    rw [hpull full]

/-- Exact quadratic identity: `cᵀ G c = ‖∑ c_i v_i‖²`. -/
theorem gramQuadForm_eq_dot_self (d : Nat) (ps : List (Rat × List Rat))
    (hdim : ∀ p ∈ ps, p.2.length = d) :
    gramQuadForm ps = dot (linComb d ps) (linComb d ps) :=
  gramRow_eq d ps hdim ps hdim

/-- **Positive semi-definiteness of the Gram matrix** in arbitrary dimension `ℚ^d`. -/
theorem gram_matrix_psd (d : Nat) (ps : List (Rat × List Rat))
    (hdim : ∀ p ∈ ps, p.2.length = d) :
    0 ≤ gramQuadForm ps := by
  rw [gramQuadForm_eq_dot_self d ps hdim]
  exact dot_self_nonneg (linComb d ps)

/-- Minimum distance from reference aspect `q` to a non-empty bullet set `a :: rest`. -/
def minDistNE (dist : Nat → Nat → Rat) (a : Nat) : List Nat → Nat → Rat
  | [], q => dist q a
  | b :: bs, q => ratMin (dist q b) (minDistNE dist a bs q)

/-- Adding a new bullet never increases distance to any reference aspect. -/
theorem minDistNE_anti_cons (dist : Nat → Nat → Rat) (x a : Nat) (rest : List Nat) (q : Nat) :
    minDistNE dist a (x :: rest) q ≤ minDistNE dist a rest q :=
  ratMin_le_right (dist q x) (minDistNE dist a rest q)

/-- Maximum over a list of aspect distances (`0` when empty). -/
def maxAspectDist (f : Nat → Rat) : List Nat → Rat
  | [] => 0
  | q :: qs => ratMax (f q) (maxAspectDist f qs)

/-- Adding a new bullet never increases the Covering Radius across all reference aspects. -/
theorem coveringRadius_anti_cons (dist : Nat → Nat → Rat) (x a : Nat) (rest : List Nat) :
    ∀ Q : List Nat,
      maxAspectDist (minDistNE dist a (x :: rest)) Q ≤
        maxAspectDist (minDistNE dist a rest) Q
  | [] => Rat.le_refl
  | q :: qs =>
    ratMax_le_ratMax
      (minDistNE_anti_cons dist x a rest q)
      (coveringRadius_anti_cons dist x a rest qs)

/-! ### 4. Two-Way ANOVA Double-Centering & Exact Sum-of-Squares Decomposition (`lint_matrix_axes`) -/

/-- Finite sum `∑_{i=0}^{n-1} f(i)` over `Rat`. -/
def sumFin : Nat → (Nat → Rat) → Rat
  | 0, _ => 0
  | k + 1, f => sumFin k f + f k

theorem sumFin_zero (f : Nat → Rat) : sumFin 0 f = 0 := rfl

theorem sumFin_add (n : Nat) (f g : Nat → Rat) :
    sumFin n (fun i => f i + g i) = sumFin n f + sumFin n g := by
  induction n with
  | zero => simp only [sumFin]; grind
  | succ k ih => simp only [sumFin, ih]; grind

theorem sumFin_sub (n : Nat) (f g : Nat → Rat) :
    sumFin n (fun i => f i - g i) = sumFin n f - sumFin n g := by
  induction n with
  | zero => simp only [sumFin]; grind
  | succ k ih => simp only [sumFin, ih]; grind

theorem sumFin_const (n : Nat) (c : Rat) :
    sumFin n (fun _ => c) = (n : Rat) * c := by
  induction n with
  | zero => simp only [sumFin]; grind
  | succ k ih =>
    simp only [sumFin, ih]
    have hcast : ((k + 1 : Nat) : Rat) = (k : Rat) + 1 := by
      change (((k + 1 : Nat) : Int) : Rat) = (((k : Nat) : Int) : Rat) + 1
      have hI : ((k + 1 : Nat) : Int) = (k : Int) + 1 := by grind
      rw [hI, Rat.intCast_add, Rat.intCast_one]
    rw [hcast]; grind

theorem sumFin_mul_left (n : Nat) (c : Rat) (f : Nat → Rat) :
    sumFin n (fun i => c * f i) = c * sumFin n f := by
  induction n with
  | zero => simp only [sumFin]; grind
  | succ k ih => simp only [sumFin, ih]; grind

theorem sumFin_mul_right (n : Nat) (c : Rat) (f : Nat → Rat) :
    sumFin n (fun i => f i * c) = sumFin n f * c := by
  induction n with
  | zero => simp only [sumFin]; grind
  | succ k ih => simp only [sumFin, ih]; grind

theorem sumFin_eq_zero (n : Nat) (f : Nat → Rat) (h : ∀ i, f i = 0) :
    sumFin n f = 0 := by
  induction n with
  | zero => rfl
  | succ k ih => simp only [sumFin, ih, h k]; grind

theorem sumFin_nonneg (n : Nat) (f : Nat → Rat) (h : ∀ i, 0 ≤ f i) :
    0 ≤ sumFin n f := by
  induction n with
  | zero => exact Rat.le_refl
  | succ k ih => exact add_nonneg_r ih (h k)

theorem sumFin_congr (n : Nat) (f g : Nat → Rat) (h : ∀ i, f i = g i) :
    sumFin n f = sumFin n g := by
  induction n with
  | zero => rfl
  | succ k ih => simp only [sumFin, ih, h k]

/-- Fubini swap for finite double sums: `∑_r ∑_c f(r,c) = ∑_c ∑_r f(r,c)`. -/
theorem sumFin_comm (R C : Nat) (f : Nat → Nat → Rat) :
    sumFin R (fun r => sumFin C (fun c => f r c)) =
      sumFin C (fun c => sumFin R (fun r => f r c)) := by
  induction R with
  | zero =>
    simp only [sumFin]
    exact (sumFin_eq_zero C _ (fun _ => rfl)).symm
  | succ r ih =>
    simp only [sumFin, ih]
    exact (sumFin_add C (fun c => sumFin r (fun i => f i c)) (fun c => f r c)).symm

def rowMean (X : Nat → Nat → Rat) (C r : Nat) : Rat :=
  sumFin C (fun c => X r c) / (C : Rat)

def colMean (X : Nat → Nat → Rat) (R c : Nat) : Rat :=
  sumFin R (fun r => X r c) / (R : Rat)

def grandMean (X : Nat → Nat → Rat) (R C : Nat) : Rat :=
  sumFin R (fun r => sumFin C (fun c => X r c)) / ((R : Rat) * (C : Rat))

def rowEff (X : Nat → Nat → Rat) (R C r : Nat) : Rat :=
  rowMean X C r - grandMean X R C

def colEff (X : Nat → Nat → Rat) (R C c : Nat) : Rat :=
  colMean X R c - grandMean X R C

def resid (X : Nat → Nat → Rat) (R C r c : Nat) : Rat :=
  X r c - grandMean X R C - rowEff X R C r - colEff X R C c

private theorem sum_rowMean (X : Nat → Nat → Rat) (R C : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin R (fun r => rowMean X C r) = (R : Rat) * grandMean X R C := by
  unfold rowMean grandMean
  have hRn : (R : Rat) ≠ 0 := (Rat.lt_iff_le_and_ne.mp (nat_cast_rat_pos hR)).2.symm
  have hCn : (C : Rat) ≠ 0 := (Rat.lt_iff_le_and_ne.mp (nat_cast_rat_pos hC)).2.symm
  have hpull : sumFin R (fun r => sumFin C (fun c => X r c) / (C : Rat)) =
      sumFin R (fun r => sumFin C (fun c => X r c)) / (C : Rat) := by
    simp only [Rat.div_def]
    exact sumFin_mul_right R (C : Rat)⁻¹ _
  rw [hpull]
  have hmul : (R : Rat) * (sumFin R (fun r => sumFin C (fun c => X r c)) / ((R : Rat) * (C : Rat))) =
      sumFin R (fun r => sumFin C (fun c => X r c)) / (C : Rat) := by
    have hinv : ((R : Rat) * (C : Rat))⁻¹ = (R : Rat)⁻¹ * (C : Rat)⁻¹ := by
      have hp : ((R : Rat) * (C : Rat)) * ((R : Rat)⁻¹ * (C : Rat)⁻¹) = 1 := by
        calc ((R : Rat) * (C : Rat)) * ((R : Rat)⁻¹ * (C : Rat)⁻¹)
            = ((R : Rat) * (R : Rat)⁻¹) * ((C : Rat) * (C : Rat)⁻¹) := by grind
          _ = 1 * 1 := by rw [Rat.mul_inv_cancel _ hRn, Rat.mul_inv_cancel _ hCn]
          _ = 1 := by rw [Rat.one_mul]
      have hRC : (R : Rat) * (C : Rat) ≠ 0 := fun h0 =>
        match Rat.mul_eq_zero.mp h0 with
        | Or.inl h => hRn h
        | Or.inr h => hCn h
      have hL := congrArg (((R : Rat) * (C : Rat))⁻¹ * ·) hp
      rw [← Rat.mul_assoc, Rat.inv_mul_cancel _ hRC, Rat.one_mul, Rat.mul_one] at hL
      exact hL.symm
    rw [Rat.div_def, Rat.div_def, hinv]
    calc (R : Rat) * (sumFin R (fun r => sumFin C (fun c => X r c)) * ((R : Rat)⁻¹ * (C : Rat)⁻¹))
        = ((R : Rat) * (R : Rat)⁻¹) * (sumFin R (fun r => sumFin C (fun c => X r c)) * (C : Rat)⁻¹) := by grind
      _ = 1 * (sumFin R (fun r => sumFin C (fun c => X r c)) * (C : Rat)⁻¹) := by rw [Rat.mul_inv_cancel _ hRn]
      _ = sumFin R (fun r => sumFin C (fun c => X r c)) * (C : Rat)⁻¹ := by rw [Rat.one_mul]
  exact hmul.symm

/-- Row effects sum to exact zero: `∑_r α_r = 0`. -/
theorem anova_row_eff_sum_zero (X : Nat → Nat → Rat) (R C : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin R (fun r => rowEff X R C r) = 0 := by
  unfold rowEff
  rw [sumFin_sub, sum_rowMean X R C hR hC, sumFin_const]
  grind

/-- Column effects sum to exact zero: `∑_c β_c = 0`. -/
theorem anova_col_eff_sum_zero (X : Nat → Nat → Rat) (R C : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin C (fun c => colEff X R C c) = 0 := by
  have hswap := anova_row_eff_sum_zero (fun c r => X r c) C R hC hR
  have hgm : grandMean (fun c r => X r c) C R = grandMean X R C := by
    unfold grandMean
    rw [sumFin_comm C R (fun c r => X r c)]
    have hm : (C : Rat) * (R : Rat) = (R : Rat) * (C : Rat) := by grind
    rw [hm]
  have heq : ∀ c, rowEff (fun c r => X r c) C R c = colEff X R C c := by
    intro c
    unfold rowEff colEff rowMean colMean
    rw [hgm]
  rwa [sumFin_congr C _ _ heq] at hswap

/-- Every row of the Two-Way ANOVA residual matrix sums to exact zero. -/
theorem anova_resid_row_sum_zero (X : Nat → Nat → Rat) (R C r : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin C (fun c => resid X R C r c) = 0 := by
  unfold resid
  rw [sumFin_sub, sumFin_sub, sumFin_sub, sumFin_const, sumFin_const,
      anova_col_eff_sum_zero X R C hR hC]
  have hCn : (C : Rat) ≠ 0 := (Rat.lt_iff_le_and_ne.mp (nat_cast_rat_pos hC)).2.symm
  have hrm : (C : Rat) * rowMean X C r = sumFin C (fun c => X r c) := by
    unfold rowMean
    rw [Rat.mul_comm]
    exact div_mul_cancel_r _ _ hCn
  have hre : rowEff X R C r = rowMean X C r - grandMean X R C := rfl
  rw [hre]
  calc sumFin C (fun c => X r c) - (C : Rat) * grandMean X R C -
        (C : Rat) * (rowMean X C r - grandMean X R C) - 0
      = sumFin C (fun c => X r c) - (C : Rat) * rowMean X C r := by grind
    _ = 0 := by rw [hrm]; grind

/-- Every column of the Two-Way ANOVA residual matrix sums to exact zero. -/
theorem anova_resid_col_sum_zero (X : Nat → Nat → Rat) (R C c : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin R (fun r => resid X R C r c) = 0 := by
  unfold resid
  rw [sumFin_sub, sumFin_sub, sumFin_sub, sumFin_const, sumFin_const,
      anova_row_eff_sum_zero X R C hR hC]
  have hRn : (R : Rat) ≠ 0 := (Rat.lt_iff_le_and_ne.mp (nat_cast_rat_pos hR)).2.symm
  have hcm : (R : Rat) * colMean X R c = sumFin R (fun r => X r c) := by
    unfold colMean
    rw [Rat.mul_comm]
    exact div_mul_cancel_r _ _ hRn
  have hce : colEff X R C c = colMean X R c - grandMean X R C := rfl
  rw [hce]
  calc sumFin R (fun r => X r c) - (R : Rat) * grandMean X R C - 0 -
        (R : Rat) * (colMean X R c - grandMean X R C)
      = sumFin R (fun r => X r c) - (R : Rat) * colMean X R c := by grind
    _ = 0 := by rw [hcm]; grind

/-- **Exact Two-Way ANOVA Sum-of-Squares Decomposition**:
    `SST = SS_row + SS_col + SS_resid` over exact rationals for ALL `R > 0, C > 0`. -/
theorem anova_ss_decomposition (X : Nat → Nat → Rat) (R C : Nat) (hR : 0 < R) (hC : 0 < C) :
    sumFin R (fun r => sumFin C (fun c => (X r c - grandMean X R C) * (X r c - grandMean X R C))) =
      (C : Rat) * sumFin R (fun r => rowEff X R C r * rowEff X R C r) +
      (R : Rat) * sumFin C (fun c => colEff X R C c * colEff X R C c) +
      sumFin R (fun r => sumFin C (fun c => resid X R C r c * resid X R C r c)) := by
  let α := rowEff X R C
  let β := colEff X R C
  let ε := resid X R C
  have hexpand : ∀ r c,
      (X r c - grandMean X R C) * (X r c - grandMean X R C) =
        α r * α r + β c * β c + ε r c * ε r c +
        2 * α r * β c + 2 * α r * ε r c + 2 * β c * ε r c := by
    intro r c
    change (X r c - grandMean X R C) * (X r c - grandMean X R C) =
      rowEff X R C r * rowEff X R C r + colEff X R C c * colEff X R C c +
      (X r c - grandMean X R C - rowEff X R C r - colEff X R C c) *
        (X r c - grandMean X R C - rowEff X R C r - colEff X R C c) +
      2 * rowEff X R C r * colEff X R C c +
      2 * rowEff X R C r * (X r c - grandMean X R C - rowEff X R C r - colEff X R C c) +
      2 * colEff X R C c * (X r c - grandMean X R C - rowEff X R C r - colEff X R C c)
    grind
  have h1 : sumFin R (fun r => sumFin C (fun c => α r * α r)) = (C : Rat) * sumFin R (fun r => α r * α r) := by
    rw [sumFin_congr R _ _ (fun r => sumFin_const C (α r * α r)), sumFin_mul_left]
  have h2 : sumFin R (fun r => sumFin C (fun c => β c * β c)) = (R : Rat) * sumFin C (fun c => β c * β c) := by
    rw [sumFin_const]
  have hc1 : sumFin R (fun r => sumFin C (fun c => 2 * α r * β c)) = 0 := by
    apply sumFin_eq_zero; intro r
    rw [sumFin_mul_left C (2 * α r) β, anova_col_eff_sum_zero X R C hR hC]; grind
  have hc2 : sumFin R (fun r => sumFin C (fun c => 2 * α r * ε r c)) = 0 := by
    apply sumFin_eq_zero; intro r
    rw [sumFin_mul_left C (2 * α r) (fun c => ε r c), anova_resid_row_sum_zero X R C r hR hC]; grind
  have hc3 : sumFin R (fun r => sumFin C (fun c => 2 * β c * ε r c)) = 0 := by
    rw [sumFin_comm R C]
    apply sumFin_eq_zero; intro c
    rw [sumFin_mul_left R (2 * β c) (fun r => ε r c), anova_resid_col_sum_zero X R C c hR hC]; grind
  have hrewrite := sumFin_congr R _ _ (fun r => sumFin_congr C _ _ (fun c => hexpand r c))
  rw [hrewrite]
  have hsplit :
      sumFin R (fun r => sumFin C (fun c =>
        α r * α r + β c * β c + ε r c * ε r c +
        2 * α r * β c + 2 * α r * ε r c + 2 * β c * ε r c)) =
      sumFin R (fun r => sumFin C (fun c => α r * α r)) +
      sumFin R (fun r => sumFin C (fun c => β c * β c)) +
      sumFin R (fun r => sumFin C (fun c => ε r c * ε r c)) +
      sumFin R (fun r => sumFin C (fun c => 2 * α r * β c)) +
      sumFin R (fun r => sumFin C (fun c => 2 * α r * ε r c)) +
      sumFin R (fun r => sumFin C (fun c => 2 * β c * ε r c)) := by
    have hinner : ∀ r,
        sumFin C (fun c =>
          α r * α r + β c * β c + ε r c * ε r c +
          2 * α r * β c + 2 * α r * ε r c + 2 * β c * ε r c) =
        sumFin C (fun c => α r * α r) +
        sumFin C (fun c => β c * β c) +
        sumFin C (fun c => ε r c * ε r c) +
        sumFin C (fun c => 2 * α r * β c) +
        sumFin C (fun c => 2 * α r * ε r c) +
        sumFin C (fun c => 2 * β c * ε r c) := by
      intro r
      simp only [sumFin_add]
    rw [sumFin_congr R _ _ hinner]
    simp only [sumFin_add]
  rw [hsplit, h1, h2, hc1, hc2, hc3]
  grind

theorem anova_ss_resid_nonneg (X : Nat → Nat → Rat) (R C : Nat) :
    0 ≤ sumFin R (fun r => sumFin C (fun c => resid X R C r c * resid X R C r c)) :=
  sumFin_nonneg R _ (fun _ => sumFin_nonneg C _ (fun _ => sq_nonneg_r _))

/-! ### 5. Discrete Trajectory Triangle Inequality (`lint_deck_flow`) -/

def absRat (x : Rat) : Rat := if 0 ≤ x then x else -x

theorem absRat_nonneg (x : Rat) : 0 ≤ absRat x := by
  unfold absRat
  by_cases h : 0 ≤ x
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hle : x ≤ 0 := le_of_not_le_r h
    have hn := Rat.neg_le_neg hle
    have hz : -(0 : Rat) = 0 := by grind
    rwa [hz] at hn

theorem absRat_of_nonneg {x : Rat} (h : 0 ≤ x) : absRat x = x := by
  unfold absRat
  exact ite_eq_left_iff.mpr (fun hn => absurd h hn)

theorem le_absRat (x : Rat) : x ≤ absRat x := by
  unfold absRat
  by_cases h : 0 ≤ x
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact Rat.le_refl
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hle : x ≤ 0 := le_of_not_le_r h
    have hnx : 0 ≤ -x := by
      have := Rat.neg_le_neg hle
      have hz : -(0 : Rat) = 0 := by grind
      rwa [hz] at this
    exact Rat.le_trans hle hnx

theorem neg_le_absRat (x : Rat) : -x ≤ absRat x := by
  unfold absRat
  by_cases h : 0 ≤ x
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    have hneg : -x ≤ 0 := by
      have := Rat.neg_le_neg h
      have hz : -(0 : Rat) = 0 := by grind
      rwa [hz] at this
    exact Rat.le_trans hneg h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact Rat.le_refl

theorem absRat_triangle (a b : Rat) : absRat (a + b) ≤ absRat a + absRat b := by
  unfold absRat
  by_cases h : 0 ≤ a + b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact add_le_add_r (le_absRat a) (le_absRat b)
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have heq : -(a + b) = (-a) + (-b) := by grind
    rw [heq]
    exact add_le_add_r (neg_le_absRat a) (neg_le_absRat b)

/-- Total 1D arc length of a discrete slide trajectory. -/
def pathLen1D : List Rat → Rat
  | [] => 0
  | [_] => 0
  | x :: y :: rest => absRat (y - x) + pathLen1D (y :: rest)

def lastOr (d : Rat) : List Rat → Rat
  | [] => d
  | [x] => x
  | _ :: y :: rest => lastOr d (y :: rest)

private theorem lastOr_irrel (d1 d2 : Rat) :
    ∀ (y : Rat) (rest : List Rat), lastOr d1 (y :: rest) = lastOr d2 (y :: rest)
  | _, [] => rfl
  | _, z :: rest => lastOr_irrel d1 d2 z rest

/-- **Discrete Triangle Inequality**: total arc length is always `≥` endpoint displacement. -/
theorem pathLen1D_ge_disp :
    ∀ (x : Rat) (rest : List Rat),
      absRat (lastOr x (x :: rest) - x) ≤ pathLen1D (x :: rest)
  | x, [] => by
    simp only [lastOr, pathLen1D]
    have h0 : x - x = 0 := by grind
    rw [h0, absRat_of_nonneg Rat.le_refl]
    exact Rat.le_refl
  | x, y :: rest => by
    have ih := pathLen1D_ge_disp y rest
    have hlast : lastOr x (x :: y :: rest) = lastOr y (y :: rest) :=
      lastOr_irrel x y y rest
    rw [hlast]
    simp only [pathLen1D]
    have hsplit : lastOr y (y :: rest) - x = (y - x) + (lastOr y (y :: rest) - y) := by grind
    rw [hsplit]
    exact Rat.le_trans (absRat_triangle _ _) (add_le_add_left_r ih)

/-- **Tortuosity lower bound**: for any non-degenerate trajectory, `pathLen / disp ≥ 1`. -/
theorem tortuosity1D_ge_one (x : Rat) (rest : List Rat)
    (hpos : 0 < absRat (lastOr x (x :: rest) - x)) :
    1 ≤ pathLen1D (x :: rest) / absRat (lastOr x (x :: rest) - x) := by
  have hge := pathLen1D_ge_disp x rest
  have hne : absRat (lastOr x (x :: rest) - x) ≠ 0 := (Rat.lt_iff_le_and_ne.mp hpos).2.symm
  rw [Rat.div_def]
  have hm := mul_le_mul_nonneg_right (inv_nonneg_of_pos hpos) hge
  rwa [Rat.mul_inv_cancel _ hne] at hm

/-- Exact tightness: any monotonically non-decreasing path has arc length equal to displacement. -/
theorem pathLen1D_monotone_eq_disp :
    ∀ (x : Rat) (rest : List Rat),
      List.Pairwise (· ≤ ·) (x :: rest) →
      pathLen1D (x :: rest) = lastOr x (x :: rest) - x
  | x, [], _ => by simp only [pathLen1D, lastOr]; grind
  | x, y :: rest, hpw => by
    cases hpw with
    | cons hxy htail =>
      have hle : x ≤ y := hxy y List.mem_cons_self
      have ih := pathLen1D_monotone_eq_disp y rest htail
      have hlast : lastOr x (x :: y :: rest) = lastOr y (y :: rest) :=
        lastOr_irrel x y y rest
      simp only [pathLen1D, hlast, ih, absRat_of_nonneg (sub_nonneg_of_le hle)]
      grind

/-- Translation invariance of discrete trajectory arc length. -/
theorem pathLen1D_shift_invariant (c : Rat) :
    ∀ xs : List Rat, pathLen1D (xs.map (· + c)) = pathLen1D xs
  | [] => rfl
  | [_] => rfl
  | x :: y :: rest => by
    have ih := pathLen1D_shift_invariant c (y :: rest)
    simp only [List.map_cons, pathLen1D] at ih ⊢
    have hsub : (y + c) - (x + c) = y - x := by grind
    rw [hsub, ih]

/-! ### 7. Two-Point Affine Distance Calibration (Total-Collapse Separation) -/

/-- Two-point affine normalized distance: `(d - lo) / (hi - lo)`. -/
def affine2pt (lo hi d : Rat) : Rat := (d - lo) / (hi - lo)

theorem affine2pt_at_lo {lo hi : Rat} (_h : lo < hi) : affine2pt lo hi lo = 0 := by
  simp only [affine2pt, Rat.div_def]
  rw [show lo - lo = (0 : Rat) by grind, Rat.zero_mul]

theorem affine2pt_at_hi {lo hi : Rat} (h : lo < hi) : affine2pt lo hi hi = 1 := by
  simp only [affine2pt, Rat.div_def]
  have hne : hi - lo ≠ 0 := by grind
  exact Rat.mul_inv_cancel (hi - lo) hne

theorem affine2pt_mono {lo hi d1 d2 : Rat} (hlt : lo < hi) (hd : d1 ≤ d2) :
    affine2pt lo hi d1 ≤ affine2pt lo hi d2 := by
  simp only [affine2pt]
  have hpos : (0 : Rat) < hi - lo := by grind
  exact div_le_div_of_nonneg_right (sub_le_sub_right_r hd) hpos

theorem affine2pt_collapse_lt_zero {lo hi d : Rat} (hlt : lo < hi) (hd : d < lo) :
    affine2pt lo hi d < 0 := by
  simp only [affine2pt, Rat.div_def]
  have hpos : (0 : Rat) < hi - lo := by grind
  have hinv_nn : (0 : Rat) ≤ (hi - lo)⁻¹ := by
    have : 0 < (1 : Rat) / (hi - lo) := div_pos_r (by decide) hpos
    simp only [Rat.div_def, Rat.one_mul] at this
    exact Rat.le_of_lt this
  have hinv_pos : (0 : Rat) < (hi - lo)⁻¹ := by
    have : 0 < (1 : Rat) / (hi - lo) := div_pos_r (by decide) hpos
    simp only [Rat.div_def, Rat.one_mul] at this
    exact this
  have hmul_pos : 0 < (lo - d) * (hi - lo)⁻¹ := Rat.mul_pos (by grind) hinv_pos
  have heq : (d - lo) * (hi - lo)⁻¹ = -((lo - d) * (hi - lo)⁻¹) := by grind
  grind

end SlideStack.Layer1Global
