import SlideStack.RatOrder

/-!
# Layer 1 Geometry & Logit Prior Mean-Centering Formal Proofs

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs for:
  1. 1D model-independent 1 AU relative abstraction depth (`layer1_geometry.py`):
     shift invariance, non-zero scale invariance, reflexivity, and cocycle additivity.
  2. Arbitrary-dimension vector space `ℚ^d` (`List Rat`):
     inner product algebra, positive (semi-)definiteness, **Cauchy-Schwarz inequality**,
     and cosine-similarity-squared bound `≤ 1`.
  3. Orthogonal complement projection (`export_visual_map` radial decomposition):
     exact perpendicularity and Pythagorean norm decomposition.
  4. True `d`-D abstraction axis & 1 AU invariance:
     anisotropy translation invariance on anchor pair sums, shift & scale invariance,
     reflexivity, and cocycle additivity.
  5. General `n`-vector mean-centering zero-sum theorem & Silhouette coefficient bounds.
  6. 4-class logit Prior Mean-Centering (`layer2_argument.py`):
     zero-sum, idempotency, constant offset invariance, and exact additive bias cancellation.
-/

namespace SlideStack.Layer1Geometry

open SlideStack.RatOrder

/-! ### 1D Relative Abstraction Depth (1 AU) -/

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

/-! ### Arbitrary-Dimension Vector Space (`ℚ^d`) -/

def vecZero (d : Nat) : List Rat := List.replicate d 0

def vecAdd : List Rat → List Rat → List Rat
  | x :: xs, y :: ys => (x + y) :: vecAdd xs ys
  | _, _ => []

def vecSub : List Rat → List Rat → List Rat
  | x :: xs, y :: ys => (x - y) :: vecSub xs ys
  | _, _ => []

def vecScale (c : Rat) : List Rat → List Rat
  | [] => []
  | x :: xs => (c * x) :: vecScale c xs

def dot : List Rat → List Rat → Rat
  | x :: xs, y :: ys => x * y + dot xs ys
  | _, _ => 0

def vecSum (d : Nat) : List (List Rat) → List Rat
  | [] => vecZero d
  | v :: vs => vecAdd v (vecSum d vs)

theorem vecZero_length (d : Nat) : (vecZero d).length = d :=
  List.length_replicate

theorem vecScale_length (c : Rat) (v : List Rat) :
    (vecScale c v).length = v.length := by
  induction v with
  | nil => rfl
  | cons x xs ih => simp only [vecScale, List.length_cons, ih]

theorem vecAdd_length :
    ∀ u v : List Rat, u.length = v.length → (vecAdd u v).length = u.length
  | [], [], _ => rfl
  | x :: xs, y :: ys, h => by
    simp only [List.length_cons, Nat.succ.injEq] at h
    simp only [vecAdd, List.length_cons, vecAdd_length xs ys h]

theorem vecSub_length :
    ∀ u v : List Rat, u.length = v.length → (vecSub u v).length = u.length
  | [], [], _ => rfl
  | x :: xs, y :: ys, h => by
    simp only [List.length_cons, Nat.succ.injEq] at h
    simp only [vecSub, List.length_cons, vecSub_length xs ys h]

theorem vecSum_length (d : Nat) :
    ∀ vs : List (List Rat), (∀ v ∈ vs, v.length = d) → (vecSum d vs).length = d
  | [], _ => vecZero_length d
  | v :: vs, h => by
    have hv : v.length = d := h v List.mem_cons_self
    have hvs : (vecSum d vs).length = d :=
      vecSum_length d vs (fun w hw => h w (List.mem_cons_of_mem v hw))
    simp only [vecSum]
    rw [vecAdd_length v (vecSum d vs) (Eq.trans hv hvs.symm), hv]

theorem vecAdd_zero_right :
    ∀ (u : List Rat), vecAdd u (vecZero u.length) = u
  | [] => rfl
  | x :: xs => by
    change (x + 0) :: vecAdd xs (vecZero xs.length) = x :: xs
    rw [vecAdd_zero_right xs]
    have hx : x + 0 = x := by grind
    rw [hx]

