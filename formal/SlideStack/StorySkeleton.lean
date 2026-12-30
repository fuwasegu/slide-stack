import SlideStack.RatOrder

/-!
# Interactive Story-Skeleton Lattice & Finite-Step Convergence Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact proofs of the core mathematical invariants in
`mcp/slide_logic/layer3_story.py`:
  1. 4-point epistemic lattice (`empty < hyp < qual < quant`) & join (`max`):
       - Commutativity, associativity, idempotence, identity (`empty`)
       - Monotonicity under adding fragments (`le_join_left`, `le_join_right`,
         `isGrounded_join_left`, `isPopulated_join_left`, `beatLevel_cons_ge`,
         `beatLevel_append_ge`)
  2. Beat coverage conservation:
       - `coveredCount_le_length`, `missingCount_le_length`,
         `covered_add_missing_eq_length`
  3. Causal leap elimination:
       - `leap_false_when_prereq_populated`, `leap_resolved_by_joining_nonempty`
  4. Lyapunov deficit potential & guaranteed finite-step convergence:
       - `isReady_iff_totalDeficit_zero`, `isReady_iff_all_zero`
       - Strict decrease for all 5 interview actions
       - **`interactive_convergence_bound`**: any strictly decreasing interview step
         converges to `READY` in at most `totalDeficit d` turns
  5. Exact rational F1 score bounds (using `SlideStack.RatOrder`):
       - Non-negativity, `≤ 1` bound, symmetry, `(1, 1) ↦ 1`, zero annihilation
-/

namespace SlideStack.StorySkeleton

/-! ### 1. 4-Point Epistemic Lattice -/

inductive EvLevel where
  | empty
  | hyp
  | qual
  | quant
  deriving DecidableEq, Repr

def EvLevel.toNat : EvLevel → Nat
  | .empty => 0
  | .hyp => 1
  | .qual => 2
  | .quant => 3

def EvLevel.join (a b : EvLevel) : EvLevel :=
  match a, b with
  | .quant, _ => .quant
  | _, .quant => .quant
  | .qual, _ => .qual
  | _, .qual => .qual
  | .hyp, _ => .hyp
  | _, .hyp => .hyp
  | .empty, .empty => .empty

def EvLevel.isPopulated (a : EvLevel) : Bool :=
  a != .empty

def EvLevel.isGrounded (a : EvLevel) : Bool :=
  match a with
  | .qual | .quant => true
  | .empty | .hyp => false

theorem join_comm (a b : EvLevel) : a.join b = b.join a := by
  cases a <;> cases b <;> rfl

theorem join_assoc (a b c : EvLevel) : (a.join b).join c = a.join (b.join c) := by
  cases a <;> cases b <;> cases c <;> rfl

theorem join_idem (a : EvLevel) : a.join a = a := by
  cases a <;> rfl

theorem join_empty_left (a : EvLevel) : EvLevel.empty.join a = a := by
  cases a <;> rfl

theorem join_empty_right (a : EvLevel) : a.join .empty = a := by
  cases a <;> rfl

theorem join_toNat_eq_max (a b : EvLevel) :
    (a.join b).toNat = max a.toNat b.toNat := by
  cases a <;> cases b <;> decide

theorem le_join_left (a b : EvLevel) : a.toNat ≤ (a.join b).toNat := by
  cases a <;> cases b <;> decide

theorem le_join_right (a b : EvLevel) : b.toNat ≤ (a.join b).toNat := by
  cases a <;> cases b <;> decide

theorem isPopulated_join_left (a b : EvLevel) (h : a.isPopulated = true) :
    (a.join b).isPopulated = true := by
  cases a <;> cases b <;> simp_all [EvLevel.isPopulated, EvLevel.join]

theorem isGrounded_join_left (a b : EvLevel) (h : a.isGrounded = true) :
    (a.join b).isGrounded = true := by
  cases a <;> cases b <;> simp_all [EvLevel.isGrounded, EvLevel.join]

def beatLevel : List EvLevel → EvLevel
  | [] => .empty
  | x :: xs => x.join (beatLevel xs)

theorem beatLevel_nil : beatLevel [] = .empty := rfl

theorem beatLevel_cons_ge (x : EvLevel) (xs : List EvLevel) :
    (beatLevel xs).toNat ≤ (beatLevel (x :: xs)).toNat :=
  le_join_right x (beatLevel xs)

theorem beatLevel_append (xs ys : List EvLevel) :
    beatLevel (xs ++ ys) = (beatLevel xs).join (beatLevel ys) := by
  induction xs with
  | nil => simp [beatLevel, join_empty_left]
  | cons x rest ih =>
    simp [beatLevel, ih, join_assoc]

theorem beatLevel_append_ge_left (xs ys : List EvLevel) :
    (beatLevel xs).toNat ≤ (beatLevel (xs ++ ys)).toNat := by
  rw [beatLevel_append]
  exact le_join_left (beatLevel xs) (beatLevel ys)

