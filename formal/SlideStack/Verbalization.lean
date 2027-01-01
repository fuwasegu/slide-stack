import SlideStack.RatOrder

/-!
# Verbalization Density & Orthogonal Subspace Residual Proofs (Layers 1 & 3)

Pure Lean 4 (NO Mathlib) exact proofs of the core invariants in
`mcp/slide_logic/layer3_verbalization.py` and
`SlideLogicEngine.audit_title_body_grounding` (`layer1_geometry.py`):
  1. Anchor-absence rule soundness (`unanchoredFlag`):
       - `anchored_never_flagged`, `no_trigger_never_flagged`,
         `unanchoredFlag_iff`, `flag_mono_add_anchor`.
  2. Caller-driven explicit slot coverage algebra (`missingSlots`):
       - `missingSlots_nil_req` (universal mode never flags!),
         `mem_missingSlots_iff`, `missingSlots_length_le`,
         `fill_all_clears_missing`, `fill_subset_mono`.
  3. Verbalization score strictness (`cappedPct`):
       - `cappedPct_le_100`, `cappedPct_eq_100_iff_zero_warn`.
  4. Exact rational inner-product orthogonal projection & Pythagoras bound:
       - `dotR_comm`, `normSqR_nonneg`, `dotR_scale_left`, `dotR_sub_left`,
       - `dotR_residual_orth`: `dotR (t - ⟨t, q⟩ q) q = 0` for unit `q`
       - `pythagoras_orth_proj`: `‖t‖² = ⟨t, q⟩² + ‖t - ⟨t, q⟩ q‖²`
       - `residSq_bounds_unit`: `0 ≤ ‖r‖² ∧ ‖r‖² ≤ 1` for unit `t, q`
-/

namespace SlideStack.Verbalization

/-! ### 1. Anchor-Absence Rule Soundness -/

def unanchoredFlag (hasTrigger hasAnchor : Bool) : Bool :=
  hasTrigger && !hasAnchor

theorem anchored_never_flagged (hasTrigger : Bool) :
    unanchoredFlag hasTrigger true = false := by
  cases hasTrigger <;> rfl

theorem no_trigger_never_flagged (hasAnchor : Bool) :
    unanchoredFlag false hasAnchor = false := rfl

theorem unanchoredFlag_iff (hasTrigger hasAnchor : Bool) :
    unanchoredFlag hasTrigger hasAnchor = true ↔ hasTrigger = true ∧ hasAnchor = false := by
  cases hasTrigger <;> cases hasAnchor <;> decide

theorem flag_mono_add_anchor (hasTrigger : Bool) :
    unanchoredFlag hasTrigger true = false ∧
    (unanchoredFlag hasTrigger true = true → unanchoredFlag hasTrigger false = true) := by
  cases hasTrigger <;> decide

/-! ### 2. Caller-Driven Explicit Slot Coverage Algebra -/

def missingSlots (req filled : List Nat) : List Nat :=
  req.filter (fun s => !filled.contains s)

theorem missingSlots_nil_req (filled : List Nat) :
    missingSlots [] filled = [] := rfl

theorem mem_missingSlots_iff (req filled : List Nat) (s : Nat) :
    s ∈ missingSlots req filled ↔ s ∈ req ∧ s ∉ filled := by
  unfold missingSlots
  rw [List.mem_filter]
  simp [List.contains_eq_mem]

theorem missingSlots_length_le (req filled : List Nat) :
    (missingSlots req filled).length ≤ req.length :=
  List.length_filter_le _ req

theorem fill_all_clears_missing (req : List Nat) :
    missingSlots req req = [] := by
  cases h : missingSlots req req with
  | nil => rfl
  | cons x xs =>
    have hm : x ∈ missingSlots req req := by simp [h]
    have ⟨h1, h2⟩ := (mem_missingSlots_iff req req x).mp hm
    exact absurd h1 h2