theorem dot_comm : ∀ u v : List Rat, dot u v = dot v u
  | [], [] => rfl
  | [], _ :: _ => rfl
  | _ :: _, [] => rfl
  | x :: xs, y :: ys => by
    simp only [dot, dot_comm xs ys]
    grind

theorem dot_zero_right : ∀ (u : List Rat) (d : Nat), dot u (vecZero d) = 0
  | [], _ => rfl
  | _ :: _, 0 => rfl
  | x :: xs, d + 1 => by
    change x * 0 + dot xs (vecZero d) = 0
    rw [dot_zero_right xs d]
    grind

theorem dot_zero_left (d : Nat) (v : List Rat) : dot (vecZero d) v = 0 := by
  rw [dot_comm]
  exact dot_zero_right v d

theorem dot_scale_left :
    ∀ (c : Rat) (u v : List Rat), dot (vecScale c u) v = c * dot u v
  | _, [], _ => by simp only [vecScale, dot]; grind
  | _, _ :: _, [] => by simp only [vecScale, dot]; grind
  | c, x :: xs, y :: ys => by
    simp only [vecScale, dot, dot_scale_left c xs ys]
    grind

theorem dot_scale_right (c : Rat) (u v : List Rat) :
    dot u (vecScale c v) = c * dot u v := by
  rw [dot_comm, dot_scale_left, dot_comm]

theorem dot_add_left :
    ∀ (u v w : List Rat), u.length = v.length →
      dot (vecAdd u v) w = dot u w + dot v w
  | [], [], _, _ => by simp only [vecAdd, dot]; grind
  | x :: xs, y :: ys, [], _ => by simp only [vecAdd, dot]; grind
  | x :: xs, y :: ys, z :: zs, h => by
    simp only [List.length_cons, Nat.succ.injEq] at h
    simp only [vecAdd, dot, dot_add_left xs ys zs h]
    grind

theorem dot_add_right (u v w : List Rat) (h : v.length = w.length) :
    dot u (vecAdd v w) = dot u v + dot u w := by
  rw [dot_comm, dot_add_left v w u h, dot_comm v u, dot_comm w u]

theorem dot_sub_left :
    ∀ (u v w : List Rat), u.length = v.length →
      dot (vecSub u v) w = dot u w - dot v w
  | [], [], _, _ => by simp only [vecSub, dot]; grind
  | x :: xs, y :: ys, [], _ => by simp only [vecSub, dot]; grind
  | x :: xs, y :: ys, z :: zs, h => by
    simp only [List.length_cons, Nat.succ.injEq] at h
    simp only [vecSub, dot, dot_sub_left xs ys zs h]
    grind

theorem dot_sub_right (u v w : List Rat) (h : v.length = w.length) :
    dot u (vecSub v w) = dot u v - dot u w := by
  rw [dot_comm, dot_sub_left v w u h, dot_comm v u, dot_comm w u]

/-- Positive semi-definiteness of the Euclidean inner product over `ℚ^d`. -/
theorem dot_self_nonneg : ∀ v : List Rat, 0 ≤ dot v v
  | [] => Rat.le_refl
  | x :: xs => by
    simp only [dot]
    exact add_nonneg_r (sq_nonneg_r x) (dot_self_nonneg xs)

