/-!
# Shared Pure-Std Rational Order, Lattice & List Sum Foundation

Pure Lean 4 (NO Mathlib) reusable exact rational (`Rat`) lemmas powering all
formal proofs across Layers 1, 2, and 3 of `slide-stack`.
-/

namespace SlideStack.RatOrder

/-- Unit interval predicate: `x ∈ [0, 1]`. -/
def isUnit (x : Rat) : Prop := 0 ≤ x ∧ x ≤ 1

/-! ### Basic Order & Arithmetic Helpers -/

theorem zero_le_one_r : (0 : Rat) ≤ 1 := by grind

theorem zero_lt_one_r : (0 : Rat) < 1 := by decide

theorem add_le_add_left_r {a b c : Rat} (h : a ≤ b) : c + a ≤ c + b := by
  rw [Rat.add_comm c a, Rat.add_comm c b]
  exact Rat.add_le_add_right.mpr h

theorem add_le_add_r {a b c d : Rat} (h1 : a ≤ b) (h2 : c ≤ d) :
    a + c ≤ b + d :=
  Rat.le_trans (Rat.add_le_add_right.mpr h1) (add_le_add_left_r h2)

theorem add_nonneg_r {a b : Rat} (ha : 0 ≤ a) (hb : 0 ≤ b) : 0 ≤ a + b := by
  have h := add_le_add_r ha hb
  have hz : (0 : Rat) + 0 = 0 := by grind
  rwa [hz] at h

theorem le_of_sub_nonneg {a b : Rat} (h : 0 ≤ a - b) : b ≤ a := by
  have h1 := Rat.add_le_add_right (c := b).mpr h
  have hl : 0 + b = b := by grind
  have hr : (a - b) + b = a := by grind
  rwa [hl, hr] at h1

theorem sub_nonneg_of_le {a b : Rat} (h : b ≤ a) : 0 ≤ a - b := by
  have h1 := Rat.add_le_add_right (c := -b).mpr h
  have hl : b + -b = 0 := by grind
  have hr : a + -b = a - b := by grind
  rwa [hl, hr] at h1

theorem sub_nonneg_iff {a b : Rat} : 0 ≤ a - b ↔ b ≤ a :=
  ⟨le_of_sub_nonneg, sub_nonneg_of_le⟩

theorem sub_le_sub_left_r {a b c : Rat} (h : b ≤ a) : c - a ≤ c - b := by
  have h1 : -a ≤ -b := Rat.neg_le_neg h
  have h2 := add_le_add_left_r (c := c) h1
  have hl : c + -a = c - a := by grind
  have hr : c + -b = c - b := by grind
  rwa [hl, hr] at h2

theorem sub_le_sub_right_r {a b c : Rat} (h : a ≤ b) : a - c ≤ b - c := by
  have h1 := Rat.add_le_add_right (c := -c).mpr h
  have hl : a + -c = a - c := by grind
  have hr : b + -c = b - c := by grind
  rwa [hl, hr] at h1

theorem le_add_of_nonneg {a b : Rat} (hb : 0 ≤ b) : a ≤ a + b := by
  have h := add_le_add_left_r (c := a) hb
  rwa [Rat.add_zero] at h

theorem le_add_of_nonneg_left {a b : Rat} (ha : 0 ≤ a) : b ≤ a + b := by
  rw [Rat.add_comm]
  exact le_add_of_nonneg ha

theorem sub_le_self_r {a b : Rat} (hb : 0 ≤ b) : a - b ≤ a := by
  have hneg : -b ≤ 0 := by
    have := Rat.neg_le_neg hb
    have hz : -(0 : Rat) = 0 := by grind
    rwa [hz] at this
  have h := add_le_add_left_r (c := a) hneg
  have hl : a + -b = a - b := by grind
  rwa [hl, Rat.add_zero] at h

theorem le_of_not_le_r {a b : Rat} (h : ¬ a ≤ b) : b ≤ a := by
  cases Rat.le_total (a := a) (b := b) with
  | inl hle => exact absurd hle h
  | inr hge => exact hge

theorem not_le_of_lt_r {a b : Rat} (h : a < b) : ¬ b ≤ a := by
  intro hle
  exact (Rat.lt_iff_le_and_ne.mp h).2 (Rat.le_antisymm (Rat.le_of_lt h) hle)

