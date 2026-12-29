import SlideStack.RatOrder

/-!
# Exact 2D Budget 0-1 Knapsack DP & Largest-Remainder Allocation Proofs (Layer 3)

Pure Lean 4 (NO Mathlib) exact proofs of the core invariants in
`mcp/slide_logic/layer3_deck_budget.py`:
  1. Exact 2D 0-1 Knapsack DP (`SlideSpec`, `Subseq`, `knapsackOpt`):
       - Base cases (`[]`, `k = 0`).
       - Monotonicity in slide cap `k` and time budget `t`.
       - Bellman optimality lower bounds (`skip` and `take`).
       - **Global Optimality (`knapsackOpt_ge_any_feasible`)**: `knapsackOpt xs k t`
         is at least the value of EVERY feasible subsequence of `xs`.
       - **Constructive Achievability (`knapsackOpt_achievable`)**: there EXISTS a
         feasible subsequence achieving exact value `knapsackOpt xs k t`.
       - Mandatory budget infeasibility: if `mandTime > capT` or `mandCount > capK`,
         no extension with optional slides can satisfy the constraints.
  2. Largest-Remainder Integer Allocation (`sumNat`, `addOneFirst`):
       - Sum conservation (`addOneFirst_sum`, `largest_remainder_conserves_budget`).
       - Length preservation and pointwise non-decrease (`floor ≤ allocated`).
-/

namespace SlideStack.DeckBudget

/-! ### 1. Exact 2D 0-1 Knapsack DP Optimality & Achievability -/

structure SlideSpec where
  time : Nat
  value : Nat

inductive Subseq : List SlideSpec → List SlideSpec → Prop where
  | nil : Subseq [] []
  | skip (x : SlideSpec) {ys xs : List SlideSpec} : Subseq ys xs → Subseq ys (x :: xs)
  | take (x : SlideSpec) {ys xs : List SlideSpec} : Subseq ys xs → Subseq (x :: ys) (x :: xs)

def subTime : List SlideSpec → Nat
  | [] => 0
  | x :: xs => x.time + subTime xs

def subValue : List SlideSpec → Nat
  | [] => 0
  | x :: xs => x.value + subValue xs

def knapsackOpt : List SlideSpec → Nat → Nat → Nat
  | [], _, _ => 0
  | _, 0, _ => 0
  | x :: xs, k + 1, t =>
    let skip := knapsackOpt xs (k + 1) t
    if x.time ≤ t then
      Nat.max skip (x.value + knapsackOpt xs k (t - x.time))
    else
      skip

theorem knapsackOpt_nil (k t : Nat) : knapsackOpt [] k t = 0 := rfl

theorem knapsackOpt_zero_k (xs : List SlideSpec) (t : Nat) : knapsackOpt xs 0 t = 0 := by
  cases xs <;> rfl

theorem knapsackOpt_cons_ge_skip (x : SlideSpec) (xs : List SlideSpec) (k t : Nat) :
    knapsackOpt xs (k + 1) t ≤ knapsackOpt (x :: xs) (k + 1) t := by
  simp only [knapsackOpt]
  by_cases h : x.time ≤ t
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact Nat.le_max_left _ _
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    exact Nat.le_refl _

theorem knapsackOpt_cons_ge_take (x : SlideSpec) (xs : List SlideSpec) (k t : Nat)
    (hle : x.time ≤ t) :
    x.value + knapsackOpt xs k (t - x.time) ≤ knapsackOpt (x :: xs) (k + 1) t := by
  simp only [knapsackOpt]
  rw [ite_eq_left_iff.mpr (fun hn => absurd hle hn)]
  exact Nat.le_max_right _ _

theorem knapsackOpt_mono_t : ∀ (xs : List SlideSpec) (k t1 t2 : Nat),
    t1 ≤ t2 → knapsackOpt xs k t1 ≤ knapsackOpt xs k t2
  | [], _, _, _, _ => Nat.le_refl 0
  | _ :: _, 0, _, _, _ => Nat.le_refl 0
  | x :: xs, k + 1, t1, t2, hle => by
    unfold knapsackOpt
    have hskip := knapsackOpt_mono_t xs (k + 1) t1 t2 hle
    by_cases h1 : x.time ≤ t1
    · have h2 : x.time ≤ t2 := Nat.le_trans h1 hle
      rw [ite_eq_left_iff.mpr (fun hn => absurd h1 hn),
          ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
      have htake := knapsackOpt_mono_t xs k (t1 - x.time) (t2 - x.time) (Nat.sub_le_sub_right hle x.time)
      simp only [Nat.max_def]
      split <;> split <;> omega
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h1)]
      by_cases h2 : x.time ≤ t2
      · rw [ite_eq_left_iff.mpr (fun hn => absurd h2 hn)]
        exact Nat.le_trans hskip (Nat.le_max_left _ _)
      · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h2)]
        exact hskip