/-- Positive definiteness: `⟨v, v⟩ = 0` iff every coordinate of `v` is `0`. -/
theorem dot_self_eq_zero_iff : ∀ v : List Rat, dot v v = 0 ↔ ∀ x ∈ v, x = 0
  | [] => by
    constructor
    · intro _ _ h; exact nomatch h
    · intro _; rfl
  | x :: xs => by
    constructor
    · intro h
      have hx_nn : 0 ≤ x * x := sq_nonneg_r x
      have hxs_nn : 0 ≤ dot xs xs := dot_self_nonneg xs
      simp only [dot] at h
      have hx0 : x * x = 0 := by
        have hle : x * x ≤ 0 := by
          have := le_add_of_nonneg (a := x * x) hxs_nn
          rwa [h] at this
        exact Rat.le_antisymm hle hx_nn
      have hxs0 : dot xs xs = 0 := by
        rw [hx0, Rat.zero_add] at h
        exact h
      have hx_eq : x = 0 := (sq_eq_zero_iff x).mp hx0
      have hxs_eq : ∀ y ∈ xs, y = 0 := (dot_self_eq_zero_iff xs).mp hxs0
      intro y hy
      cases hy with
      | head => exact hx_eq
      | tail _ hmem => exact hxs_eq y hmem
    · intro h
      have hx : x = 0 := h x List.mem_cons_self
      have hxs : dot xs xs = 0 :=
        (dot_self_eq_zero_iff xs).mpr (fun y hy => h y (List.mem_cons_of_mem x hy))
      simp only [dot, hx, hxs]
      grind

theorem dot_eq_zero_of_right_zero :
    ∀ u v : List Rat, (∀ x ∈ v, x = 0) → dot u v = 0
  | [], _, _ => rfl
  | _ :: _, [], _ => rfl
  | x :: xs, y :: ys, h => by
    have hy : y = 0 := h y List.mem_cons_self
    have ih : dot xs ys = 0 :=
      dot_eq_zero_of_right_zero xs ys (fun z hz => h z (List.mem_cons_of_mem y hz))
    simp only [dot, hy, ih]
    grind

/-- **Cauchy-Schwarz inequality in arbitrary dimension `ℚ^d`**:
    `⟨u, v⟩² ≤ ⟨u, u⟩ · ⟨v, v⟩`. -/
theorem cauchy_schwarz_sq (u v : List Rat) (hlen : u.length = v.length) :
    dot u v * dot u v ≤ dot u u * dot v v := by
  by_cases hvv : dot v v = 0
  · have hv0 : ∀ x ∈ v, x = 0 := (dot_self_eq_zero_iff v).mp hvv
    have huv0 : dot u v = 0 := dot_eq_zero_of_right_zero u v hv0
    rw [huv0, hvv]
    grind
  · have hvv_pos : 0 < dot v v :=
      Rat.lt_iff_le_and_ne.mpr ⟨dot_self_nonneg v, fun h => hvv h.symm⟩
    let t : Rat := -(dot u v) / dot v v
    have hnn : 0 ≤ dot (vecAdd u (vecScale t v)) (vecAdd u (vecScale t v)) :=
      dot_self_nonneg _
    have hlen_tv : u.length = (vecScale t v).length := by
      rw [vecScale_length, hlen]
    have hexpand :
        dot (vecAdd u (vecScale t v)) (vecAdd u (vecScale t v)) =
          dot u u + 2 * t * dot u v + t * t * dot v v := by
      rw [dot_add_left u (vecScale t v) _ hlen_tv,
          dot_add_right u u (vecScale t v) hlen_tv,
          dot_add_right (vecScale t v) u (vecScale t v) hlen_tv,
          dot_scale_left t v u,
          dot_scale_right t u v,
          dot_scale_left t v (vecScale t v),
          dot_scale_right t v v,
          dot_comm v u]
      grind
    rw [hexpand] at hnn
    have hmul : 0 ≤ dot v v * (dot u u + 2 * t * dot u v + t * t * dot v v) :=
      Rat.mul_nonneg (Rat.le_of_lt hvv_pos) hnn
    have hsimp :
        dot v v * (dot u u + 2 * t * dot u v + t * t * dot v v) =
          dot u u * dot v v - dot u v * dot u v := by
      dsimp only [t]
      have htv : (-(dot u v) / dot v v) * dot v v = -(dot u v) :=
        div_mul_cancel_r (-(dot u v)) (dot v v) hvv
      calc dot v v * (dot u u + 2 * (-(dot u v) / dot v v) * dot u v +
              (-(dot u v) / dot v v) * (-(dot u v) / dot v v) * dot v v)
          = dot u u * dot v v + 2 * ((-(dot u v) / dot v v) * dot v v) * dot u v +
              ((-(dot u v) / dot v v) * dot v v) * ((-(dot u v) / dot v v) * dot v v) := by grind
        _ = dot u u * dot v v + 2 * (-(dot u v)) * dot u v + (-(dot u v)) * (-(dot u v)) := by
            rw [htv]
        _ = dot u u * dot v v - dot u v * dot u v := by grind
    rw [hsimp] at hmul
    exact le_of_sub_nonneg hmul