theorem lt_of_not_le_r {a b : Rat} (h : ¬ a ≤ b) : b < a := by
  rw [Rat.lt_iff_le_and_ne]
  refine ⟨le_of_not_le_r h, ?_⟩
  intro heq
  apply h
  rw [heq]
  exact Rat.le_refl

theorem lt_of_sub_pos {a b : Rat} (h : 0 < a - b) : b < a := by
  rw [Rat.lt_iff_le_and_ne] at h ⊢
  refine ⟨le_of_sub_nonneg h.1, ?_⟩
  intro heq
  apply h.2
  grind

theorem sub_pos_of_lt {a b : Rat} (h : b < a) : 0 < a - b := by
  rw [Rat.lt_iff_le_and_ne] at h ⊢
  refine ⟨sub_nonneg_of_le h.1, ?_⟩
  intro heq
  apply h.2
  grind

theorem add_lt_add_left_r {a b c : Rat} (h : a < b) : c + a < c + b := by
  apply lt_of_sub_pos
  have heq : (c + b) - (c + a) = b - a := by grind
  rw [heq]
  exact sub_pos_of_lt h

theorem add_lt_add_right_r {a b c : Rat} (h : a < b) : a + c < b + c := by
  rw [Rat.add_comm a c, Rat.add_comm b c]
  exact add_lt_add_left_r h

theorem lt_of_le_of_lt_r {a b c : Rat} (h1 : a ≤ b) (h2 : b < c) : a < c := by
  rw [Rat.lt_iff_le_and_ne] at h2 ⊢
  refine ⟨Rat.le_trans h1 h2.1, ?_⟩
  intro heq
  subst heq
  exact h2.2 (Rat.le_antisymm h2.1 h1)

theorem lt_of_lt_of_le_r {a b c : Rat} (h1 : a < b) (h2 : b ≤ c) : a < c := by
  rw [Rat.lt_iff_le_and_ne] at h1 ⊢
  refine ⟨Rat.le_trans h1.1 h2, ?_⟩
  intro heq
  subst heq
  exact h1.2 (Rat.le_antisymm h1.1 h2)

theorem lt_trans_r {a b c : Rat} (h1 : a < b) (h2 : b < c) : a < c :=
  lt_of_lt_of_le_r h1 (Rat.le_of_lt h2)

theorem mul_le_mul_nonneg_left {a b c : Rat} (hc : 0 ≤ c) (h : a ≤ b) :
    c * a ≤ c * b := by
  have hmul : 0 ≤ c * (b - a) := Rat.mul_nonneg hc (sub_nonneg_of_le h)
  have hdist : c * (b - a) = c * b - c * a := by grind
  rw [hdist] at hmul
  exact le_of_sub_nonneg hmul

theorem mul_le_mul_nonneg_right {a b c : Rat} (hc : 0 ≤ c) (h : a ≤ b) :
    a * c ≤ b * c := by
  rw [Rat.mul_comm a c, Rat.mul_comm b c]
  exact mul_le_mul_nonneg_left hc h

theorem mul_pos_r {a b : Rat} (ha : 0 < a) (hb : 0 < b) : 0 < a * b := by
  have hnn : 0 ≤ a * b := Rat.mul_nonneg (Rat.le_of_lt ha) (Rat.le_of_lt hb)
  rw [Rat.lt_iff_le_and_ne]
  refine ⟨hnn, ?_⟩
  intro heq
  cases Rat.mul_eq_zero.mp heq.symm with
  | inl ha0 => exact (Rat.lt_iff_le_and_ne.mp ha).2 ha0.symm
  | inr hb0 => exact (Rat.lt_iff_le_and_ne.mp hb).2 hb0.symm

theorem mul_lt_mul_pos_left {a b c : Rat} (hc : 0 < c) (h : a < b) :
    c * a < c * b := by
  apply lt_of_sub_pos
  have hdist : c * b - c * a = c * (b - a) := by grind
  rw [hdist]
  exact mul_pos_r hc (sub_pos_of_lt h)

theorem mul_lt_mul_pos_right {a b c : Rat} (hc : 0 < c) (h : a < b) :
    a * c < b * c := by
  rw [Rat.mul_comm a c, Rat.mul_comm b c]
  exact mul_lt_mul_pos_left hc h

