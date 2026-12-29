import SlideStack.RatOrder

/-!
# Deck-Wide Visual Rhythm Formal Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact proofs of the deterministic invariants in
`mcp/slide_logic/layer3_deck_rhythm.py`:
  1. Consecutive Run-Length Monotony (`runLenAux`, `maxRunLen`):
       - Empty and singleton identities.
       - Lower bound (`1 ≤ maxRunLen (a :: xs)`) and upper bound (`maxRunLen xs ≤ xs.length`).
       - Uniform deck identity (`maxRunLen (List.replicate n a) = n`).
       - Monotony-breaker soundness: replacing the middle slide of a 3-slide or 4-slide
         monotonous run with a distinct topology strictly drops `maxRunLen` below 3.
  2. Semantic Emphasis Ratio & Risk Streak (`emphasisRatio`, `riskStreak`):
       - Zero-total, zero-accent, and full-accent identities.
       - `[0, 1]` unit bounds, monotonicity in accented count, and non-accent dilution.
       - `riskStreak` bounds and uniform-deck identities.
  3. Cross-Slide Range & Adjacent Jump Bounds (`listMinRat`, `listMaxRat`, `maxAdjJumpRat`):
       - Non-negativity and `maxAdjJumpRat ≤ range`.
       - Exact shift invariance under `· + c`.
       - Consulting body-font band `[44/5, 12]` bound (`spread ≤ 16/5` and `jump ≤ 16/5`).
-/

namespace SlideStack.DeckRhythm

open SlideStack.RatOrder

abbrev isUnit := RatOrder.isUnit

/-! ### 1. Consecutive Run-Length & Monotony-Breaker Soundness -/

def runLenAux (prev : Nat) (cur best : Nat) : List Nat → Nat
  | [] => Nat.max cur best
  | x :: xs =>
    if x == prev then
      runLenAux prev (cur + 1) (Nat.max (cur + 1) best) xs
    else
      runLenAux x 1 (Nat.max cur best) xs

def maxRunLen : List Nat → Nat
  | [] => 0
  | x :: xs => runLenAux x 1 1 xs

private theorem runLenAux_ge_best (prev cur best : Nat) :
    ∀ xs : List Nat, best ≤ runLenAux prev cur best xs
  | [] => Nat.le_max_right cur best
  | x :: xs => by
    unfold runLenAux
    by_cases h : (x == prev) = true
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
      exact Nat.le_trans (Nat.le_max_right (cur + 1) best) (runLenAux_ge_best prev (cur + 1) _ xs)
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
      exact Nat.le_trans (Nat.le_max_right cur best) (runLenAux_ge_best x 1 _ xs)

private theorem runLenAux_le_bound (prev cur best : Nat) :
    ∀ xs : List Nat, runLenAux prev cur best xs ≤ Nat.max (cur + xs.length) best
  | [] => by
    simp only [runLenAux, List.length_nil, Nat.add_zero]
    exact Nat.le_refl _
  | x :: xs => by
    unfold runLenAux
    by_cases h : (x == prev) = true
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
      have ih := runLenAux_le_bound prev (cur + 1) (Nat.max (cur + 1) best) xs
      have hstep : Nat.max (cur + 1 + xs.length) (Nat.max (cur + 1) best) ≤
          Nat.max (cur + (x :: xs).length) best := by
        simp only [List.length_cons, Nat.max_def]
        split <;> split <;> split <;> omega
      exact Nat.le_trans ih hstep
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
      have ih := runLenAux_le_bound x 1 (Nat.max cur best) xs
      have hstep : Nat.max (1 + xs.length) (Nat.max cur best) ≤
          Nat.max (cur + (x :: xs).length) best := by
        simp only [List.length_cons, Nat.max_def]
        split <;> split <;> split <;> omega
      exact Nat.le_trans ih hstep