/-- Squared cosine similarity between any two non-zero vectors in `ℚ^d` lies in `[0, 1]`. -/
theorem cosine_sq_le_one (u v : List Rat) (hlen : u.length = v.length)
    (hu : 0 < dot u u) (hv : 0 < dot v v) :
    0 ≤ (dot u v * dot u v) / (dot u u * dot v v) ∧
      (dot u v * dot u v) / (dot u u * dot v v) ≤ 1 := by
  have hden : 0 < dot u u * dot v v := mul_pos_r hu hv
  exact ⟨div_nonneg_r (sq_nonneg_r _) hden,
         div_le_one_r (cauchy_schwarz_sq u v hlen) hden⟩

/-! ### Orthogonal Complement Projection (Radial Decomposition) -/

/-- Projection of vector `v` onto non-zero direction `p`. -/
def projOnto (v p : List Rat) : List Rat :=
  vecScale (dot v p / dot p p) p

/-- Orthogonal complement `v_⊥ = v - proj_p(v)` used by `export_visual_map`. -/
def orthComp (v p : List Rat) : List Rat :=
  vecSub v (projOnto v p)

/-- The orthogonal complement is strictly perpendicular to `p`: `⟨v_⊥, p⟩ = 0`. -/
theorem orthComp_perpendicular (v p : List Rat)
    (hlen : v.length = p.length) (hp : dot p p ≠ 0) :
    dot (orthComp v p) p = 0 := by
  unfold orthComp projOnto
  have hlen_proj : v.length = (vecScale (dot v p / dot p p) p).length := by
    rw [vecScale_length, hlen]
  rw [dot_sub_left v _ p hlen_proj, dot_scale_left, div_mul_cancel_r _ _ hp]
  grind

/-- Pythagorean theorem for radial-orthogonal decomposition in `ℚ^d`:
    `‖v‖² = ‖proj_p(v)‖² + ‖v_⊥‖²`. -/
theorem pythagorean_decomposition (v p : List Rat)
    (hlen : v.length = p.length) (hp : dot p p ≠ 0) :
    dot v v = dot (projOnto v p) (projOnto v p) + dot (orthComp v p) (orthComp v p) := by
  have hlen_proj : v.length = (projOnto v p).length := by
    unfold projOnto; rw [vecScale_length, hlen]
  have hlen_orth : (orthComp v p).length = v.length := by
    unfold orthComp; exact vecSub_length v _ hlen_proj
  have hsum : vecAdd (projOnto v p) (orthComp v p) = v := by
    have hrec : ∀ a b : List Rat, a.length = b.length → vecAdd b (vecSub a b) = a := by
      intro a b hab
      induction a generalizing b with
      | nil =>
        cases b with
        | nil => rfl
        | cons _ _ => simp at hab
      | cons x xs ih =>
        cases b with
        | nil => simp at hab
        | cons y ys =>
          simp only [List.length_cons, Nat.succ.injEq] at hab
          simp only [vecSub, vecAdd, ih ys hab]
          have : y + (x - y) = x := by grind
          rw [this]
    exact hrec v (projOnto v p) hlen_proj
  have horth : dot (orthComp v p) (projOnto v p) = 0 := by
    unfold projOnto
    rw [dot_scale_right, orthComp_perpendicular v p hlen hp, Rat.mul_zero]
  have hadd_len : (projOnto v p).length = (orthComp v p).length :=
    Eq.trans hlen_proj.symm hlen_orth.symm
  calc dot v v
      = dot (vecAdd (projOnto v p) (orthComp v p)) (vecAdd (projOnto v p) (orthComp v p)) := by
          rw [hsum]
    _ = dot (projOnto v p) (projOnto v p) + dot (orthComp v p) (orthComp v p) +
          2 * dot (orthComp v p) (projOnto v p) := by
          rw [dot_add_left _ _ _ hadd_len,
              dot_add_right _ _ _ hadd_len,
              dot_add_right _ _ _ hadd_len,
              dot_comm (projOnto v p) (orthComp v p)]
          grind
    _ = dot (projOnto v p) (projOnto v p) + dot (orthComp v p) (orthComp v p) := by
          rw [horth]; grind