theorem fill_subset_mono (req f1 f2 : List Nat) (hsub : ∀ x ∈ f1, x ∈ f2) :
    ∀ s ∈ missingSlots req f2, s ∈ missingSlots req f1 := by
  intro s hs
  have ⟨hr, hn2⟩ := (mem_missingSlots_iff req f2 s).mp hs
  exact (mem_missingSlots_iff req f1 s).mpr ⟨hr, fun h1 => hn2 (hsub s h1)⟩

theorem adding_slot_never_adds_missing (req filled : List Nat) (newSlot s : Nat) :
    s ∈ missingSlots req (newSlot :: filled) → s ∈ missingSlots req filled :=
  fill_subset_mono req filled (newSlot :: filled) (fun _ hx => List.mem_cons_of_mem _ hx) s

/-! ### 3. Verbalization Score Strictness -/

def cappedPct (rawPct warnCnt : Nat) : Nat :=
  if warnCnt == 0 then 100 else min 99 rawPct

theorem cappedPct_le_100 (rawPct warnCnt : Nat) :
    cappedPct rawPct warnCnt ≤ 100 := by
  unfold cappedPct
  split
  · exact Nat.le_refl 100
  · omega

theorem cappedPct_eq_100_iff_zero_warn (rawPct warnCnt : Nat) :
    cappedPct rawPct warnCnt = 100 ↔ warnCnt = 0 := by
  unfold cappedPct
  constructor
  · intro h
    cases hw : warnCnt with
    | zero => rfl
    | succ k =>
      rw [hw] at h
      simp at h
      omega
  · intro h
    rw [h]
    rfl

theorem nonzero_warn_lt_100 (rawPct warnCnt : Nat) (h : 0 < warnCnt) :
    cappedPct rawPct warnCnt < 100 := by
  unfold cappedPct
  have hb : (warnCnt == 0) = false := by
    cases warnCnt with
    | zero => omega
    | succ _ => rfl
  rw [hb]
  simp
  omega

/-! ### 4. Rational Inner-Product Orthogonal Projection & Residual Bound -/

def dotR : List Rat → List Rat → Rat
  | x :: xs, y :: ys => x * y + dotR xs ys
  | _, _ => 0

def normSqR (v : List Rat) : Rat := dotR v v

def scaleR (c : Rat) : List Rat → List Rat
  | [] => []
  | x :: xs => (c * x) :: scaleR c xs

def subR : List Rat → List Rat → List Rat
  | x :: xs, y :: ys => (x - y) :: subR xs ys
  | _, _ => []

theorem dotR_comm : ∀ (a b : List Rat), dotR a b = dotR b a
  | [], [] => rfl
  | [], _ :: _ => rfl
  | _ :: _, [] => rfl
  | x :: xs, y :: ys => by
    simp only [dotR]
    rw [Rat.mul_comm x y, dotR_comm xs ys]

theorem normSqR_nonneg : ∀ (v : List Rat), 0 ≤ normSqR v
  | [] => by simp [normSqR, dotR]
  | x :: xs => by
    simp only [normSqR, dotR]
    exact SlideStack.RatOrder.add_nonneg_r (SlideStack.RatOrder.sq_nonneg_r x) (normSqR_nonneg xs)

theorem dotR_scale_left (c : Rat) : ∀ (a b : List Rat),
    dotR (scaleR c a) b = c * dotR a b
  | [], [] => by simp [scaleR, dotR, Rat.mul_zero]
  | [], _ :: _ => by simp [scaleR, dotR, Rat.mul_zero]
  | _ :: _, [] => by simp [scaleR, dotR, Rat.mul_zero]
  | x :: xs, y :: ys => by
    simp only [scaleR, dotR]
    rw [dotR_scale_left c xs ys]
    grind

theorem dotR_scale_right (c : Rat) (a b : List Rat) :
    dotR a (scaleR c b) = c * dotR a b := by
  rw [dotR_comm, dotR_scale_left, dotR_comm]