private theorem runLenAux_replicate (a cur best : Nat) (hcb : cur ≥ best) :
    ∀ n : Nat, runLenAux a cur best (List.replicate n a) = cur + n
  | 0 => by
    simp only [List.replicate_zero, runLenAux, Nat.add_zero]
    exact Nat.max_eq_left hcb
  | n + 1 => by
    simp only [List.replicate_succ, runLenAux, beq_self_eq_true, ↓reduceIte]
    have hmax : Nat.max (cur + 1) best = cur + 1 := Nat.max_eq_left (by omega)
    rw [hmax, runLenAux_replicate a (cur + 1) (cur + 1) (Nat.le_refl _) n]
    omega

theorem maxRunLen_nil : maxRunLen [] = 0 := rfl

theorem maxRunLen_singleton (a : Nat) : maxRunLen [a] = 1 := by
  simp only [maxRunLen, runLenAux, Nat.max_self]

theorem maxRunLen_cons_pos (a : Nat) (xs : List Nat) : 1 ≤ maxRunLen (a :: xs) :=
  runLenAux_ge_best a 1 1 xs

theorem maxRunLen_le_length : ∀ xs : List Nat, maxRunLen xs ≤ xs.length
  | [] => Nat.le_refl 0
  | x :: xs => by
    have h := runLenAux_le_bound x 1 1 xs
    have hlen : Nat.max (1 + xs.length) 1 = (x :: xs).length := by
      simp only [List.length_cons, Nat.max_def]
      split <;> omega
    exact Nat.le_trans h (Nat.le_of_eq hlen)

theorem maxRunLen_replicate (n a : Nat) : maxRunLen (List.replicate n a) = n := by
  cases n with
  | zero => rfl
  | succ k =>
    simp only [List.replicate_succ, maxRunLen]
    rw [runLenAux_replicate a 1 1 (Nat.le_refl 1) k]
    omega

theorem maxRunLen_pair_distinct (a b : Nat) (hne : b ≠ a) :
    maxRunLen [a, b] = 1 := by
  have hb : (b == a) = false := beq_eq_false_iff_ne.mpr hne
  simp only [maxRunLen, runLenAux, hb, Bool.false_eq_true, ↓reduceIte, Nat.max_self]

theorem maxRunLen_triple_uniform (a : Nat) : maxRunLen [a, a, a] = 3 := by
  have := maxRunLen_replicate 3 a
  simpa only [List.replicate] using this

/-- **Monotony-Breaker Soundness (3-slide run)**: replacing the middle slide with any distinct
    topology breaks the run from `3` down to `1` (`< 3`). -/
theorem monotony_breaker_triple (a b : Nat) (hne : b ≠ a) :
    maxRunLen [a, b, a] = 1 ∧ maxRunLen [a, b, a] < 3 := by
  have hba : (b == a) = false := beq_eq_false_iff_ne.mpr hne
  have hab : (a == b) = false := beq_eq_false_iff_ne.mpr hne.symm
  have heq : maxRunLen [a, b, a] = 1 := by
    simp only [maxRunLen, runLenAux, hba, hab, Bool.false_eq_true, ↓reduceIte, Nat.max_self]
  exact ⟨heq, by omega⟩

/-- **Monotony-Breaker Soundness (4-slide run)**: replacing either interior slide with any
    distinct topology breaks the run from `4` down to `2` (`< 3`). -/
theorem monotony_breaker_quad (a b : Nat) (hne : b ≠ a) :
    maxRunLen [a, b, a, a] = 2 ∧ maxRunLen [a, a, b, a] = 2 := by
  have hba : (b == a) = false := beq_eq_false_iff_ne.mpr hne
  have hab : (a == b) = false := beq_eq_false_iff_ne.mpr hne.symm
  constructor
  · simp only [maxRunLen, runLenAux, hba, hab, beq_self_eq_true, Bool.false_eq_true, ↓reduceIte]
    decide
  · simp only [maxRunLen, runLenAux, hba, hab, beq_self_eq_true, Bool.false_eq_true, ↓reduceIte]
    decide

/-! ### 2. Semantic Emphasis Ratio & Risk Streak -/