/-! ### True `d`-D Anchor Abstraction Axis & 1 AU Invariance -/

/-- Sum of anchor contrast vectors `∑ (c_k - a_k)` defining the abstraction axis. -/
def axisSum (d : Nat) : List (List Rat × List Rat) → List Rat
  | [] => vecZero d
  | (a, c) :: rest => vecAdd (vecSub c a) (axisSum d rest)

theorem vecSub_shift_cancel :
    ∀ a b c : List Rat, a.length = c.length → b.length = c.length →
      vecSub (vecAdd a c) (vecAdd b c) = vecSub a b
  | [], [], [], _, _ => rfl
  | [], _ :: _, _, ha, hb => by simp only [List.length_nil, List.length_cons] at ha hb; omega
  | _ :: _, [], _, ha, hb => by simp only [List.length_nil, List.length_cons] at ha hb; omega
  | _ :: _, _ :: _, [], ha, _ => by simp only [List.length_nil, List.length_cons] at ha; omega
  | x :: xs, y :: ys, z :: zs, ha, hb => by
    simp only [List.length_cons, Nat.succ.injEq] at ha hb
    simp only [vecAdd, vecSub, vecSub_shift_cancel xs ys zs ha hb]
    have h : (x + z) - (y + z) = x - y := by grind
    rw [h]

/-- Shifting all anchor pairs by any anisotropy bias vector `shift ∈ ℚ^d`
    leaves the abstraction axis sum strictly unchanged! -/
theorem axisSum_shift_invariant (d : Nat) (shift : List Rat) (hsh : shift.length = d) :
    ∀ pairs : List (List Rat × List Rat),
      (∀ p ∈ pairs, p.1.length = d ∧ p.2.length = d) →
      axisSum d (pairs.map (fun p => (vecAdd p.1 shift, vecAdd p.2 shift))) = axisSum d pairs
  | [], _ => rfl
  | (a, c) :: rest, h => by
    have hac := h (a, c) List.mem_cons_self
    have ih := axisSum_shift_invariant d shift hsh rest
      (fun p hp => h p (List.mem_cons_of_mem (a, c) hp))
    simp only [List.map_cons, axisSum, ih]
    rw [vecSub_shift_cancel c a shift (Eq.trans hac.2 hsh.symm) (Eq.trans hac.1 hsh.symm)]

/-- `d`-dimensional 1 AU relative abstraction depth along axis `u`. -/
def depthAUVec (x p u : List Rat) (au : Rat) : Rat :=
  (dot x u - dot p u) / au

/-- Shifting both embeddings `x, p` by any common vector `c ∈ ℚ^d` preserves 1 AU depth. -/
theorem depthAUVec_shift_invariant (x p c u : List Rat) (au : Rat)
    (hx : x.length = c.length) (hp : p.length = c.length) :
    depthAUVec (vecAdd x c) (vecAdd p c) u au = depthAUVec x p u au := by
  simp only [depthAUVec, dot_add_left x c u hx, dot_add_left p c u hp]
  have h : (dot x u + dot c u) - (dot p u + dot c u) = dot x u - dot p u := by grind
  rw [h]