theorem dotR_sub_left : ∀ (a b c : List Rat),
    a.length = b.length → b.length = c.length →
    dotR (subR a b) c = dotR a c - dotR b c
  | [], [], [], _, _ => by simp only [subR, dotR]; grind
  | x :: xs, y :: ys, z :: zs, h1, h2 => by
    simp only [List.length_cons, Nat.add_right_cancel_iff] at h1 h2
    simp only [subR, dotR]
    rw [dotR_sub_left xs ys zs h1 h2]
    grind

theorem dotR_sub_right (a b c : List Rat)
    (h1 : b.length = c.length) (h2 : c.length = a.length) :
    dotR a (subR b c) = dotR a b - dotR a c := by
  rw [dotR_comm, dotR_sub_left b c a h1 h2, dotR_comm b a, dotR_comm c a]

theorem scaleR_length (c : Rat) : ∀ (v : List Rat), (scaleR c v).length = v.length
  | [] => rfl
  | _ :: xs => by simp [scaleR, scaleR_length c xs]

theorem subR_length : ∀ (a b : List Rat), a.length = b.length → (subR a b).length = a.length
  | [], [], _ => rfl
  | _ :: xs, _ :: ys, h => by
    simp only [List.length_cons, Nat.add_right_cancel_iff] at h
    simp [subR, subR_length xs ys h]

theorem dotR_residual_orth (t q : List Rat) (hlen : t.length = q.length) (hq : normSqR q = 1) :
    dotR (subR t (scaleR (dotR t q) q)) q = 0 := by
  have hs : (scaleR (dotR t q) q).length = q.length := scaleR_length (dotR t q) q
  rw [dotR_sub_left t (scaleR (dotR t q) q) q (hlen.trans hs.symm) hs, dotR_scale_left]
  change dotR t q - dotR t q * normSqR q = 0
  rw [hq]
  grind

theorem pythagoras_orth_proj (t q : List Rat) (hlen : t.length = q.length) (hq : normSqR q = 1) :
    normSqR t = (dotR t q) * (dotR t q) + normSqR (subR t (scaleR (dotR t q) q)) := by
  let c := dotR t q
  let p := scaleR c q
  let r := subR t p
  have hp_len : p.length = q.length := scaleR_length c q
  have htp_len : t.length = p.length := hlen.trans hp_len.symm
  have hr_len : r.length = t.length := subR_length t p htp_len
  have hnorm_r : normSqR r = normSqR t - 2 * c * c + c * c := by
    change dotR r r = dotR t t - 2 * c * c + c * c
    rw [dotR_sub_left t p r htp_len (htp_len.symm.trans hr_len.symm)]
    rw [dotR_sub_right t t p htp_len htp_len.symm]
    rw [dotR_sub_right p t p htp_len rfl]
    have htp : dotR t p = c * c := by rw [dotR_scale_right]
    have hpt : dotR p t = c * c := by rw [dotR_scale_left, dotR_comm q t]
    have hpp : dotR p p = c * c := by
      rw [dotR_scale_left, dotR_scale_right]
      change c * (c * normSqR q) = c * c
      rw [hq]
      grind
    rw [htp, hpt, hpp]
    grind
  change normSqR t = c * c + normSqR r
  rw [hnorm_r]
  grind

theorem residSq_bounds_unit (t q : List Rat) (hlen : t.length = q.length) (ht : normSqR t = 1) (hq : normSqR q = 1) :
    0 ≤ normSqR (subR t (scaleR (dotR t q) q)) ∧
    normSqR (subR t (scaleR (dotR t q) q)) ≤ 1 := by
  refine ⟨normSqR_nonneg _, ?_⟩
  have hpyth := pythagoras_orth_proj t q hlen hq
  rw [ht] at hpyth
  have hsq_nn : 0 ≤ (dotR t q) * (dotR t q) := SlideStack.RatOrder.sq_nonneg_r (dotR t q)
  have hsub : normSqR (subR t (scaleR (dotR t q) q)) = 1 - (dotR t q) * (dotR t q) := by grind
  rw [hsub]
  exact SlideStack.RatOrder.sub_le_self_r hsq_nn

end SlideStack.Verbalization