def emphasisRatio (accented total : Nat) : Rat :=
  if total == 0 then 0 else (accented : Rat) / (total : Rat)

theorem emphasisRatio_zero_total (acc : Nat) : emphasisRatio acc 0 = 0 := by
  simp only [emphasisRatio, beq_self_eq_true, ↓reduceIte]

theorem emphasisRatio_zero_acc (tot : Nat) : emphasisRatio 0 tot = 0 := by
  unfold emphasisRatio
  by_cases h : (tot == 0) = true
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have h0 : ((0 : Nat) : Rat) = 0 := rfl
    rw [h0, Rat.div_def, Rat.zero_mul]

theorem emphasisRatio_full (tot : Nat) (hpos : 0 < tot) :
    emphasisRatio tot tot = 1 := by
  have hne : (tot == 0) = false := beq_eq_false_iff_ne.mpr (Nat.ne_of_gt hpos)
  simp only [emphasisRatio, hne, Bool.false_eq_true, ↓reduceIte]
  have hcast_ne : (tot : Rat) ≠ 0 := by
    have hp := nat_cast_rat_pos hpos
    exact (Rat.lt_iff_le_and_ne.mp hp).2.symm
  rw [Rat.div_def, Rat.mul_inv_cancel (tot : Rat) hcast_ne]

theorem emphasisRatio_bounds (acc tot : Nat) (hle : acc ≤ tot) :
    isUnit (emphasisRatio acc tot) := by
  unfold emphasisRatio
  by_cases h : (tot == 0) = true
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact ⟨Rat.le_refl, zero_le_one_r⟩
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hpos : 0 < tot := Nat.pos_of_ne_zero (beq_eq_false_iff_ne.mp (by
      cases hb : (tot == 0) <;> simp_all))
    have htpos := nat_cast_rat_pos hpos
    have hacc_le : (acc : Rat) ≤ (tot : Rat) := Rat.intCast_le_intCast.mpr (Int.ofNat_le.mpr hle)
    exact ⟨div_nonneg_r (nat_cast_rat_nonneg acc) htpos, div_le_one_r hacc_le htpos⟩

theorem emphasisRatio_mono_acc (a1 a2 tot : Nat) (hle : a1 ≤ a2) :
    emphasisRatio a1 tot ≤ emphasisRatio a2 tot := by
  unfold emphasisRatio
  by_cases h : (tot == 0) = true
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn),
        ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact Rat.le_refl
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h),
        ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hpos : 0 < tot := Nat.pos_of_ne_zero (beq_eq_false_iff_ne.mp (by
      cases hb : (tot == 0) <;> simp_all))
    have hcast : (a1 : Rat) ≤ (a2 : Rat) := Rat.intCast_le_intCast.mpr (Int.ofNat_le.mpr hle)
    exact div_le_div_of_nonneg_right hcast (nat_cast_rat_pos hpos)

/-- Adding an unaccented element never increases the deck emphasis ratio (dilution). -/
theorem emphasisRatio_dilution (acc tot : Nat) (hpos : 0 < tot) :
    emphasisRatio acc (tot + 1) ≤ emphasisRatio acc tot := by
  have hne1 : (tot + 1 == 0) = false := beq_eq_false_iff_ne.mpr (Nat.succ_ne_zero tot)
  have hne0 : (tot == 0) = false := beq_eq_false_iff_ne.mpr (Nat.ne_of_gt hpos)
  simp only [emphasisRatio, hne1, hne0, Bool.false_eq_true, ↓reduceIte]
  have hp0 := nat_cast_rat_pos hpos
  have hp1 := nat_cast_rat_pos (Nat.succ_pos tot)
  apply rat_div_le_div hp1 hp0
  have hle_den : (tot : Rat) ≤ ((tot + 1 : Nat) : Rat) :=
    Rat.intCast_le_intCast.mpr (Int.ofNat_le.mpr (Nat.le_succ tot))
  exact mul_le_mul_nonneg_left (nat_cast_rat_nonneg acc) hle_den