theorem beatLevel_append_ge_right (xs ys : List EvLevel) :
    (beatLevel ys).toNat ≤ (beatLevel (xs ++ ys)).toNat := by
  rw [beatLevel_append]
  exact le_join_right (beatLevel xs) (beatLevel ys)

/-! ### 2. Beat Coverage Conservation -/

def coveredCount : List EvLevel → Nat
  | [] => 0
  | x :: xs => (if x.isPopulated then 1 else 0) + coveredCount xs

def missingCount : List EvLevel → Nat
  | [] => 0
  | x :: xs => (if x.isPopulated then 0 else 1) + missingCount xs

theorem covered_add_missing_eq_length (xs : List EvLevel) :
    coveredCount xs + missingCount xs = xs.length := by
  induction xs with
  | nil => rfl
  | cons x rest ih =>
    simp only [coveredCount, missingCount, List.length_cons]
    cases x.isPopulated <;> simp <;> omega

theorem coveredCount_le_length (xs : List EvLevel) :
    coveredCount xs ≤ xs.length := by
  have h := covered_add_missing_eq_length xs
  omega

theorem missingCount_le_length (xs : List EvLevel) :
    missingCount xs ≤ xs.length := by
  have h := covered_add_missing_eq_length xs
  omega

/-! ### 3. Causal Leap Elimination -/

def isActiveLeap (prereqLevel targetLevel : EvLevel) : Bool :=
  (prereqLevel == .empty) && targetLevel.isPopulated

theorem leap_false_when_prereq_populated (p t : EvLevel) (hp : p.isPopulated = true) :
    isActiveLeap p t = false := by
  cases p <;> cases t <;> simp_all [EvLevel.isPopulated, isActiveLeap]

theorem leap_resolved_by_joining_nonempty (p added t : EvLevel) (ha : added.isPopulated = true) :
    isActiveLeap (p.join added) t = false := by
  have hpop : (added.join p).isPopulated = true := isPopulated_join_left added p ha
  rw [join_comm] at hpop
  exact leap_false_when_prereq_populated (p.join added) t hpop

theorem leap_true_iff (p t : EvLevel) :
    isActiveLeap p t = true ↔ p = .empty ∧ t ≠ .empty := by
  cases p <;> cases t <;> decide

/-! ### 4. Lyapunov Deficit Potential & Finite-Step Convergence -/

structure StoryDeficit where
  missingReq : Nat
  leapPrereq : Nat
  unaddressed : Nat
  ungrounded : Nat
  unassigned : Nat
  deriving DecidableEq, Repr

def totalDeficit (d : StoryDeficit) : Nat :=
  d.missingReq + d.leapPrereq + d.unaddressed + d.ungrounded + d.unassigned

def isReady (d : StoryDeficit) : Bool :=
  totalDeficit d == 0

theorem isReady_iff_totalDeficit_zero (d : StoryDeficit) :
    isReady d = true ↔ totalDeficit d = 0 := by
  unfold isReady
  exact beq_iff_eq

theorem isReady_iff_all_zero (d : StoryDeficit) :
    isReady d = true ↔
      d.missingReq = 0 ∧ d.leapPrereq = 0 ∧ d.unaddressed = 0 ∧
      d.ungrounded = 0 ∧ d.unassigned = 0 := by
  rw [isReady_iff_totalDeficit_zero]
  unfold totalDeficit
  omega

theorem fillMissing_lt (d : StoryDeficit) (h : 0 < d.missingReq) :
    totalDeficit { d with missingReq := d.missingReq - 1 } < totalDeficit d := by
  unfold totalDeficit; dsimp; omega

theorem resolveLeap_lt (d : StoryDeficit) (h : 0 < d.leapPrereq) :
    totalDeficit { d with leapPrereq := d.leapPrereq - 1 } < totalDeficit d := by
  unfold totalDeficit; dsimp; omega

theorem addressConcern_lt (d : StoryDeficit) (h : 0 < d.unaddressed) :
    totalDeficit { d with unaddressed := d.unaddressed - 1 } < totalDeficit d := by
  unfold totalDeficit; dsimp; omega

theorem groundBeat_lt (d : StoryDeficit) (h : 0 < d.ungrounded) :
    totalDeficit { d with ungrounded := d.ungrounded - 1 } < totalDeficit d := by
  unfold totalDeficit; dsimp; omega

theorem assignFrag_lt (d : StoryDeficit) (h : 0 < d.unassigned) :
    totalDeficit { d with unassigned := d.unassigned - 1 } < totalDeficit d := by
  unfold totalDeficit; dsimp; omega

def iterStep (step : StoryDeficit → StoryDeficit) : Nat → StoryDeficit → StoryDeficit
  | 0, d => d
  | k + 1, d => iterStep step k (step d)