theorem knapsackOpt_mono_k : ∀ (xs : List SlideSpec) (k1 k2 t : Nat),
    k1 ≤ k2 → knapsackOpt xs k1 t ≤ knapsackOpt xs k2 t
  | [], _, _, _, _ => Nat.le_refl 0
  | _ :: _, 0, k2, t, _ => by rw [knapsackOpt_zero_k]; exact Nat.zero_le _
  | x :: xs, k1 + 1, k2, t, hle => by
    cases k2 with
    | zero => omega
    | succ k2' =>
      unfold knapsackOpt
      have hk : k1 ≤ k2' := by omega
      have hskip := knapsackOpt_mono_k xs (k1 + 1) (k2' + 1) t (by omega)
      by_cases h : x.time ≤ t
      · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn),
            ite_eq_left_iff.mpr (fun hn => absurd h hn)]
        have htake := knapsackOpt_mono_k xs k1 k2' (t - x.time) hk
        simp only [Nat.max_def]
        split <;> split <;> omega
      · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h),
            ite_eq_right_iff.mpr (fun hp => absurd hp h)]
        exact hskip

/-- **Global Optimality Theorem**: `knapsackOpt xs k t` dominates every feasible subsequence. -/
theorem knapsackOpt_ge_any_feasible :
    ∀ {ys xs : List SlideSpec}, Subseq ys xs →
      ∀ k t : Nat, ys.length ≤ k → subTime ys ≤ t → subValue ys ≤ knapsackOpt xs k t
  | _, _, .nil, _, _, _, _ => Nat.le_refl 0
  | ys, x :: xs, .skip _ hsub, k, t, hk, ht => by
    cases k with
    | zero =>
      cases ys with
      | nil => rw [knapsackOpt_zero_k]; exact Nat.le_refl 0
      | cons _ _ => simp only [List.length_cons] at hk; omega
    | succ k' =>
      exact Nat.le_trans (knapsackOpt_ge_any_feasible hsub (k' + 1) t hk ht)
        (knapsackOpt_cons_ge_skip x xs k' t)
  | x :: ys, _ :: xs, .take _ hsub, k, t, hk, ht => by
    cases k with
    | zero => simp only [List.length_cons] at hk; omega
    | succ k' =>
      simp only [subTime, subValue, List.length_cons] at hk ht ⊢
      have hxt : x.time ≤ t := by omega
      have hih := knapsackOpt_ge_any_feasible hsub k' (t - x.time) (by omega) (by omega)
      have hadd : x.value + subValue ys ≤ x.value + knapsackOpt xs k' (t - x.time) := by omega
      exact Nat.le_trans hadd (knapsackOpt_cons_ge_take x xs k' t hxt)

/-- **Constructive Achievability Theorem**: there exists a feasible subsequence attaining
    exact value `knapsackOpt xs k t`. -/
theorem knapsackOpt_achievable :
    ∀ (xs : List SlideSpec) (k t : Nat),
      ∃ ys : List SlideSpec,
        Subseq ys xs ∧ ys.length ≤ k ∧ subTime ys ≤ t ∧ subValue ys = knapsackOpt xs k t
  | [], _, _ => ⟨[], .nil, Nat.zero_le _, Nat.zero_le _, rfl⟩
  | x :: xs, 0, t => by
    have ⟨ys, hsub, hlen, htime, hval⟩ := knapsackOpt_achievable xs 0 t
    exact ⟨ys, .skip x hsub, hlen, htime, by rw [knapsackOpt_zero_k] at hval ⊢; exact hval⟩
  | x :: xs, k + 1, t => by
    have ⟨ysS, hsubS, hlenS, htimeS, hvalS⟩ := knapsackOpt_achievable xs (k + 1) t
    unfold knapsackOpt
    by_cases h : x.time ≤ t
    · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
      have ⟨ysT, hsubT, hlenT, htimeT, hvalT⟩ := knapsackOpt_achievable xs k (t - x.time)
      by_cases hcmp : knapsackOpt xs (k + 1) t ≤ x.value + knapsackOpt xs k (t - x.time)
      · refine ⟨x :: ysT, .take x hsubT, ?_, ?_, ?_⟩
        · simp only [List.length_cons]; omega
        · simp only [subTime]; omega
        · simp only [subValue, hvalT]
          exact Eq.symm (Nat.max_eq_right hcmp)
      · refine ⟨ysS, .skip x hsubS, hlenS, htimeS, ?_⟩
        rw [hvalS]
        exact Eq.symm (Nat.max_eq_left (by omega))
    · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
      exact ⟨ysS, .skip x hsubS, hlenS, htimeS, hvalS⟩

/-- Honest infeasibility: if mandatory time alone exceeds budget, no extension is feasible. -/
theorem mandatory_time_infeasible (mandTime optTime capT : Nat) (h : capT < mandTime) :
    ¬ (mandTime + optTime ≤ capT) := by
  omega

/-- Honest infeasibility: if mandatory slide count exceeds cap, no extension is feasible. -/
theorem mandatory_count_infeasible (mandCount optCount capK : Nat) (h : capK < mandCount) :
    ¬ (mandCount + optCount ≤ capK) := by
  omega

/-! ### 2. Largest-Remainder Integer Second Allocation -/

def sumNat : List Nat → Nat
  | [] => 0
  | x :: xs => x + sumNat xs

def addOneFirst : Nat → List Nat → List Nat
  | 0, xs => xs
  | _ + 1, [] => []
  | r + 1, x :: xs => (x + 1) :: addOneFirst r xs

theorem sumNat_nil : sumNat [] = 0 := rfl

theorem sumNat_cons (x : Nat) (xs : List Nat) : sumNat (x :: xs) = x + sumNat xs := rfl

theorem sumNat_append : ∀ xs ys : List Nat, sumNat (xs ++ ys) = sumNat xs + sumNat ys
  | [], ys => by simp only [List.nil_append, sumNat, Nat.zero_add]
  | x :: xs, ys => by
    simp only [List.cons_append, sumNat, sumNat_append xs ys]
    omega

theorem addOneFirst_zero (xs : List Nat) : addOneFirst 0 xs = xs := rfl

theorem addOneFirst_length : ∀ (r : Nat) (xs : List Nat),
    (addOneFirst r xs).length = xs.length
  | 0, _ => rfl
  | _ + 1, [] => rfl
  | r + 1, _ :: xs => by
    simp only [addOneFirst, List.length_cons, addOneFirst_length r xs]

/-- Adding `1` to the first `r` floors increases the total sum by exactly `r` when `r ≤ length`. -/
theorem addOneFirst_sum : ∀ (r : Nat) (xs : List Nat),
    r ≤ xs.length → sumNat (addOneFirst r xs) = sumNat xs + r
  | 0, _, _ => by simp only [addOneFirst, Nat.add_zero]
  | r + 1, [], h => by simp only [List.length_nil] at h; omega
  | r + 1, x :: xs, h => by
    simp only [addOneFirst, sumNat, List.length_cons] at h ⊢
    rw [addOneFirst_sum r xs (by omega)]
    omega

/-- **Exact Budget Conservation Theorem**: Largest-Remainder rounding always sums exactly
    to the integer budget `budget`. -/
theorem largest_remainder_conserves_budget (floors : List Nat) (budget : Nat)
    (hle : sumNat floors ≤ budget) (hrem : budget - sumNat floors ≤ floors.length) :
    sumNat (addOneFirst (budget - sumNat floors) floors) = budget := by
  rw [addOneFirst_sum (budget - sumNat floors) floors hrem]
  omega

/-- Every slide keeps at least its base floor allocation after remainder distribution. -/
theorem addOneFirst_getD_ge : ∀ (r i : Nat) (xs : List Nat),
    xs.getD i 0 ≤ (addOneFirst r xs).getD i 0
  | 0, _, _ => Nat.le_refl _
  | _ + 1, _, [] => Nat.le_refl _
  | r + 1, 0, x :: xs => by
    simp only [addOneFirst, List.getD_cons_zero]
    omega
  | r + 1, i + 1, x :: xs => by
    simp only [addOneFirst, List.getD_cons_succ]
    exact addOneFirst_getD_ge r i xs

end SlideStack.DeckBudget