def riskStreakAux (cur best : Nat) : List Bool → Nat
  | [] => Nat.max cur best
  | true :: xs => riskStreakAux (cur + 1) (Nat.max (cur + 1) best) xs
  | false :: xs => riskStreakAux 0 (Nat.max cur best) xs

def riskStreak (xs : List Bool) : Nat := riskStreakAux 0 0 xs

private theorem riskStreakAux_le_bound (cur best : Nat) :
    ∀ xs : List Bool, riskStreakAux cur best xs ≤ Nat.max (cur + xs.length) best
  | [] => by simp only [riskStreakAux, List.length_nil, Nat.add_zero]; exact Nat.le_refl _
  | true :: xs => by
    have ih := riskStreakAux_le_bound (cur + 1) (Nat.max (cur + 1) best) xs
    have hs : Nat.max (cur + 1 + xs.length) (Nat.max (cur + 1) best) ≤
        Nat.max (cur + (true :: xs).length) best := by
      simp only [List.length_cons, Nat.max_def]
      split <;> split <;> split <;> omega
    exact Nat.le_trans ih hs
  | false :: xs => by
    have ih := riskStreakAux_le_bound 0 (Nat.max cur best) xs
    have hs : Nat.max (0 + xs.length) (Nat.max cur best) ≤
        Nat.max (cur + (false :: xs).length) best := by
      simp only [List.length_cons, Nat.max_def]
      split <;> split <;> split <;> omega
    exact Nat.le_trans ih hs

private theorem riskStreakAux_all_false (cur best : Nat) :
    ∀ n : Nat, riskStreakAux cur best (List.replicate n false) = Nat.max cur best
  | 0 => rfl
  | 1 => by
    simp only [List.replicate, riskStreakAux, Nat.zero_max]
  | n + 2 => by
    simp only [List.replicate_succ, riskStreakAux, Nat.zero_max]
    have ih := riskStreakAux_all_false 0 (Nat.max cur best) n
    exact Eq.trans ih (Nat.max_eq_right (Nat.zero_le _))

private theorem riskStreakAux_all_true (cur best : Nat) (hcb : cur ≥ best) :
    ∀ n : Nat, riskStreakAux cur best (List.replicate n true) = cur + n
  | 0 => by
    simp only [List.replicate_zero, riskStreakAux, Nat.add_zero]
    exact Nat.max_eq_left hcb
  | n + 1 => by
    simp only [List.replicate_succ, riskStreakAux]
    have hmax : Nat.max (cur + 1) best = cur + 1 := Nat.max_eq_left (by omega)
    rw [hmax, riskStreakAux_all_true (cur + 1) (cur + 1) (Nat.le_refl _) n]
    omega

theorem riskStreak_nil : riskStreak [] = 0 := rfl

theorem riskStreak_le_length (xs : List Bool) : riskStreak xs ≤ xs.length := by
  have h := riskStreakAux_le_bound 0 0 xs
  have hlen : Nat.max (0 + xs.length) 0 = xs.length := by
    simp only [Nat.max_def]
    split <;> omega
  exact Nat.le_trans h (Nat.le_of_eq hlen)

theorem riskStreak_all_false (n : Nat) : riskStreak (List.replicate n false) = 0 := by
  simp only [riskStreak]
  rw [riskStreakAux_all_false 0 0 n]
  rfl

theorem riskStreak_all_true (n : Nat) : riskStreak (List.replicate n true) = n := by
  simp only [riskStreak]
  rw [riskStreakAux_all_true 0 0 (Nat.le_refl 0) n]
  omega

/-! ### 3. Cross-Slide Range & Adjacent Jump Bounds -/

def absDiffRat (a b : Rat) : Rat :=
  if a ≤ b then b - a else a - b

theorem absDiffRat_nonneg (a b : Rat) : 0 ≤ absDiffRat a b := by
  unfold absDiffRat
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]; exact sub_nonneg_of_le h
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]; exact sub_nonneg_of_le (le_of_not_le_r h)