theorem interactive_convergence_step (step : StoryDeficit → StoryDeficit)
    (hdec : ∀ d, 0 < totalDeficit d → totalDeficit (step d) < totalDeficit d)
    (hfix : ∀ d, totalDeficit d = 0 → step d = d) :
    ∀ k d, totalDeficit (iterStep step k d) ≤ totalDeficit d - k := by
  intro k
  induction k with
  | zero => intro d; simp [iterStep]
  | succ k ih =>
    intro d
    simp only [iterStep]
    by_cases hz : totalDeficit d = 0
    · rw [hfix d hz]
      have h1 := ih d
      omega
    · have hpos : 0 < totalDeficit d := Nat.pos_of_ne_zero hz
      have hlt := hdec d hpos
      have h1 := ih (step d)
      omega

theorem interactive_convergence_bound (step : StoryDeficit → StoryDeficit)
    (hdec : ∀ d, 0 < totalDeficit d → totalDeficit (step d) < totalDeficit d)
    (hfix : ∀ d, totalDeficit d = 0 → step d = d)
    (d : StoryDeficit) :
    isReady (iterStep step (totalDeficit d) d) = true := by
  rw [isReady_iff_totalDeficit_zero]
  have h := interactive_convergence_step step hdec hfix (totalDeficit d) d
  omega

/-! ### 5. Exact Rational F1 Score Bounds -/

def f1Score (p r : Rat) : Rat :=
  if p + r = 0 then 0 else (2 * p * r) / (p + r)

theorem f1Score_symm (p r : Rat) : f1Score p r = f1Score r p := by
  unfold f1Score
  have hcomm : p + r = r + p := Rat.add_comm p r
  have hm : 2 * p * r = 2 * r * p := by
    rw [Rat.mul_assoc, Rat.mul_comm p r, ← Rat.mul_assoc]
  rw [hcomm, hm]

theorem f1Score_zero_left (r : Rat) : f1Score 0 r = 0 := by
  unfold f1Score
  split
  · rfl
  · have hz : (2 : Rat) * 0 * r = 0 := by grind
    rw [hz]
    rw [Rat.div_def, Rat.zero_mul]

theorem f1Score_zero_right (p : Rat) : f1Score p 0 = 0 := by
  rw [f1Score_symm]
  exact f1Score_zero_left p

theorem f1Score_one_one : f1Score 1 1 = 1 := by
  unfold f1Score
  have hpos : (0 : Rat) < 1 + 1 := by
    have h1 : (0 : Rat) < 1 := SlideStack.RatOrder.zero_lt_one_r
    exact SlideStack.RatOrder.lt_of_lt_of_le_r h1 (SlideStack.RatOrder.le_add_of_nonneg SlideStack.RatOrder.zero_le_one_r)
  have hne : (1 : Rat) + 1 ≠ 0 := (Rat.lt_iff_le_and_ne.mp hpos).2.symm
  rw [ite_eq_right hne]
  have h2 : (2 : Rat) * 1 * 1 = 1 + 1 := by grind
  rw [h2, Rat.div_def, Rat.mul_inv_cancel (1 + 1) hne]

theorem f1Score_nonneg {p r : Rat} (hp : 0 ≤ p) (hr : 0 ≤ r) :
    0 ≤ f1Score p r := by
  unfold f1Score
  split
  · exact Rat.le_refl
  · rename_i hne
    have hnum : 0 ≤ 2 * p * r := by
      have h2p : 0 ≤ 2 * p := Rat.mul_nonneg (by decide) hp
      exact Rat.mul_nonneg h2p hr
    have hsum_nn : 0 ≤ p + r := SlideStack.RatOrder.add_nonneg_r hp hr
    have hsum_pos : 0 < p + r := Rat.lt_iff_le_and_ne.mpr ⟨hsum_nn, Ne.symm hne⟩
    exact SlideStack.RatOrder.div_nonneg_r hnum hsum_pos

theorem f1Score_le_one {p r : Rat} (hp0 : 0 ≤ p) (hp1 : p ≤ 1) (hr0 : 0 ≤ r) (hr1 : r ≤ 1) :
    f1Score p r ≤ 1 := by
  unfold f1Score
  split
  · decide
  · rename_i hne
    have hsum_nn : 0 ≤ p + r := SlideStack.RatOrder.add_nonneg_r hp0 hr0
    have hsum_pos : 0 < p + r := Rat.lt_iff_le_and_ne.mpr ⟨hsum_nn, Ne.symm hne⟩
    have hpr_le_p : p * r ≤ p := by
      have := SlideStack.RatOrder.mul_le_mul_nonneg_left hp0 hr1
      simpa using this
    have hpr_le_r : p * r ≤ r := by
      have := SlideStack.RatOrder.mul_le_mul_nonneg_right hr0 hp1
      simpa using this
    have hnum_le_den : 2 * p * r ≤ p + r := by
      have h2pr : 2 * p * r = p * r + p * r := by grind
      rw [h2pr]
      exact SlideStack.RatOrder.add_le_add_r hpr_le_p hpr_le_r
    exact SlideStack.RatOrder.div_le_one_r hnum_le_den hsum_pos

end SlideStack.StorySkeleton