/-- Scaling embeddings `x, p` and unit scale `au` by `α ≠ 0` preserves 1 AU depth. -/
theorem depthAUVec_scale_invariant (x p u : List Rat) (alpha au : Rat) (hα : alpha ≠ 0) :
    depthAUVec (vecScale alpha x) (vecScale alpha p) u (alpha * au) = depthAUVec x p u au := by
  simp only [depthAUVec, dot_scale_left]
  exact au_scale_invariance (dot x u) (dot p u) alpha au hα

/-- Simultaneously scaling `x, p, u` by `α ≠ 0` (and `au` by `α²`) preserves 1 AU depth. -/
theorem depthAUVec_scale_with_axis_invariant (x p u : List Rat) (alpha au : Rat) (hα : alpha ≠ 0) :
    depthAUVec (vecScale alpha x) (vecScale alpha p) (vecScale alpha u) (alpha * (alpha * au)) =
      depthAUVec x p u au := by
  have hα2 : alpha * alpha ≠ 0 := fun h0 =>
    match Rat.mul_eq_zero.mp h0 with
    | Or.inl h => hα h
    | Or.inr h => hα h
  have hnum : dot (vecScale alpha x) (vecScale alpha u) -
      dot (vecScale alpha p) (vecScale alpha u) =
      (alpha * alpha) * dot x u - (alpha * alpha) * dot p u := by
    rw [dot_scale_left, dot_scale_right, dot_scale_left, dot_scale_right]
    grind
  simp only [depthAUVec]
  rw [hnum]
  have hden : alpha * (alpha * au) = (alpha * alpha) * au := by grind
  rw [hden]
  exact au_scale_invariance (dot x u) (dot p u) (alpha * alpha) au hα2

theorem depthAUVec_self_zero (p u : List Rat) (au : Rat) :
    depthAUVec p p u au = 0 :=
  au_self_zero (dot p u) au

theorem depthAUVec_cocycle (x y z u : List Rat) (au : Rat) :
    depthAUVec x y u au + depthAUVec y z u au = depthAUVec x z u au :=
  au_cocycle (dot x u) (dot y u) (dot z u) au

/-! ### General `n`-Vector Mean-Centering Zero-Sum Theorem -/

private theorem vecAdd_comm : ∀ u v : List Rat, vecAdd u v = vecAdd v u
  | [], [] => rfl
  | [], _ :: _ => rfl
  | _ :: _, [] => rfl
  | x :: xs, y :: ys => by
    simp only [vecAdd, vecAdd_comm xs ys]
    have h : x + y = y + x := by grind
    rw [h]

private theorem vecAdd_assoc :
    ∀ u v w : List Rat, vecAdd (vecAdd u v) w = vecAdd u (vecAdd v w)
  | [], _, _ => rfl
  | _ :: _, [], _ => rfl
  | _ :: _, _ :: _, [] => rfl
  | x :: xs, y :: ys, z :: zs => by
    simp only [vecAdd, vecAdd_assoc xs ys zs]
    have h : (x + y) + z = x + (y + z) := by grind
    rw [h]