theorem absDiffRat_shift_invariant (a b c : Rat) :
    absDiffRat (a + c) (b + c) = absDiffRat a b := by
  unfold absDiffRat
  by_cases h : a ≤ b
  · have hc : a + c ≤ b + c := by
      have h1 := add_le_add_left_r (c := c) h
      rwa [Rat.add_comm c a, Rat.add_comm c b] at h1
    rw [ite_eq_left_iff.mpr (fun hn => absurd hc hn),
        ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    grind
  · have hc : ¬ (a + c ≤ b + c) := by
      intro hle
      exact h (by
        have h1 := add_le_add_left_r (c := -c) hle
        have ha : -c + (a + c) = a := by grind
        have hb : -c + (b + c) = b := by grind
        rwa [ha, hb] at h1)
    rw [ite_eq_right_iff.mpr (fun hp => absurd hp hc),
        ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    grind

theorem absDiffRat_le_of_mem_interval {lo hi a b : Rat}
    (ha : lo ≤ a ∧ a ≤ hi) (hb : lo ≤ b ∧ b ≤ hi) :
    absDiffRat a b ≤ hi - lo := by
  unfold absDiffRat
  by_cases h : a ≤ b
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    apply le_of_sub_nonneg
    have heq : (hi - lo) - (b - a) = (hi - b) + (a - lo) := by grind
    rw [heq]
    exact add_nonneg_r (sub_nonneg_of_le hb.2) (sub_nonneg_of_le ha.1)
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    apply le_of_sub_nonneg
    have heq : (hi - lo) - (a - b) = (hi - a) + (b - lo) := by grind
    rw [heq]
    exact add_nonneg_r (sub_nonneg_of_le ha.2) (sub_nonneg_of_le hb.1)

def maxAdjJumpRat : List Rat → Rat
  | [] => 0
  | [_] => 0
  | a :: b :: rest => ratMax (absDiffRat a b) (maxAdjJumpRat (b :: rest))

theorem maxAdjJumpRat_nonneg : ∀ xs : List Rat, 0 ≤ maxAdjJumpRat xs
  | [] => Rat.le_refl
  | [_] => Rat.le_refl
  | a :: b :: _rest => Rat.le_trans (absDiffRat_nonneg a b) (le_ratMax_left _ _)

theorem maxAdjJumpRat_le_of_bounded (lo hi : Rat) (hlh : lo ≤ hi) :
    ∀ xs : List Rat, (∀ x ∈ xs, lo ≤ x ∧ x ≤ hi) → maxAdjJumpRat xs ≤ hi - lo
  | [], _ => sub_nonneg_of_le hlh
  | [_], _ => sub_nonneg_of_le hlh
  | a :: b :: rest, h => by
    simp only [maxAdjJumpRat]
    apply ratMax_le
    · exact absDiffRat_le_of_mem_interval (h a List.mem_cons_self)
        (h b (List.mem_cons_of_mem a List.mem_cons_self))
    · exact maxAdjJumpRat_le_of_bounded lo hi hlh (b :: rest)
        (fun x hx => h x (List.mem_cons_of_mem a hx))

/-- In `slide-stack`, every body font is clamped into `[8.8, 12.0] px` (`[44/5, 12]`),
    so cross-slide adjacent body-font jump never exceeds `16/5 = 3.2 px`. -/
theorem font_band_max_jump_bound (xs : List Rat)
    (h : ∀ x ∈ xs, Rat.divInt 44 5 ≤ x ∧ x ≤ 12) :
    maxAdjJumpRat xs ≤ Rat.divInt 16 5 := by
  have hlh : Rat.divInt 44 5 ≤ 12 := by decide
  have hb := maxAdjJumpRat_le_of_bounded (Rat.divInt 44 5) 12 hlh xs h
  have heq : (12 : Rat) - Rat.divInt 44 5 = Rat.divInt 16 5 := by
    rw [Rat.divInt_eq_div, Rat.divInt_eq_div]
    simp only [Rat.div_def]
    grind
  rwa [heq] at hb

end SlideStack.DeckRhythm