theorem sq_nonneg_r (x : Rat) : 0 ≤ x * x := by
  cases Rat.le_total (a := 0) (b := x) with
  | inl hx => exact Rat.mul_nonneg hx hx
  | inr hx =>
    have hn : 0 ≤ -x := by
      have h := Rat.neg_le_neg hx
      have hz : -(0 : Rat) = 0 := by grind
      rwa [hz] at h
    have hmul : 0 ≤ (-x) * (-x) := Rat.mul_nonneg hn hn
    have heq : (-x) * (-x) = x * x := by grind
    rwa [heq] at hmul

theorem sq_eq_zero_iff (x : Rat) : x * x = 0 ↔ x = 0 := by
  constructor
  · intro h
    cases Rat.mul_eq_zero.mp h with
    | inl h1 => exact h1
    | inr h2 => exact h2
  · intro h
    rw [h, Rat.mul_zero]

theorem one_sub_bounds {x : Rat} (hx : isUnit x) : isUnit (1 - x) :=
  ⟨sub_nonneg_of_le hx.2, sub_le_self_r hx.1⟩

theorem mul_isUnit {a b : Rat} (ha : isUnit a) (hb : isUnit b) : isUnit (a * b) := by
  refine ⟨Rat.mul_nonneg ha.1 hb.1, ?_⟩
  have h1 : a * b ≤ 1 * b := mul_le_mul_nonneg_right hb.1 ha.2
  rw [Rat.one_mul] at h1
  exact Rat.le_trans h1 hb.2

theorem diff_le_one {a b : Rat} (ha : isUnit a) (hb : isUnit b) : a - b ≤ 1 :=
  Rat.le_trans (sub_le_self_r hb.1) ha.2

theorem inv_nonneg_of_pos {x : Rat} (hx : 0 < x) : 0 ≤ x⁻¹ := by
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

theorem inv_pos_of_pos {x : Rat} (hx : 0 < x) : 0 < x⁻¹ := by
  have hnn := inv_nonneg_of_pos hx
  rw [Rat.lt_iff_le_and_ne]
  refine ⟨hnn, ?_⟩
  intro heq
  have hne : x ≠ 0 := (Rat.lt_iff_le_and_ne.mp hx).2.symm
  have h1 : x * x⁻¹ = 1 := Rat.mul_inv_cancel x hne
  rw [← heq, Rat.mul_zero] at h1
  exact absurd h1 (by decide)

theorem div_nonneg_r {a b : Rat} (ha : 0 ≤ a) (hb : 0 < b) : 0 ≤ a / b := by
  rw [Rat.div_def]
  exact Rat.mul_nonneg ha (inv_nonneg_of_pos hb)

theorem div_pos_r {a b : Rat} (ha : 0 < a) (hb : 0 < b) : 0 < a / b := by
  rw [Rat.div_def]
  exact mul_pos_r ha (inv_pos_of_pos hb)

theorem div_le_one_r {a b : Rat} (hab : a ≤ b) (hb : 0 < b) : a / b ≤ 1 := by
  rw [Rat.div_def]
  have h1 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hb) hab
  rwa [Rat.mul_inv_cancel b (Rat.lt_iff_le_and_ne.mp hb).2.symm] at h1

theorem div_le_div_of_nonneg_right {a b c : Rat} (hab : a ≤ b) (hc : 0 < c) :
    a / c ≤ b / c := by
  rw [Rat.div_def, Rat.div_def]
  exact mul_le_mul_nonneg_right (inv_nonneg_of_pos hc) hab

theorem rat_div_le_div {a b c d : Rat} (hb : 0 < b) (hd : 0 < d)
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

theorem mul_div_cancel_r (a b : Rat) (hb : b ≠ 0) : a * b / b = a := by
  rw [Rat.div_def, Rat.mul_assoc, Rat.mul_inv_cancel b hb, Rat.mul_one]

theorem div_mul_cancel_r (a b : Rat) (hb : b ≠ 0) : (a / b) * b = a := by
  rw [Rat.div_def, Rat.mul_assoc, Rat.inv_mul_cancel b hb, Rat.mul_one]