private theorem vecSum_map_sub (d : Nat) (m : List Rat) (hm : m.length = d) :
    ∀ vs : List (List Rat), (∀ v ∈ vs, v.length = d) →
      vecSum d (vs.map (fun v => vecSub v m)) = vecSub (vecSum d vs) (vecScale (vs.length : Rat) m)
  | [], _ => by
    have hsub0 : ∀ k : Nat, vecSub (vecZero k) (vecZero k) = vecZero k := by
      intro k; induction k with
      | zero => rfl
      | succ k ih =>
        change (0 - 0 : Rat) :: vecSub (vecZero k) (vecZero k) = 0 :: vecZero k
        rw [ih]; grind
    have hscale0 : ∀ w : List Rat, vecScale (0 : Rat) w = vecZero w.length := by
      intro w; induction w with
      | nil => rfl
      | cons x xs ih =>
        change (0 * x) :: vecScale 0 xs = 0 :: vecZero xs.length
        rw [ih]; grind
    simp only [List.map_nil, List.length_nil, vecSum]
    change vecZero d = vecSub (vecZero d) (vecScale (0 : Rat) m)
    rw [hscale0 m, hm, hsub0 d]
  | v :: vs, h => by
    have hv : v.length = d := h v List.mem_cons_self
    have ih := vecSum_map_sub d m hm vs (fun w hw => h w (List.mem_cons_of_mem v hw))
    have hsum_len : (vecSum d vs).length = d :=
      vecSum_length d vs (fun w hw => h w (List.mem_cons_of_mem v hw))
    simp only [List.map_cons, List.length_cons, vecSum, ih]
    have hcast : ((vs.length + 1 : Nat) : Rat) = (vs.length : Rat) + 1 := by
      change (((vs.length + 1 : Nat) : Int) : Rat) = (((vs.length : Nat) : Int) : Rat) + 1
      have : ((vs.length + 1 : Nat) : Int) = (vs.length : Int) + 1 := by grind
      rw [this, Rat.intCast_add, Rat.intCast_one]
    have hstep : ∀ (a b c : List Rat) (n : Rat),
        a.length = c.length → b.length = c.length →
        vecAdd (vecSub a c) (vecSub b (vecScale n c)) =
          vecSub (vecAdd a b) (vecScale (n + 1) c) := by
      intro a b c n ha hb
      induction a generalizing b c with
      | nil =>
        cases b with
        | nil =>
          cases c with
          | nil => rfl
          | cons _ _ => simp at ha
        | cons _ _ => simp [← ha] at hb
      | cons x xs ihs =>
        cases b with
        | nil =>
          cases c with
          | nil => simp at ha
          | cons _ _ => simp at hb
        | cons y ys =>
          cases c with
          | nil => simp at ha
          | cons z zs =>
            simp only [List.length_cons, Nat.succ.injEq] at ha hb
            simp only [vecAdd, vecSub, vecScale, ihs ys zs ha hb]
            have : (x - z) + (y - n * z) = (x + y) - (n + 1) * z := by grind
            rw [this]
    rw [hcast]
    exact hstep v (vecSum d vs) m (vs.length : Rat)
      (Eq.trans hv hm.symm) (Eq.trans hsum_len hm.symm)

/-- Subtracting the centroid from any non-empty collection of `d`-D vectors yields
    an exact zero sum vector `0 ∈ ℚ^d`. -/
theorem vecSum_sub_mean_zero (d : Nat) (vs : List (List Rat))
    (hne : 0 < vs.length) (hdim : ∀ v ∈ vs, v.length = d) :
    let mean := vecScale (1 / (vs.length : Rat)) (vecSum d vs)
    vecSum d (vs.map (fun v => vecSub v mean)) = vecZero d := by
  dsimp only
  have hsum_len : (vecSum d vs).length = d := vecSum_length d vs hdim
  have hmean_len : (vecScale (1 / (vs.length : Rat)) (vecSum d vs)).length = d := by
    rw [vecScale_length, hsum_len]
  rw [vecSum_map_sub d _ hmean_len vs hdim]
  have hn_pos : (0 : Rat) < (vs.length : Rat) := nat_cast_rat_pos hne
  have hn_ne : (vs.length : Rat) ≠ 0 := (Rat.lt_iff_le_and_ne.mp hn_pos).2.symm
  have hscale_comp : ∀ (a b : Rat) (w : List Rat),
      vecScale a (vecScale b w) = vecScale (a * b) w := by
    intro a b w; induction w with
    | nil => rfl
    | cons x xs ih => simp only [vecScale, ih]; grind
  have hscale_one : ∀ w : List Rat, vecScale 1 w = w := by
    intro w; induction w with
    | nil => rfl
    | cons x xs ih => simp only [vecScale, ih]; grind
  have hsub_self : ∀ w : List Rat, vecSub w w = vecZero w.length := by
    intro w; induction w with
    | nil => rfl
    | cons x xs ih =>
      simp only [vecSub, List.length_cons, vecZero, List.replicate_succ, ih]
      grind
  have hcancel : (vs.length : Rat) * (1 / (vs.length : Rat)) = 1 := by
    rw [Rat.mul_comm]
    exact div_mul_cancel_r 1 _ hn_ne
  rw [hscale_comp, hcancel, hscale_one, hsub_self, hsum_len]

/-! ### Silhouette Coefficient Bounds -/

/-- Silhouette score `s(i) = (b - a) / max(a, b)` (defined to `0` when `a = b = 0`). -/
def silhouette (a b : Rat) : Rat :=
  if ratMax a b = 0 then 0 else (b - a) / ratMax a b

theorem silhouette_bounds (a b : Rat) (ha : 0 ≤ a) (hb : 0 ≤ b) :
    -1 ≤ silhouette a b ∧ silhouette a b ≤ 1 := by
  unfold silhouette
  by_cases hz : ratMax a b = 0
  · rw [ite_eq_left_iff.mpr (fun hn => absurd hz hn)]
    exact ⟨by decide, zero_le_one_r⟩
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp hz)]
    have hm_nn : 0 ≤ ratMax a b := Rat.le_trans ha (le_ratMax_left a b)
    have hm_pos : 0 < ratMax a b :=
      Rat.lt_iff_le_and_ne.mpr ⟨hm_nn, fun h => hz h.symm⟩
    have hlo : -ratMax a b ≤ b - a := by
      have ha_le : a ≤ ratMax a b := le_ratMax_left a b
      have hneg : -ratMax a b ≤ -a := Rat.neg_le_neg ha_le
      have hstep : -a ≤ b - a := by
        have h1 := add_le_add_left_r (c := -a) hb
        have hl : -a + 0 = -a := by grind
        have hr : -a + b = b - a := by grind
        rwa [hl, hr] at h1
      exact Rat.le_trans hneg hstep
    have hhi : b - a ≤ ratMax a b :=
      Rat.le_trans (sub_le_self_r ha) (le_ratMax_right a b)
    exact ⟨neg_one_le_div_r hlo hm_pos, div_le_one_r hhi hm_pos⟩

theorem silhouette_pos_of_lt (a b : Rat) (ha : 0 ≤ a) (hlt : a < b) :
    0 < silhouette a b := by
  have hb : 0 < b := lt_of_le_of_lt_r ha hlt
  have hmax : ratMax a b = b := ratMax_eq_right (Rat.le_of_lt hlt)
  have hne : b ≠ 0 := (Rat.lt_iff_le_and_ne.mp hb).2.symm
  unfold silhouette
  rw [hmax, ite_eq_right_iff.mpr (fun hp => absurd hp hne)]
  exact div_pos_r (sub_pos_of_lt hlt) hb

/-! ### 4-Class Logit Prior Mean-Centering -/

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

/-- Centered 4-class logits always sum to exact zero. -/
theorem center4_sum_zero (z : Rat × Rat × Rat × Rat) :
    let c := center4 z
    c.1 + c.2.1 + c.2.2.1 + c.2.2.2 = 0 := by
  rcases z with ⟨a, b, d, e⟩
  simp only [center4, mean4, Rat.div_def]
  grind

/-- Mean-centering is idempotent: centering twice equals centering once. -/
theorem center4_idempotent (z : Rat × Rat × Rat × Rat) :
    center4 (center4 z) = center4 z := by
  rcases z with ⟨a, b, d, e⟩
  simp only [center4, mean4, Rat.div_def]
  grind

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