theorem neg_one_le_div_r {a b : Rat} (h : -b ≤ a) (hb : 0 < b) : -1 ≤ a / b := by
  rw [Rat.div_def]
  have h1 := mul_le_mul_nonneg_right (inv_nonneg_of_pos hb) h
  have hne : b ≠ 0 := (Rat.lt_iff_le_and_ne.mp hb).2.symm
  have hl : (-b) * b⁻¹ = -1 := by
    calc (-b) * b⁻¹ = -(b * b⁻¹) := by grind
      _ = -1 := by rw [Rat.mul_inv_cancel b hne]
  rwa [hl] at h1

theorem nat_cast_rat_pos {n : Nat} (hn : 0 < n) : (0 : Rat) < (n : Rat) := by
  have h : (0 : Int) < (n : Int) := Int.ofNat_lt.mpr hn
  exact (Rat.lt_iff_le_and_ne).mpr ⟨by
    exact Rat.intCast_le_intCast.mpr (Int.le_of_lt h), by
    intro heq
    have h0 : (0 : Int) = (n : Int) := Rat.intCast_inj.mp heq
    exact Int.ne_of_lt h h0⟩

theorem nat_cast_rat_nonneg (n : Nat) : (0 : Rat) ≤ (n : Rat) :=
  Rat.intCast_le_intCast.mpr (Int.natCast_nonneg n)

/-! ### Lattice Operations (`ratMin`, `ratMax`) -/

def ratMin (a b : Rat) : Rat := if a ≤ b then a else b
def ratMax (a b : Rat) : Rat := if b ≤ a then a else b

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

theorem le_ratMin {a b c : Rat} (ha : c ≤ a) (hb : c ≤ b) : c ≤ ratMin a b := by
  unfold ratMin
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact ha
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact hb

theorem ratMin_eq_left {a b : Rat} (h : a ≤ b) : ratMin a b = a := by
  unfold ratMin
  exact ite_eq_left_iff.mpr (fun hn => absurd h hn)

theorem ratMin_eq_right {a b : Rat} (h : b ≤ a) : ratMin a b = b := by
  unfold ratMin
  by_cases hab : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd hab hn)]
    exact Rat.le_antisymm hab h
  · exact ite_eq_right_iff.mpr (fun hp => absurd hp hab)

theorem ratMin_comm (a b : Rat) : ratMin a b = ratMin b a := by
  cases Rat.le_total (a := a) (b := b) with
  | inl h => rw [ratMin_eq_left h, ratMin_eq_right h]
  | inr h => rw [ratMin_eq_right h, ratMin_eq_left h]

theorem ratMin_idem (a : Rat) : ratMin a a = a :=
  ratMin_eq_left Rat.le_refl

theorem ratMin_le_ratMin {a1 b1 a2 b2 : Rat} (ha : a1 ≤ a2) (hb : b1 ≤ b2) :
    ratMin a1 b1 ≤ ratMin a2 b2 :=
  le_ratMin (Rat.le_trans (ratMin_le_left _ _) ha) (Rat.le_trans (ratMin_le_right _ _) hb)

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

theorem ratMax_eq_left {a b : Rat} (h : b ≤ a) : ratMax a b = a := by
  unfold ratMax
  exact ite_eq_left_iff.mpr (fun hn => absurd h hn)

theorem ratMax_eq_right {a b : Rat} (h : a ≤ b) : ratMax a b = b := by
  unfold ratMax
  by_cases hba : b ≤ a
  · rw [ite_eq_left_iff.mpr (fun hn => absurd hba hn)]
    exact Rat.le_antisymm h hba
  · exact ite_eq_right_iff.mpr (fun hp => absurd hp hba)

theorem ratMax_comm (a b : Rat) : ratMax a b = ratMax b a := by
  cases Rat.le_total (a := a) (b := b) with
  | inl h => rw [ratMax_eq_right h, ratMax_eq_left h]
  | inr h => rw [ratMax_eq_left h, ratMax_eq_right h]

theorem ratMax_idem (a : Rat) : ratMax a a = a :=
  ratMax_eq_left Rat.le_refl

theorem ratMax_le_ratMax {a1 b1 a2 b2 : Rat} (ha : a1 ≤ a2) (hb : b1 ≤ b2) :
    ratMax a1 b1 ≤ ratMax a2 b2 :=
  ratMax_le _ _ _ (Rat.le_trans ha (le_ratMax_left _ _)) (Rat.le_trans hb (le_ratMax_right _ _))

theorem ratMin_le_ratMax (a b : Rat) : ratMin a b ≤ ratMax a b :=
  Rat.le_trans (ratMin_le_left a b) (le_ratMax_left a b)

theorem ratMax_zero_mul_eq_zero {a b : Rat} (ha : a = 0 ∨ b = 0) :
    ratMax 0 a * ratMax 0 b = 0 := by
  cases ha with
  | inl h => rw [h, ratMax_idem, Rat.zero_mul]
  | inr h => rw [h, ratMax_idem, Rat.mul_zero]

/-! ### List Rational Summation -/

/-- Sum of a list of rationals. -/
def sumRat : List Rat → Rat
  | [] => 0
  | x :: xs => x + sumRat xs

theorem sumRat_nil : sumRat [] = 0 := rfl

theorem sumRat_cons (x : Rat) (xs : List Rat) :
    sumRat (x :: xs) = x + sumRat xs := rfl

theorem sumRat_append : ∀ xs ys : List Rat, sumRat (xs ++ ys) = sumRat xs + sumRat ys
  | [], ys => by simp only [List.nil_append, sumRat]; grind
  | x :: xs, ys => by
    simp only [List.cons_append, sumRat, sumRat_append xs ys]
    grind

theorem sumRat_nonneg : ∀ xs : List Rat, (∀ x ∈ xs, 0 ≤ x) → 0 ≤ sumRat xs
  | [], _ => Rat.le_refl
  | x :: xs, h => by
    have hsum := add_le_add_r (h x List.mem_cons_self)
      (sumRat_nonneg xs (fun y hy => h y (List.mem_cons_of_mem x hy)))
    have hz : (0 : Rat) + 0 = 0 := by grind
    rwa [hz] at hsum

theorem sumRat_map_mul (xs : List Rat) (k : Rat) :
    sumRat (xs.map (fun x => x * k)) = sumRat xs * k := by
  induction xs with
  | nil => simp [sumRat]
  | cons x xs ih =>
    simp only [List.map_cons, sumRat, ih, Rat.add_mul]

theorem sumRat_perm {xs ys : List Rat} (h : List.Perm xs ys) : sumRat xs = sumRat ys := by
  induction h with
  | nil => rfl
  | cons x _ ih => simp only [sumRat, ih]
  | swap x y xs =>
    simp only [sumRat]
    grind
  | trans _ _ ih1 ih2 => exact Eq.trans ih1 ih2

theorem sumRat_replicate (n : Nat) (x : Rat) :
    sumRat (List.replicate n x) = (n : Rat) * x := by
  induction n with
  | zero =>
    simp only [List.replicate_zero, sumRat]
    grind
  | succ n ih =>
    simp only [List.replicate_succ, sumRat, ih]
    have hcast : ((n + 1 : Nat) : Rat) = (n : Rat) + 1 := by
      change (((n + 1 : Nat) : Int) : Rat) = (((n : Nat) : Int) : Rat) + 1
      have hInt : ((n + 1 : Nat) : Int) = (n : Int) + 1 := by grind
      rw [hInt, Rat.intCast_add, Rat.intCast_one]
    grind

theorem sumRat_le_sumRat :
    ∀ {xs ys : List Rat},
      xs.length = ys.length →
      (∀ (i : Nat) (hx : i < xs.length) (hy : i < ys.length), xs[i] ≤ ys[i]) →
      sumRat xs ≤ sumRat ys
  | [], [], _, _ => Rat.le_refl
  | x :: xs, y :: ys, hlen, hpw => by
    simp only [List.length_cons, Nat.succ.injEq] at hlen
    have h0 : x ≤ y := hpw 0 (Nat.zero_lt_succ _) (Nat.zero_lt_succ _)
    have hrest : sumRat xs ≤ sumRat ys :=
      sumRat_le_sumRat hlen (fun i hx hy =>
        hpw (i + 1) (Nat.succ_lt_succ hx) (Nat.succ_lt_succ hy))
    exact add_le_add_r h0 hrest

end SlideStack.RatOrder
