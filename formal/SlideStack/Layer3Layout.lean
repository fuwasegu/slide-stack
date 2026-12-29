import SlideStack.RatOrder

/-!
# Layer 3 Spatial Solver & Typography Invariants Formal Proofs

Pure Lean 4 (NO Mathlib) exact rational (`Rat`) proofs of the hard guarantees in
`mcp/slide_logic/layer3_schema.py` and `mcp/slide_logic/layer3_solver.py`:
  1. Typography clamping (`clampBodyFontPx` -> `[6.6pt, 9.0pt]`, idempotency).
  2. 2D Rectangle algebra: containment preorder, disjointness, exact zero
     intersection area, `clampRect` canvas containment & idempotency.
  3. 1D Strip partition with strict gutter separation (`layoutStrip1D`).
  4. 2D Tile Matrix (`colspan`/`rowspan` merged cells + header + gutters):
     header-body disjointness, distinct header disjointness, merged cell
     disjointness (`rectIntersectionArea = 0`), bounding-box containment, and
     isolation of embedded child ASTs inside padded cells.
  5. Recursive Compositional Slide AST (`LayoutTree`: `leaf`, `pad`, `splitH`,
     `splitV`): structural induction proving ALL leaf rects are contained inside
     the root box AND pairwise disjoint with zero intersection area (and inside
     `1280 × 720` when rooted at `clampRect`).
  6. Water-filling allocation, proportional scaling, Shrink-to-Fit tightness &
     total height non-overflow, and occupancy clamping `[0, 1]`.
-/

namespace SlideStack.Layer3Layout

open SlideStack.RatOrder

theorem ratMin_le_left (a b : Rat) : ratMin a b ≤ a := RatOrder.ratMin_le_left a b
theorem ratMin_le_right (a b : Rat) : ratMin a b ≤ b := RatOrder.ratMin_le_right a b
theorem le_ratMax_left (a b : Rat) : a ≤ ratMax a b := RatOrder.le_ratMax_left a b
theorem le_ratMax_right (a b : Rat) : b ≤ ratMax a b := RatOrder.le_ratMax_right a b
theorem ratMax_le (a b c : Rat) (ha : a ≤ c) (hb : b ≤ c) : ratMax a b ≤ c :=
  RatOrder.ratMax_le a b c ha hb

/-! ### Typography Clamping -/

/-- `clamp_body_font_px`: clamps body font size to `[8.8, 12.0]` px (`[44/5, 12]`). -/
def clampBodyFontPx (px : Rat) : Rat :=
  ratMax (Rat.divInt 44 5) (ratMin 12 px)

theorem clamp_body_font_pt_bounds (px : Rat) :
    Rat.divInt 33 5 ≤ clampBodyFontPx px * Rat.divInt 3 4 ∧
      clampBodyFontPx px * Rat.divInt 3 4 ≤ 9 := by
  have hlo : Rat.divInt 44 5 ≤ clampBodyFontPx px := le_ratMax_left _ _
  have hhi : clampBodyFontPx px ≤ 12 :=
    ratMax_le _ _ _ (by decide) (ratMin_le_left _ _)
  have hpt_lo : Rat.divInt 44 5 * Rat.divInt 3 4 ≤ clampBodyFontPx px * Rat.divInt 3 4 :=
    mul_le_mul_nonneg_right (by decide) hlo
  have hpt_hi : clampBodyFontPx px * Rat.divInt 3 4 ≤ 12 * Rat.divInt 3 4 :=
    mul_le_mul_nonneg_right (by decide) hhi
  have heq_lo : Rat.divInt 44 5 * Rat.divInt 3 4 = Rat.divInt 33 5 := by
    simp only [Rat.divInt_eq_div, Rat.div_def]; grind
  have heq_hi : (12 : Rat) * Rat.divInt 3 4 = 9 := by
    simp only [Rat.divInt_eq_div, Rat.div_def]; grind
  rw [heq_lo] at hpt_lo
  rw [heq_hi] at hpt_hi
  exact ⟨hpt_lo, hpt_hi⟩

theorem clamp_body_font_idempotent (px : Rat) :
    clampBodyFontPx (clampBodyFontPx px) = clampBodyFontPx px := by
  have hlo : Rat.divInt 44 5 ≤ clampBodyFontPx px := le_ratMax_left _ _
  have hhi : clampBodyFontPx px ≤ 12 :=
    ratMax_le _ _ _ (by decide) (ratMin_le_left _ _)
  change ratMax (Rat.divInt 44 5) (ratMin 12 (clampBodyFontPx px)) = clampBodyFontPx px
  rw [ratMin_eq_right hhi, ratMax_eq_right hlo]

/-! ### 2D Rectangle Algebra & Canvas Clamping -/

/-- Canvas bounds matching `CANVAS_W = 1280`, `CANVAS_H = 720`. -/
def canvasW : Rat := 1280
def canvasH : Rat := 720

structure Rect where
  x : Rat
  y : Rat
  w : Rat
  h : Rat

def canvasRect : Rect := { x := 0, y := 0, w := canvasW, h := canvasH }

def Rect.valid (r : Rect) : Prop := 0 ≤ r.w ∧ 0 ≤ r.h

def Rect.contains (outer inner : Rect) : Prop :=
  outer.x ≤ inner.x ∧
  outer.y ≤ inner.y ∧
  inner.x + inner.w ≤ outer.x + outer.w ∧
  inner.y + inner.h ≤ outer.y + outer.h

def Rect.disjoint (a b : Rect) : Prop :=
  a.x + a.w ≤ b.x ∨ b.x + b.w ≤ a.x ∨ a.y + a.h ≤ b.y ∨ b.y + b.h ≤ a.y

def rectOverlapX (a b : Rect) : Rat :=
  ratMax 0 (ratMin (a.x + a.w) (b.x + b.w) - ratMax a.x b.x)

def rectOverlapY (a b : Rect) : Rat :=
  ratMax 0 (ratMin (a.y + a.h) (b.y + b.h) - ratMax a.y b.y)

def rectIntersectionArea (a b : Rect) : Rat :=
  rectOverlapX a b * rectOverlapY a b

theorem contains_refl (r : Rect) : r.contains r :=
  ⟨Rat.le_refl, Rat.le_refl, Rat.le_refl, Rat.le_refl⟩

theorem contains_trans {a b c : Rect} (hab : a.contains b) (hbc : b.contains c) :
    a.contains c :=
  ⟨Rat.le_trans hab.1 hbc.1,
   Rat.le_trans hab.2.1 hbc.2.1,
   Rat.le_trans hbc.2.2.1 hab.2.2.1,
   Rat.le_trans hbc.2.2.2 hab.2.2.2⟩

theorem disjoint_symm {a b : Rect} (h : a.disjoint b) : b.disjoint a := by
  rcases h with h1 | h2 | h3 | h4
  · exact Or.inr (Or.inl h1)
  · exact Or.inl h2
  · exact Or.inr (Or.inr (Or.inr h3))
  · exact Or.inr (Or.inr (Or.inl h4))

/-- Modularity lemma: shrinking disjoint container boxes preserves disjointness. -/
theorem disjoint_of_contained {a b a' b' : Rect}
    (hd : a.disjoint b) (ha : a.contains a') (hb : b.contains b') :
    a'.disjoint b' := by
  rcases hd with h | h | h | h
  · exact Or.inl (Rat.le_trans ha.2.2.1 (Rat.le_trans h hb.1))
  · exact Or.inr (Or.inl (Rat.le_trans hb.2.2.1 (Rat.le_trans h ha.1)))
  · exact Or.inr (Or.inr (Or.inl (Rat.le_trans ha.2.2.2 (Rat.le_trans h hb.2.1))))
  · exact Or.inr (Or.inr (Or.inr (Rat.le_trans hb.2.2.2 (Rat.le_trans h ha.2.1))))

theorem intersection_area_nonneg (a b : Rect) : 0 ≤ rectIntersectionArea a b :=
  Rat.mul_nonneg (le_ratMax_left 0 _) (le_ratMax_left 0 _)

theorem intersection_area_symm (a b : Rect) :
    rectIntersectionArea a b = rectIntersectionArea b a := by
  unfold rectIntersectionArea rectOverlapX rectOverlapY
  rw [ratMin_comm (a.x + a.w), ratMax_comm a.x,
      ratMin_comm (a.y + a.h), ratMax_comm a.y]

private theorem overlap_zero_of_sep {x1 w1 x2 w2 : Rat} (h : x1 + w1 ≤ x2) :
    ratMax 0 (ratMin (x1 + w1) (x2 + w2) - ratMax x1 x2) = 0 := by
  have hle : ratMin (x1 + w1) (x2 + w2) ≤ ratMax x1 x2 :=
    Rat.le_trans (ratMin_le_left _ _) (Rat.le_trans h (le_ratMax_right _ _))
  have hdiff : ratMin (x1 + w1) (x2 + w2) - ratMax x1 x2 ≤ 0 := by
    have h1 := sub_le_sub_right_r (c := ratMax x1 x2) hle
    have hz : ratMax x1 x2 - ratMax x1 x2 = 0 := by grind
    rwa [hz] at h1
  exact ratMax_eq_left hdiff

/-- Disjoint rectangles have exact zero intersection area. -/
theorem intersection_area_zero_of_disjoint {a b : Rect} (h : a.disjoint b) :
    rectIntersectionArea a b = 0 := by
  unfold rectIntersectionArea rectOverlapX rectOverlapY
  rcases h with h1 | h2 | h3 | h4
  · rw [overlap_zero_of_sep h1, Rat.zero_mul]
  · rw [ratMin_comm (a.x + a.w), ratMax_comm a.x, overlap_zero_of_sep h2, Rat.zero_mul]
  · rw [overlap_zero_of_sep h3, Rat.mul_zero]
  · rw [ratMin_comm (a.y + a.h), ratMax_comm a.y, overlap_zero_of_sep h4, Rat.mul_zero]

def clampRect (r : Rect) : Rect :=
  let x' := ratMax 0 (ratMin (canvasW - 1) r.x)
  let y' := ratMax 0 (ratMin (canvasH - 1) r.y)
  let w' := ratMax 1 (ratMin (canvasW - x') r.w)
  let h' := ratMax 1 (ratMin (canvasH - y') r.h)
  { x := x', y := y', w := w', h := h' }

private theorem one_le_sub_of_le_sub_one {a c : Rat} (h : a ≤ c - 1) : 1 ≤ c - a := by
  have h1 := Rat.add_le_add_right (c := -a).mpr h
  have h2 := Rat.add_le_add_right (c := 1).mpr h1
  have hl : (a + -a) + 1 = 1 := by grind
  have hr : ((c - 1) + -a) + 1 = c - a := by grind
  rwa [hl, hr] at h2

theorem clamp_rect_inside_canvas (r : Rect) :
    let c := clampRect r
    0 ≤ c.x ∧ 0 ≤ c.y ∧ 1 ≤ c.w ∧ 1 ≤ c.h ∧
      c.x + c.w ≤ canvasW ∧ c.y + c.h ≤ canvasH := by
  dsimp only [clampRect]
  have hx0 : 0 ≤ ratMax 0 (ratMin (canvasW - 1) r.x) := le_ratMax_left _ _
  have hx1 : ratMax 0 (ratMin (canvasW - 1) r.x) ≤ canvasW - 1 :=
    ratMax_le _ _ _ (by unfold canvasW; grind) (ratMin_le_left _ _)
  have hy0 : 0 ≤ ratMax 0 (ratMin (canvasH - 1) r.y) := le_ratMax_left _ _
  have hy1 : ratMax 0 (ratMin (canvasH - 1) r.y) ≤ canvasH - 1 :=
    ratMax_le _ _ _ (by unfold canvasH; grind) (ratMin_le_left _ _)
  have hw1 : 1 ≤ ratMax 1 (ratMin (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) r.w) :=
    le_ratMax_left _ _
  have hw2 : ratMax 1 (ratMin (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) r.w) ≤
      canvasW - ratMax 0 (ratMin (canvasW - 1) r.x) :=
    ratMax_le _ _ _ (one_le_sub_of_le_sub_one hx1) (ratMin_le_left _ _)
  have hh1 : 1 ≤ ratMax 1 (ratMin (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) r.h) :=
    le_ratMax_left _ _
  have hh2 : ratMax 1 (ratMin (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) r.h) ≤
      canvasH - ratMax 0 (ratMin (canvasH - 1) r.y) :=
    ratMax_le _ _ _ (one_le_sub_of_le_sub_one hy1) (ratMin_le_left _ _)
  refine ⟨hx0, hy0, hw1, hh1, ?_, ?_⟩
  · have hsum := Rat.add_le_add_right (c := ratMax 0 (ratMin (canvasW - 1) r.x)).mpr hw2
    have hr : (canvasW - ratMax 0 (ratMin (canvasW - 1) r.x)) +
        ratMax 0 (ratMin (canvasW - 1) r.x) = canvasW := by grind
    rw [hr, Rat.add_comm] at hsum
    exact hsum
  · have hsum := Rat.add_le_add_right (c := ratMax 0 (ratMin (canvasH - 1) r.y)).mpr hh2
    have hr : (canvasH - ratMax 0 (ratMin (canvasH - 1) r.y)) +
        ratMax 0 (ratMin (canvasH - 1) r.y) = canvasH := by grind
    rw [hr, Rat.add_comm] at hsum
    exact hsum

theorem clamp_rect_valid (r : Rect) : (clampRect r).valid := by
  have h := clamp_rect_inside_canvas r
  exact ⟨Rat.le_trans zero_le_one_r h.2.2.1, Rat.le_trans zero_le_one_r h.2.2.2.1⟩

theorem clamp_rect_in_canvasRect (r : Rect) : canvasRect.contains (clampRect r) := by
  have h := clamp_rect_inside_canvas r
  refine ⟨h.1, h.2.1, ?_, ?_⟩
  · change (clampRect r).x + (clampRect r).w ≤ 0 + canvasW
    rw [Rat.zero_add]; exact h.2.2.2.2.1
  · change (clampRect r).y + (clampRect r).h ≤ 0 + canvasH
    rw [Rat.zero_add]; exact h.2.2.2.2.2

theorem clamp_rect_idempotent (r : Rect) : clampRect (clampRect r) = clampRect r := by
  have h := clamp_rect_inside_canvas r
  let c := clampRect r
  have hx_le : c.x ≤ canvasW - 1 := by
    have hsum := Rat.add_le_add_right (c := c.w).mpr (Rat.le_refl (a := c.x))
    have h1 : c.x + 1 ≤ c.x + c.w := add_le_add_left_r h.2.2.1
    have h2 : c.x + 1 ≤ canvasW := Rat.le_trans h1 h.2.2.2.2.1
    have h3 := Rat.add_le_add_right (c := -1).mpr h2
    have hl : (c.x + 1) + -1 = c.x := by grind
    have hr : canvasW + -1 = canvasW - 1 := by grind
    rwa [hl, hr] at h3
  have hy_le : c.y ≤ canvasH - 1 := by
    have h1 : c.y + 1 ≤ c.y + c.h := add_le_add_left_r h.2.2.2.1
    have h2 : c.y + 1 ≤ canvasH := Rat.le_trans h1 h.2.2.2.2.2
    have h3 := Rat.add_le_add_right (c := -1).mpr h2
    have hl : (c.y + 1) + -1 = c.y := by grind
    have hr : canvasH + -1 = canvasH - 1 := by grind
    rwa [hl, hr] at h3
  have hw_le : c.w ≤ canvasW - c.x := by
    have h1 := Rat.add_le_add_right (c := -c.x).mpr h.2.2.2.2.1
    have hl : (c.x + c.w) + -c.x = c.w := by grind
    have hr : canvasW + -c.x = canvasW - c.x := by grind
    rwa [hl, hr] at h1
  have hh_le : c.h ≤ canvasH - c.y := by
    have h1 := Rat.add_le_add_right (c := -c.y).mpr h.2.2.2.2.2
    have hl : (c.y + c.h) + -c.y = c.h := by grind
    have hr : canvasH + -c.y = canvasH - c.y := by grind
    rwa [hl, hr] at h1
  change ({ x := ratMax 0 (ratMin (canvasW - 1) c.x),
            y := ratMax 0 (ratMin (canvasH - 1) c.y),
            w := ratMax 1 (ratMin (canvasW - ratMax 0 (ratMin (canvasW - 1) c.x)) c.w),
            h := ratMax 1 (ratMin (canvasH - ratMax 0 (ratMin (canvasH - 1) c.y)) c.h) } : Rect) = c
  rw [ratMin_eq_right hx_le, ratMax_eq_right h.1,
      ratMin_eq_right hy_le, ratMax_eq_right h.2.1,
      ratMin_eq_right hw_le, ratMax_eq_right h.2.2.1,
      ratMin_eq_right hh_le, ratMax_eq_right h.2.2.2.1]

/-! ### 1D Strip Partition & Gutter Separation -/

/-- Exact total span of a strip of segments separated by `gap`. -/
def stripSpan (gap : Rat) : List Rat → Rat
  | [] => 0
  | [s] => s
  | s :: t :: ts => s + gap + stripSpan gap (t :: ts)

/-- Places segments sequentially starting at `cursor` with constant gutter `gap`. -/
def layoutStrip1D (cursor gap : Rat) : List Rat → List (Rat × Rat)
  | [] => []
  | s :: ss => (cursor, s) :: layoutStrip1D (cursor + s + gap) gap ss

theorem stripSpan_nonneg (gap : Rat) (hg : 0 ≤ gap) :
    ∀ sizes : List Rat, (∀ s ∈ sizes, 0 ≤ s) → 0 ≤ stripSpan gap sizes
  | [], _ => Rat.le_refl
  | [s], h => h s List.mem_cons_self
  | s :: t :: ts, h => by
    have hs : 0 ≤ s := h s List.mem_cons_self
    have hrest : 0 ≤ stripSpan gap (t :: ts) :=
      stripSpan_nonneg gap hg (t :: ts) (fun x hx => h x (List.mem_cons_of_mem s hx))
    exact add_nonneg_r (add_nonneg_r hs hg) hrest

theorem layoutStrip1D_ge_cursor (cursor gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat), (∀ s ∈ sizes, 0 ≤ s) →
      ∀ seg ∈ layoutStrip1D cursor gap sizes, cursor ≤ seg.1
  | [], _, _, hmem => nomatch hmem
  | s :: ss, h, seg, hmem => by
    have hs : 0 ≤ s := h s List.mem_cons_self
    cases hmem with
    | head => exact Rat.le_refl
    | tail _ htail =>
      have hge := layoutStrip1D_ge_cursor (cursor + s + gap) gap hg ss
        (fun x hx => h x (List.mem_cons_of_mem s hx)) seg htail
      have hc : cursor ≤ cursor + s + gap :=
        Rat.le_trans (le_add_of_nonneg hs) (le_add_of_nonneg hg)
      exact Rat.le_trans hc hge

/-- Every placed segment stays strictly within `[cursor, cursor + stripSpan gap sizes]`. -/
theorem layoutStrip1D_bounds (cursor gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat), (∀ s ∈ sizes, 0 ≤ s) →
      ∀ seg ∈ layoutStrip1D cursor gap sizes,
        cursor ≤ seg.1 ∧ 0 ≤ seg.2 ∧ seg.1 + seg.2 ≤ cursor + stripSpan gap sizes
  | [], _, _, hmem => nomatch hmem
  | [s], h, seg, hmem => by
    have hs : 0 ≤ s := h s List.mem_cons_self
    cases hmem with
    | head => exact ⟨Rat.le_refl, hs, Rat.le_refl⟩
    | tail _ htail => nomatch htail
  | s :: t :: ts, h, seg, hmem => by
    have hs : 0 ≤ s := h s List.mem_cons_self
    have hrest_nn : 0 ≤ stripSpan gap (t :: ts) :=
      stripSpan_nonneg gap hg (t :: ts) (fun x hx => h x (List.mem_cons_of_mem s hx))
    cases hmem with
    | head =>
      refine ⟨Rat.le_refl, hs, ?_⟩
      simp only [stripSpan]
      have hgap_rest : 0 ≤ gap + stripSpan gap (t :: ts) := add_nonneg_r hg hrest_nn
      have h1 := le_add_of_nonneg (a := cursor + s) hgap_rest
      have heq : (cursor + s) + (gap + stripSpan gap (t :: ts)) =
          cursor + (s + gap + stripSpan gap (t :: ts)) := by grind
      rwa [heq] at h1
    | tail _ htail =>
      have ih := layoutStrip1D_bounds (cursor + s + gap) gap hg (t :: ts)
        (fun x hx => h x (List.mem_cons_of_mem s hx)) seg htail
      have hc : cursor ≤ cursor + s + gap :=
        Rat.le_trans (le_add_of_nonneg hs) (le_add_of_nonneg hg)
      refine ⟨Rat.le_trans hc ih.1, ih.2.1, ?_⟩
      simp only [stripSpan]
      have heq : (cursor + s + gap) + stripSpan gap (t :: ts) =
          cursor + (s + gap + stripSpan gap (t :: ts)) := by grind
      exact Eq.subst (motive := fun x => seg.1 + seg.2 ≤ x) heq ih.2.2

/-- Strict pairwise gutter separation between all segments placed by `layoutStrip1D`. -/
theorem layoutStrip1D_pairwise_separated (cursor gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat), (∀ s ∈ sizes, 0 ≤ s) →
      List.Pairwise (fun a b : Rat × Rat => a.1 + a.2 + gap ≤ b.1)
        (layoutStrip1D cursor gap sizes)
  | [], _ => List.Pairwise.nil
  | s :: ss, h => by
    refine List.Pairwise.cons ?_ ?_
    · intro b hb
      exact layoutStrip1D_ge_cursor (cursor + s + gap) gap hg ss
        (fun x hx => h x (List.mem_cons_of_mem s hx)) b hb
    · exact layoutStrip1D_pairwise_separated (cursor + s + gap) gap hg ss
        (fun x hx => h x (List.mem_cons_of_mem s hx))

/-! ### 2D Tile Matrix (`colspan`/`rowspan` + Header + Gutters) Formal Verification -/

/-- Starting offset of track index `i` in a 1D grid of track sizes with constant `gap`. -/
def prefixOffset (sizes : List Rat) (gap : Rat) : Nat → Rat
  | 0 => 0
  | i + 1 =>
    match sizes with
    | [] => 0
    | s :: ss => s + gap + prefixOffset ss gap i

/-- Total extent of `span` consecutive tracks starting at index `i` (including internal gaps). -/
def spanExtent (sizes : List Rat) (gap : Rat) (i span : Nat) : Rat :=
  match i, sizes, span with
  | _, [], _ => 0
  | _, _, 0 => 0
  | 0, s :: _, 1 => s
  | 0, s :: ss, k + 2 => s + gap + spanExtent ss gap 0 (k + 1)
  | j + 1, _ :: ss, span => spanExtent ss gap j span

private theorem spanExtent_succ_cons (s : Rat) (ss : List Rat) (gap : Rat) (i span : Nat) :
    spanExtent (s :: ss) gap (i + 1) span = spanExtent ss gap i span := by
  cases ss with
  | nil =>
    cases span with
    | zero => rfl
    | succ k => cases k <;> rfl
  | cons t ts =>
    cases span with
    | zero => rfl
    | succ k => cases k <;> rfl

theorem prefixOffset_nonneg (gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat) (i : Nat), (∀ s ∈ sizes, 0 ≤ s) → 0 ≤ prefixOffset sizes gap i
  | _, 0, _ => by simp only [prefixOffset]; exact Rat.le_refl
  | [], _ + 1, _ => by simp only [prefixOffset]; exact Rat.le_refl
  | s :: ss, i + 1, h => by
    simp only [prefixOffset]
    exact add_nonneg_r (add_nonneg_r (h s List.mem_cons_self) hg)
      (prefixOffset_nonneg gap hg ss i (fun x hx => h x (List.mem_cons_of_mem s hx)))

theorem spanExtent_nonneg (gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat) (i span : Nat), (∀ s ∈ sizes, 0 ≤ s) → 0 ≤ spanExtent sizes gap i span
  | [], _, _, _ => by simp only [spanExtent]; exact Rat.le_refl
  | _ :: _, _, 0, _ => by simp only [spanExtent]; exact Rat.le_refl
  | s :: _, 0, 1, h => by simp only [spanExtent]; exact h s List.mem_cons_self
  | s :: ss, 0, k + 2, h => by
    simp only [spanExtent]
    exact add_nonneg_r (add_nonneg_r (h s List.mem_cons_self) hg)
      (spanExtent_nonneg gap hg ss 0 (k + 1) (fun x hx => h x (List.mem_cons_of_mem s hx)))
  | s :: ss, j + 1, k + 1, h => by
    simp only [spanExtent]
    exact spanExtent_nonneg gap hg ss j (k + 1) (fun x hx => h x (List.mem_cons_of_mem s hx))

/-- Fundamental 1D grid separation theorem: for any two non-overlapping index spans
    with `i + span ≤ j`, the end of the first plus `gap` never exceeds the start of the second. -/
theorem prefix_plus_span_le_next (gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat) (i span j : Nat),
      (∀ s ∈ sizes, 0 ≤ s) →
      1 ≤ span →
      i + span ≤ j →
      j ≤ sizes.length →
      prefixOffset sizes gap i + spanExtent sizes gap i span + gap ≤
        prefixOffset sizes gap j
  | [], _, _, _, _, hs, hij, hj => by
    simp only [List.length_nil] at hj
    omega
  | s :: ss, 0, 1, 0, _, _, hij, _ => by omega
  | s :: ss, 0, 1, j + 1, h, _, _, _ => by
    simp only [prefixOffset, spanExtent]
    have hnn := prefixOffset_nonneg gap hg ss j (fun x hx => h x (List.mem_cons_of_mem s hx))
    have hl : 0 + s + gap = s + gap := by grind
    rw [hl]
    exact le_add_of_nonneg hnn
  | s :: ss, 0, k + 2, j + 1, h, _, hij, hj => by
    simp only [prefixOffset, spanExtent, List.length_cons] at hj ⊢
    have ih := prefix_plus_span_le_next gap hg ss 0 (k + 1) j
      (fun x hx => h x (List.mem_cons_of_mem s hx))
      (by omega) (by omega) (by omega)
    have h0 : 0 + (s + gap + spanExtent ss gap 0 (k + 1)) + gap =
        s + gap + (prefixOffset ss gap 0 + spanExtent ss gap 0 (k + 1) + gap) := by
      simp only [prefixOffset]; grind
    rw [h0]
    exact add_le_add_left_r ih
  | s :: ss, 0, k + 2, 0, _, _, hij, _ => by omega
  | s :: ss, i + 1, span, j + 1, h, hs, hij, hj => by
    simp only [prefixOffset, List.length_cons] at hj ⊢
    rw [spanExtent_succ_cons]
    have ih := prefix_plus_span_le_next gap hg ss i span j
      (fun x hx => h x (List.mem_cons_of_mem s hx))
      hs (by omega) (by omega)
    have heq : (s + gap + prefixOffset ss gap i) + spanExtent ss gap i span + gap =
        s + gap + (prefixOffset ss gap i + spanExtent ss gap i span + gap) := by grind
    rw [heq]
    exact add_le_add_left_r ih
  | s :: ss, i + 1, span, 0, _, hs, hij, _ => by omega

/-- Any valid index span stays strictly inside `[0, stripSpan gap sizes]`. -/
theorem prefix_plus_span_le_total (gap : Rat) (hg : 0 ≤ gap) :
    ∀ (sizes : List Rat) (i span : Nat),
      (∀ s ∈ sizes, 0 ≤ s) →
      1 ≤ span →
      i + span ≤ sizes.length →
      prefixOffset sizes gap i + spanExtent sizes gap i span ≤ stripSpan gap sizes
  | [], _, _, _, hs, hi => by simp only [List.length_nil] at hi; omega
  | [s], 0, 1, _, _, _ => by
    simp only [prefixOffset, spanExtent, stripSpan]
    grind
  | [s], i, span, _, hs, hi => by
    simp only [List.length_singleton] at hi
    cases i with
    | zero =>
      cases span with
      | zero => omega
      | succ k =>
        cases k with
        | zero => simp only [prefixOffset, spanExtent, stripSpan]; grind
        | succ _ => omega
    | succ _ => omega
  | s :: t :: ts, 0, 1, h, _, _ => by
    simp only [prefixOffset, spanExtent, stripSpan]
    have hrest := stripSpan_nonneg gap hg (t :: ts) (fun x hx => h x (List.mem_cons_of_mem s hx))
    have hl : 0 + s = s := by grind
    rw [hl]
    have h1 := le_add_of_nonneg (a := s) (add_nonneg_r hg hrest)
    have heq : s + (gap + stripSpan gap (t :: ts)) = s + gap + stripSpan gap (t :: ts) := by grind
    rwa [heq] at h1
  | s :: t :: ts, 0, k + 2, h, _, hi => by
    simp only [prefixOffset, spanExtent, stripSpan, List.length_cons] at hi ⊢
    have ih := prefix_plus_span_le_total gap hg (t :: ts) 0 (k + 1)
      (fun x hx => h x (List.mem_cons_of_mem s hx)) (by omega)
      (by simp only [List.length_cons]; omega)
    simp only [prefixOffset] at ih
    have heq : 0 + (s + gap + spanExtent (t :: ts) gap 0 (k + 1)) =
        s + gap + (0 + spanExtent (t :: ts) gap 0 (k + 1)) := by grind
    rw [heq]
    exact add_le_add_left_r ih
  | s :: t :: ts, i + 1, span, h, hs, hi => by
    simp only [prefixOffset, stripSpan, List.length_cons] at hi ⊢
    rw [spanExtent_succ_cons]
    have ih := prefix_plus_span_le_total gap hg (t :: ts) i span
      (fun x hx => h x (List.mem_cons_of_mem s hx)) hs
      (by simp only [List.length_cons]; omega)
    have heq : (s + gap + prefixOffset (t :: ts) gap i) + spanExtent (t :: ts) gap i span =
        s + gap + (prefixOffset (t :: ts) gap i + spanExtent (t :: ts) gap i span) := by grind
    rw [heq]
    exact add_le_add_left_r ih

/-- Deterministic 2D Tile Matrix geometry (zero `add_table` — pure rectangles + gutters). -/
structure MatrixGrid where
  x0 : Rat
  y0 : Rat
  headerH : Rat
  headerGap : Rat
  colGap : Rat
  rowGap : Rat
  colWs : List Rat
  rowHs : List Rat

def MatrixGrid.valid (g : MatrixGrid) : Prop :=
  0 ≤ g.headerH ∧ 0 ≤ g.headerGap ∧ 0 ≤ g.colGap ∧ 0 ≤ g.rowGap ∧
  (∀ w ∈ g.colWs, 0 ≤ w) ∧ (∀ h ∈ g.rowHs, 0 ≤ h)

def MatrixGrid.totalW (g : MatrixGrid) : Rat :=
  stripSpan g.colGap g.colWs

def MatrixGrid.totalH (g : MatrixGrid) : Rat :=
  g.headerH + g.headerGap + stripSpan g.rowGap g.rowHs

def MatrixGrid.boundingBox (g : MatrixGrid) : Rect :=
  { x := g.x0, y := g.y0, w := g.totalW, h := g.totalH }

def MatrixGrid.headerTile (g : MatrixGrid) (c : Nat) : Rect :=
  { x := g.x0 + prefixOffset g.colWs g.colGap c,
    y := g.y0,
    w := spanExtent g.colWs g.colGap c 1,
    h := g.headerH }

def MatrixGrid.cellTile (g : MatrixGrid) (r c rs cs : Nat) : Rect :=
  { x := g.x0 + prefixOffset g.colWs g.colGap c,
    y := g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r,
    w := spanExtent g.colWs g.colGap c cs,
    h := spanExtent g.rowHs g.rowGap r rs }

/-- Every header tile is strictly separated vertically from every body cell tile. -/
theorem matrix_header_body_disjoint (g : MatrixGrid) (hg : g.valid)
    (ch r c rs cs : Nat) :
    (g.headerTile ch).disjoint (g.cellTile r c rs cs) ∧
      rectIntersectionArea (g.headerTile ch) (g.cellTile r c rs cs) = 0 := by
  have hd : (g.headerTile ch).disjoint (g.cellTile r c rs cs) := by
    apply Or.inr; apply Or.inr; apply Or.inl
    simp only [MatrixGrid.headerTile, MatrixGrid.cellTile]
    have hroff := prefixOffset_nonneg g.rowGap hg.2.2.2.1 g.rowHs r hg.2.2.2.2.2
    have hsum : 0 ≤ g.headerGap + prefixOffset g.rowHs g.rowGap r := add_nonneg_r hg.2.1 hroff
    have h1 := le_add_of_nonneg (a := g.y0 + g.headerH) hsum
    have heq : (g.y0 + g.headerH) + (g.headerGap + prefixOffset g.rowHs g.rowGap r) =
        g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r := by grind
    rwa [heq] at h1
  exact ⟨hd, intersection_area_zero_of_disjoint hd⟩

/-- Any two distinct column headers are strictly disjoint horizontally. -/
theorem matrix_distinct_headers_disjoint (g : MatrixGrid) (hg : g.valid)
    (c1 c2 : Nat) (hne : c1 ≠ c2) (hc1 : c1 < g.colWs.length) (hc2 : c2 < g.colWs.length) :
    (g.headerTile c1).disjoint (g.headerTile c2) ∧
      rectIntersectionArea (g.headerTile c1) (g.headerTile c2) = 0 := by
  have hd : (g.headerTile c1).disjoint (g.headerTile c2) := by
    by_cases hlt : c1 < c2
    · apply Or.inl
      simp only [MatrixGrid.headerTile]
      have hsep := prefix_plus_span_le_next g.colGap hg.2.2.1 g.colWs c1 1 c2
        hg.2.2.2.2.1 (by omega) (by omega) (by omega)
      have hdrop : prefixOffset g.colWs g.colGap c1 + spanExtent g.colWs g.colGap c1 1 ≤
          prefixOffset g.colWs g.colGap c2 :=
        Rat.le_trans (le_add_of_nonneg hg.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.x0) hdrop
      have heq : g.x0 + (prefixOffset g.colWs g.colGap c1 + spanExtent g.colWs g.colGap c1 1) =
          (g.x0 + prefixOffset g.colWs g.colGap c1) + spanExtent g.colWs g.colGap c1 1 := by grind
      rwa [heq] at h1
    · have hgt : c2 < c1 := by omega
      apply Or.inr; apply Or.inl
      simp only [MatrixGrid.headerTile]
      have hsep := prefix_plus_span_le_next g.colGap hg.2.2.1 g.colWs c2 1 c1
        hg.2.2.2.2.1 (by omega) (by omega) (by omega)
      have hdrop : prefixOffset g.colWs g.colGap c2 + spanExtent g.colWs g.colGap c2 1 ≤
          prefixOffset g.colWs g.colGap c1 :=
        Rat.le_trans (le_add_of_nonneg hg.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.x0) hdrop
      have heq : g.x0 + (prefixOffset g.colWs g.colGap c2 + spanExtent g.colWs g.colGap c2 1) =
          (g.x0 + prefixOffset g.colWs g.colGap c2) + spanExtent g.colWs g.colGap c2 1 := by grind
      rwa [heq] at h1
  exact ⟨hd, intersection_area_zero_of_disjoint hd⟩

/-- **Master Tile Matrix Non-Overlap Theorem**:
    Any two grid-disjoint merged cells (`colspan`/`rowspan`) produce strictly disjoint
    pixel rectangles with exact zero intersection area! -/
theorem matrix_merged_cells_disjoint (g : MatrixGrid) (hg : g.valid)
    (r1 c1 rs1 cs1 r2 c2 rs2 cs2 : Nat)
    (hrs1 : 1 ≤ rs1) (hcs1 : 1 ≤ cs1) (hrs2 : 1 ≤ rs2) (hcs2 : 1 ≤ cs2)
    (hr1 : r1 + rs1 ≤ g.rowHs.length) (hc1 : c1 + cs1 ≤ g.colWs.length)
    (hr2 : r2 + rs2 ≤ g.rowHs.length) (hc2 : c2 + cs2 ≤ g.colWs.length)
    (hgrid : c1 + cs1 ≤ c2 ∨ c2 + cs2 ≤ c1 ∨ r1 + rs1 ≤ r2 ∨ r2 + rs2 ≤ r1) :
    (g.cellTile r1 c1 rs1 cs1).disjoint (g.cellTile r2 c2 rs2 cs2) ∧
      rectIntersectionArea (g.cellTile r1 c1 rs1 cs1) (g.cellTile r2 c2 rs2 cs2) = 0 := by
  have hd : (g.cellTile r1 c1 rs1 cs1).disjoint (g.cellTile r2 c2 rs2 cs2) := by
    rcases hgrid with h | h | h | h
    · apply Or.inl
      simp only [MatrixGrid.cellTile]
      have hsep := prefix_plus_span_le_next g.colGap hg.2.2.1 g.colWs c1 cs1 c2
        hg.2.2.2.2.1 hcs1 h (by omega)
      have hdrop := Rat.le_trans (le_add_of_nonneg hg.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.x0) hdrop
      have heq : g.x0 + (prefixOffset g.colWs g.colGap c1 + spanExtent g.colWs g.colGap c1 cs1) =
          (g.x0 + prefixOffset g.colWs g.colGap c1) + spanExtent g.colWs g.colGap c1 cs1 := by grind
      rwa [heq] at h1
    · apply Or.inr; apply Or.inl
      simp only [MatrixGrid.cellTile]
      have hsep := prefix_plus_span_le_next g.colGap hg.2.2.1 g.colWs c2 cs2 c1
        hg.2.2.2.2.1 hcs2 h (by omega)
      have hdrop := Rat.le_trans (le_add_of_nonneg hg.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.x0) hdrop
      have heq : g.x0 + (prefixOffset g.colWs g.colGap c2 + spanExtent g.colWs g.colGap c2 cs2) =
          (g.x0 + prefixOffset g.colWs g.colGap c2) + spanExtent g.colWs g.colGap c2 cs2 := by grind
      rwa [heq] at h1
    · apply Or.inr; apply Or.inr; apply Or.inl
      simp only [MatrixGrid.cellTile]
      have hsep := prefix_plus_span_le_next g.rowGap hg.2.2.2.1 g.rowHs r1 rs1 r2
        hg.2.2.2.2.2 hrs1 h (by omega)
      have hdrop := Rat.le_trans (le_add_of_nonneg hg.2.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.y0 + g.headerH + g.headerGap) hdrop
      have heq : (g.y0 + g.headerH + g.headerGap) +
            (prefixOffset g.rowHs g.rowGap r1 + spanExtent g.rowHs g.rowGap r1 rs1) =
          (g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r1) +
            spanExtent g.rowHs g.rowGap r1 rs1 := by grind
      rwa [heq] at h1
    · apply Or.inr; apply Or.inr; apply Or.inr
      simp only [MatrixGrid.cellTile]
      have hsep := prefix_plus_span_le_next g.rowGap hg.2.2.2.1 g.rowHs r2 rs2 r1
        hg.2.2.2.2.2 hrs2 h (by omega)
      have hdrop := Rat.le_trans (le_add_of_nonneg hg.2.2.2.1) hsep
      have h1 := add_le_add_left_r (c := g.y0 + g.headerH + g.headerGap) hdrop
      have heq : (g.y0 + g.headerH + g.headerGap) +
            (prefixOffset g.rowHs g.rowGap r2 + spanExtent g.rowHs g.rowGap r2 rs2) =
          (g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r2) +
            spanExtent g.rowHs g.rowGap r2 rs2 := by grind
      rwa [heq] at h1
  exact ⟨hd, intersection_area_zero_of_disjoint hd⟩

/-- Every valid header tile is strictly contained inside the Matrix bounding box. -/
theorem matrix_header_contained (g : MatrixGrid) (hg : g.valid)
    (c : Nat) (hc : c < g.colWs.length) :
    g.boundingBox.contains (g.headerTile c) := by
  have hx0 : g.x0 ≤ g.x0 + prefixOffset g.colWs g.colGap c :=
    le_add_of_nonneg (prefixOffset_nonneg g.colGap hg.2.2.1 g.colWs c hg.2.2.2.2.1)
  have hxw : prefixOffset g.colWs g.colGap c + spanExtent g.colWs g.colGap c 1 ≤ g.totalW :=
    prefix_plus_span_le_total g.colGap hg.2.2.1 g.colWs c 1 hg.2.2.2.2.1 (by omega) (by omega)
  have hbody_nn : 0 ≤ g.headerGap + stripSpan g.rowGap g.rowHs :=
    add_nonneg_r hg.2.1 (stripSpan_nonneg g.rowGap hg.2.2.2.1 g.rowHs hg.2.2.2.2.2)
  refine ⟨hx0, Rat.le_refl, ?_, ?_⟩
  · have h1 := add_le_add_left_r (c := g.x0) hxw
    have heq : g.x0 + (prefixOffset g.colWs g.colGap c + spanExtent g.colWs g.colGap c 1) =
        (g.x0 + prefixOffset g.colWs g.colGap c) + spanExtent g.colWs g.colGap c 1 := by grind
    rwa [heq] at h1
  · simp only [MatrixGrid.boundingBox, MatrixGrid.headerTile, MatrixGrid.totalH]
    have h1 := le_add_of_nonneg (a := g.y0 + g.headerH) hbody_nn
    have heq : (g.y0 + g.headerH) + (g.headerGap + stripSpan g.rowGap g.rowHs) =
        g.y0 + (g.headerH + g.headerGap + stripSpan g.rowGap g.rowHs) := by grind
    rwa [heq] at h1

/-- Every valid merged body cell tile is strictly contained inside the Matrix bounding box. -/
theorem matrix_cell_contained (g : MatrixGrid) (hg : g.valid)
    (r c rs cs : Nat) (hrs : 1 ≤ rs) (hcs : 1 ≤ cs)
    (hr : r + rs ≤ g.rowHs.length) (hc : c + cs ≤ g.colWs.length) :
    g.boundingBox.contains (g.cellTile r c rs cs) := by
  have hx0 : g.x0 ≤ g.x0 + prefixOffset g.colWs g.colGap c :=
    le_add_of_nonneg (prefixOffset_nonneg g.colGap hg.2.2.1 g.colWs c hg.2.2.2.2.1)
  have hxw : prefixOffset g.colWs g.colGap c + spanExtent g.colWs g.colGap c cs ≤ g.totalW :=
    prefix_plus_span_le_total g.colGap hg.2.2.1 g.colWs c cs hg.2.2.2.2.1 hcs hc
  have hy_off_nn : 0 ≤ g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r :=
    add_nonneg_r (add_nonneg_r hg.1 hg.2.1)
      (prefixOffset_nonneg g.rowGap hg.2.2.2.1 g.rowHs r hg.2.2.2.2.2)
  have hyh : prefixOffset g.rowHs g.rowGap r + spanExtent g.rowHs g.rowGap r rs ≤
      stripSpan g.rowGap g.rowHs :=
    prefix_plus_span_le_total g.rowGap hg.2.2.2.1 g.rowHs r rs hg.2.2.2.2.2 hrs hr
  refine ⟨hx0, ?_, ?_, ?_⟩
  · simp only [MatrixGrid.boundingBox, MatrixGrid.cellTile]
    have h1 := le_add_of_nonneg (a := g.y0) hy_off_nn
    have heq : g.y0 + (g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r) =
        g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r := by grind
    rwa [heq] at h1
  · simp only [MatrixGrid.boundingBox, MatrixGrid.cellTile]
    have h1 := add_le_add_left_r (c := g.x0) hxw
    have heq : g.x0 + (prefixOffset g.colWs g.colGap c + spanExtent g.colWs g.colGap c cs) =
        (g.x0 + prefixOffset g.colWs g.colGap c) + spanExtent g.colWs g.colGap c cs := by grind
    rwa [heq] at h1
  · simp only [MatrixGrid.boundingBox, MatrixGrid.cellTile, MatrixGrid.totalH]
    have h1 := add_le_add_left_r (c := g.y0 + g.headerH + g.headerGap) hyh
    have heq1 : (g.y0 + g.headerH + g.headerGap) +
          (prefixOffset g.rowHs g.rowGap r + spanExtent g.rowHs g.rowGap r rs) =
        (g.y0 + g.headerH + g.headerGap + prefixOffset g.rowHs g.rowGap r) +
          spanExtent g.rowHs g.rowGap r rs := by grind
    have heq2 : (g.y0 + g.headerH + g.headerGap) + stripSpan g.rowGap g.rowHs =
        g.y0 + (g.headerH + g.headerGap + stripSpan g.rowGap g.rowHs) := by grind
    rwa [heq1, heq2] at h1

/-! ### Safe Padding, Binary Splits & Recursive `LayoutTree` Master Theorem -/

/-- Safely inset a rectangle by padding `p`, clamped so width and height stay `≥ 0`. -/
def insetRectSafe (box : Rect) (p : Rat) : Rect :=
  let p' := ratMin (ratMax 0 p) (ratMin (box.w / 2) (box.h / 2))
  { x := box.x + p', y := box.y + p', w := box.w - 2 * p', h := box.h - 2 * p' }

theorem insetRectSafe_sound (box : Rect) (p : Rat) (hb : box.valid) :
    (insetRectSafe box p).valid ∧ box.contains (insetRectSafe box p) := by
  dsimp only [insetRectSafe]
  have h2pos : (0 : Rat) < 2 := by decide
  have hw2_nn : 0 ≤ box.w / 2 := div_nonneg_r hb.1 h2pos
  have hh2_nn : 0 ≤ box.h / 2 := div_nonneg_r hb.2 h2pos
  let p' := ratMin (ratMax 0 p) (ratMin (box.w / 2) (box.h / 2))
  have hp_nn : 0 ≤ p' := le_ratMin (le_ratMax_left 0 p) (le_ratMin hw2_nn hh2_nn)
  have hp_w : 2 * p' ≤ box.w := by
    have hle : p' ≤ box.w / 2 := Rat.le_trans (ratMin_le_right _ _) (ratMin_le_left _ _)
    have hm := mul_le_mul_nonneg_left (Rat.le_of_lt h2pos) hle
    have hr : (2 : Rat) * (box.w / 2) = box.w := by
      rw [Rat.mul_comm]; exact div_mul_cancel_r box.w 2 (by decide)
    rwa [hr] at hm
  have hp_h : 2 * p' ≤ box.h := by
    have hle : p' ≤ box.h / 2 := Rat.le_trans (ratMin_le_right _ _) (ratMin_le_right _ _)
    have hm := mul_le_mul_nonneg_left (Rat.le_of_lt h2pos) hle
    have hr : (2 : Rat) * (box.h / 2) = box.h := by
      rw [Rat.mul_comm]; exact div_mul_cancel_r box.h 2 (by decide)
    rwa [hr] at hm
  refine ⟨⟨sub_nonneg_of_le hp_w, sub_nonneg_of_le hp_h⟩, ?_⟩
  refine ⟨le_add_of_nonneg hp_nn, le_add_of_nonneg hp_nn, ?_, ?_⟩
  · have heq : (box.x + p') + (box.w - 2 * p') = (box.x + box.w) - p' := by grind
    rw [heq]; exact sub_le_self_r hp_nn
  · have heq : (box.y + p') + (box.h - 2 * p') = (box.y + box.h) - p' := by grind
    rw [heq]; exact sub_le_self_r hp_nn

/-- Embedding a child widget inside a padded Matrix cell keeps it strictly inside its host cell
    and strictly disjoint from every other grid-disjoint cell and every header tile! -/
theorem matrix_embedded_child_isolated (g : MatrixGrid) (hg : g.valid)
    (r1 c1 rs1 cs1 r2 c2 rs2 cs2 ch : Nat) (pad : Rat)
    (hrs1 : 1 ≤ rs1) (hcs1 : 1 ≤ cs1) (hrs2 : 1 ≤ rs2) (hcs2 : 1 ≤ cs2)
    (hr1 : r1 + rs1 ≤ g.rowHs.length) (hc1 : c1 + cs1 ≤ g.colWs.length)
    (hr2 : r2 + rs2 ≤ g.rowHs.length) (hc2 : c2 + cs2 ≤ g.colWs.length)
    (hgrid : c1 + cs1 ≤ c2 ∨ c2 + cs2 ≤ c1 ∨ r1 + rs1 ≤ r2 ∨ r2 + rs2 ≤ r1) :
    let child := insetRectSafe (g.cellTile r1 c1 rs1 cs1) pad
    (g.cellTile r1 c1 rs1 cs1).contains child ∧
      child.disjoint (g.cellTile r2 c2 rs2 cs2) ∧
      child.disjoint (g.headerTile ch) ∧
      rectIntersectionArea child (g.cellTile r2 c2 rs2 cs2) = 0 := by
  have hcell_valid : (g.cellTile r1 c1 rs1 cs1).valid :=
    ⟨spanExtent_nonneg g.colGap hg.2.2.1 g.colWs c1 cs1 hg.2.2.2.2.1,
     spanExtent_nonneg g.rowGap hg.2.2.2.1 g.rowHs r1 rs1 hg.2.2.2.2.2⟩
  have hins := (insetRectSafe_sound (g.cellTile r1 c1 rs1 cs1) pad hcell_valid).2
  have hdisj_cell := (matrix_merged_cells_disjoint g hg r1 c1 rs1 cs1 r2 c2 rs2 cs2
    hrs1 hcs1 hrs2 hcs2 hr1 hc1 hr2 hc2 hgrid).1
  have hdisj_hdr := disjoint_symm (matrix_header_body_disjoint g hg ch r1 c1 rs1 cs1).1
  have hd_child_cell := disjoint_of_contained hdisj_cell hins (contains_refl _)
  have hd_child_hdr := disjoint_of_contained hdisj_hdr hins (contains_refl _)
  exact ⟨hins, hd_child_cell, hd_child_hdr, intersection_area_zero_of_disjoint hd_child_cell⟩

/-- Safe horizontal split of `box` into two regions separated by clamped gutter `gap`. -/
def splitRectH (box : Rect) (ratio gap : Rat) : Rect × Rect :=
  let g := ratMin (ratMax 0 gap) box.w
  let r := ratMax 0 (ratMin 1 ratio)
  let avail := box.w - g
  let wL := avail * r
  let wR := avail * (1 - r)
  ({ x := box.x, y := box.y, w := wL, h := box.h },
   { x := box.x + wL + g, y := box.y, w := wR, h := box.h })

/-- Safe vertical split of `box` into two regions separated by clamped gutter `gap`. -/
def splitRectV (box : Rect) (ratio gap : Rat) : Rect × Rect :=
  let g := ratMin (ratMax 0 gap) box.h
  let r := ratMax 0 (ratMin 1 ratio)
  let avail := box.h - g
  let hT := avail * r
  let hB := avail * (1 - r)
  ({ x := box.x, y := box.y, w := box.w, h := hT },
   { x := box.x, y := box.y + hT + g, w := box.w, h := hB })

theorem splitRectH_sound (box : Rect) (ratio gap : Rat) (hb : box.valid) :
    let (l, r) := splitRectH box ratio gap
    l.valid ∧ r.valid ∧ box.contains l ∧ box.contains r ∧ l.disjoint r := by
  dsimp only [splitRectH]
  let g := ratMin (ratMax 0 gap) box.w
  let rt := ratMax 0 (ratMin 1 ratio)
  have hg_nn : 0 ≤ g := le_ratMin (le_ratMax_left 0 gap) hb.1
  have hg_le : g ≤ box.w := ratMin_le_right _ _
  have hrt_nn : 0 ≤ rt := le_ratMax_left 0 _
  have hrt_le : rt ≤ 1 := ratMax_le 0 _ 1 zero_le_one_r (ratMin_le_left 1 ratio)
  have hav_nn : 0 ≤ box.w - g := sub_nonneg_of_le hg_le
  have hwL_nn : 0 ≤ (box.w - g) * rt := Rat.mul_nonneg hav_nn hrt_nn
  have hwR_nn : 0 ≤ (box.w - g) * (1 - rt) := Rat.mul_nonneg hav_nn (sub_nonneg_of_le hrt_le)
  have htot : (box.w - g) * rt + g + (box.w - g) * (1 - rt) = box.w := by grind
  refine ⟨⟨hwL_nn, hb.2⟩, ⟨hwR_nn, hb.2⟩, ?_, ?_, ?_⟩
  · refine ⟨Rat.le_refl, Rat.le_refl, ?_, Rat.le_refl⟩
    have hle : (box.w - g) * rt ≤ box.w := by
      have : (box.w - g) * rt ≤ (box.w - g) * rt + (g + (box.w - g) * (1 - rt)) :=
        le_add_of_nonneg (add_nonneg_r hg_nn hwR_nn)
      have heq : (box.w - g) * rt + (g + (box.w - g) * (1 - rt)) = box.w := by grind
      rwa [heq] at this
    exact add_le_add_left_r hle
  · refine ⟨le_add_of_nonneg (add_nonneg_r hwL_nn hg_nn) |> fun h => by
      have heq : box.x + ((box.w - g) * rt + g) = box.x + (box.w - g) * rt + g := by grind
      rwa [heq] at h, Rat.le_refl, ?_, Rat.le_refl⟩
    have heq : (box.x + (box.w - g) * rt + g) + (box.w - g) * (1 - rt) = box.x + box.w := by
      grind
    rw [heq]; exact Rat.le_refl
  · apply Or.inl
    exact le_add_of_nonneg hg_nn

theorem splitRectV_sound (box : Rect) (ratio gap : Rat) (hb : box.valid) :
    let (t, b) := splitRectV box ratio gap
    t.valid ∧ b.valid ∧ box.contains t ∧ box.contains b ∧ t.disjoint b := by
  dsimp only [splitRectV]
  let g := ratMin (ratMax 0 gap) box.h
  let rt := ratMax 0 (ratMin 1 ratio)
  have hg_nn : 0 ≤ g := le_ratMin (le_ratMax_left 0 gap) hb.2
  have hg_le : g ≤ box.h := ratMin_le_right _ _
  have hrt_nn : 0 ≤ rt := le_ratMax_left 0 _
  have hrt_le : rt ≤ 1 := ratMax_le 0 _ 1 zero_le_one_r (ratMin_le_left 1 ratio)
  have hav_nn : 0 ≤ box.h - g := sub_nonneg_of_le hg_le
  have hhT_nn : 0 ≤ (box.h - g) * rt := Rat.mul_nonneg hav_nn hrt_nn
  have hhB_nn : 0 ≤ (box.h - g) * (1 - rt) := Rat.mul_nonneg hav_nn (sub_nonneg_of_le hrt_le)
  refine ⟨⟨hb.1, hhT_nn⟩, ⟨hb.1, hhB_nn⟩, ?_, ?_, ?_⟩
  · refine ⟨Rat.le_refl, Rat.le_refl, Rat.le_refl, ?_⟩
    have hle : (box.h - g) * rt ≤ box.h := by
      have : (box.h - g) * rt ≤ (box.h - g) * rt + (g + (box.h - g) * (1 - rt)) :=
        le_add_of_nonneg (add_nonneg_r hg_nn hhB_nn)
      have heq : (box.h - g) * rt + (g + (box.h - g) * (1 - rt)) = box.h := by grind
      rwa [heq] at this
    exact add_le_add_left_r hle
  · refine ⟨Rat.le_refl, le_add_of_nonneg (add_nonneg_r hhT_nn hg_nn) |> fun h => by
      have heq : box.y + ((box.h - g) * rt + g) = box.y + (box.h - g) * rt + g := by grind
      rwa [heq] at h, Rat.le_refl, ?_⟩
    have heq : (box.y + (box.h - g) * rt + g) + (box.h - g) * (1 - rt) = box.y + box.h := by
      grind
    rw [heq]; exact Rat.le_refl
  · apply Or.inr; apply Or.inr; apply Or.inl
    exact le_add_of_nonneg hg_nn

/-- Recursive Compositional Slide Layout AST. -/
inductive LayoutTree where
  | leaf : LayoutTree
  | pad (p : Rat) (child : LayoutTree) : LayoutTree
  | splitH (ratio gap : Rat) (left right : LayoutTree) : LayoutTree
  | splitV (ratio gap : Rat) (top bottom : LayoutTree) : LayoutTree

/-- Evaluate a `LayoutTree` inside `box` into its list of leaf rectangles. -/
def evalTree : LayoutTree → Rect → List Rect
  | .leaf, box => [box]
  | .pad p child, box => evalTree child (insetRectSafe box p)
  | .splitH ratio gap left right, box =>
    let (l, r) := splitRectH box ratio gap
    evalTree left l ++ evalTree right r
  | .splitV ratio gap top bottom, box =>
    let (t, b) := splitRectV box ratio gap
    evalTree top t ++ evalTree bottom b

/-- Structural induction: every leaf of any `LayoutTree` stays valid and inside its root box. -/
theorem evalTree_all_contained :
    ∀ (t : LayoutTree) (box : Rect), box.valid →
      ∀ r ∈ evalTree t box, box.contains r ∧ r.valid
  | .leaf, box, hb, r, hmem => by
    cases hmem with
    | head => exact ⟨contains_refl box, hb⟩
    | tail _ h => nomatch h
  | .pad p child, box, hb, r, hmem => by
    have hs := insetRectSafe_sound box p hb
    have ih := evalTree_all_contained child (insetRectSafe box p) hs.1 r hmem
    exact ⟨contains_trans hs.2 ih.1, ih.2⟩
  | .splitH ratio gap left right, box, hb, r, hmem => by
    have hs := splitRectH_sound box ratio gap hb
    cases List.mem_append.mp hmem with
    | inl hl =>
      have ih := evalTree_all_contained left (splitRectH box ratio gap).1 hs.1 r hl
      exact ⟨contains_trans hs.2.2.1 ih.1, ih.2⟩
    | inr hr =>
      have ih := evalTree_all_contained right (splitRectH box ratio gap).2 hs.2.1 r hr
      exact ⟨contains_trans hs.2.2.2.1 ih.1, ih.2⟩
  | .splitV ratio gap top bottom, box, hb, r, hmem => by
    have hs := splitRectV_sound box ratio gap hb
    cases List.mem_append.mp hmem with
    | inl ht =>
      have ih := evalTree_all_contained top (splitRectV box ratio gap).1 hs.1 r ht
      exact ⟨contains_trans hs.2.2.1 ih.1, ih.2⟩
    | inr hbot =>
      have ih := evalTree_all_contained bottom (splitRectV box ratio gap).2 hs.2.1 r hbot
      exact ⟨contains_trans hs.2.2.2.1 ih.1, ih.2⟩

private theorem pairwise_append {α : Type} {R : α → α → Prop} :
    ∀ {xs ys : List α},
      List.Pairwise R xs → List.Pairwise R ys →
      (∀ x ∈ xs, ∀ y ∈ ys, R x y) →
      List.Pairwise R (xs ++ ys)
  | [], _, _, hy, _ => hy
  | x :: xs, ys, hx, hy, hcross => by
    cases hx with
    | cons hxh hxt =>
      refine List.Pairwise.cons ?_ (pairwise_append hxt hy (fun a ha b hb =>
        hcross a (List.mem_cons_of_mem x ha) b hb))
      intro z hz
      cases List.mem_append.mp hz with
      | inl hzl => exact hxh z hzl
      | inr hzr => exact hcross x List.mem_cons_self z hzr

/-- Structural induction: all leaves of any arbitrarily nested `LayoutTree` are
    pairwise disjoint! -/
theorem evalTree_pairwise_disjoint :
    ∀ (t : LayoutTree) (box : Rect), box.valid →
      List.Pairwise Rect.disjoint (evalTree t box)
  | .leaf, _, _ => List.Pairwise.cons (fun _ h => nomatch h) List.Pairwise.nil
  | .pad p child, box, hb =>
    evalTree_pairwise_disjoint child (insetRectSafe box p) (insetRectSafe_sound box p hb).1
  | .splitH ratio gap left right, box, hb => by
    have hs := splitRectH_sound box ratio gap hb
    have pl := evalTree_pairwise_disjoint left (splitRectH box ratio gap).1 hs.1
    have pr := evalTree_pairwise_disjoint right (splitRectH box ratio gap).2 hs.2.1
    apply pairwise_append pl pr
    intro a ha b hb'
    have hca := (evalTree_all_contained left _ hs.1 a ha).1
    have hcb := (evalTree_all_contained right _ hs.2.1 b hb').1
    exact disjoint_of_contained hs.2.2.2.2 hca hcb
  | .splitV ratio gap top bottom, box, hb => by
    have hs := splitRectV_sound box ratio gap hb
    have pt := evalTree_pairwise_disjoint top (splitRectV box ratio gap).1 hs.1
    have pb := evalTree_pairwise_disjoint bottom (splitRectV box ratio gap).2 hs.2.1
    apply pairwise_append pt pb
    intro a ha b hb'
    have hca := (evalTree_all_contained top _ hs.1 a ha).1
    have hcb := (evalTree_all_contained bottom _ hs.2.1 b hb').1
    exact disjoint_of_contained hs.2.2.2.2 hca hcb

/-- Every pair of distinct leaf widgets has exact zero 2D intersection area. -/
theorem evalTree_pairwise_zero_overlap (t : LayoutTree) (box : Rect) (hb : box.valid) :
    List.Pairwise (fun a b => rectIntersectionArea a b = 0) (evalTree t box) :=
  (evalTree_pairwise_disjoint t box hb).imp (fun hd => intersection_area_zero_of_disjoint hd)

/-- **Master Layer 3 Layout Soundness Theorem**:
    For ANY compositional AST tree `t` and ANY input `bodyBox`, clamping the root guarantees
    that ALL leaf widgets lie strictly inside the `1280 × 720` canvas AND are pairwise
    disjoint with exact zero overlap area! -/
theorem evalTree_clamped_in_canvas (t : LayoutTree) (bodyBox : Rect) :
    let leaves := evalTree t (clampRect bodyBox)
    (∀ r ∈ leaves, canvasRect.contains r ∧ r.valid) ∧
      List.Pairwise (fun a b => a.disjoint b ∧ rectIntersectionArea a b = 0) leaves := by
  dsimp only
  have hv := clamp_rect_valid bodyBox
  have hc := clamp_rect_in_canvasRect bodyBox
  refine ⟨?_, ?_⟩
  · intro r hr
    have hsub := evalTree_all_contained t (clampRect bodyBox) hv r hr
    exact ⟨contains_trans hc hsub.1, hsub.2⟩
  · exact (evalTree_pairwise_disjoint t (clampRect bodyBox) hv).imp
      (fun hd => ⟨hd, intersection_area_zero_of_disjoint hd⟩)

/-! ### Water-Filling, Proportional Scaling, Shrink-to-Fit & Occupancy -/

theorem sumRat_map_mul (xs : List Rat) (k : Rat) :
    sumRat (xs.map (fun x => x * k)) = sumRat xs * k :=
  RatOrder.sumRat_map_mul xs k

theorem sumRat_zipWith_waterfill :
    ∀ (mins weights : List Rat) (extra wSum : Rat),
      mins.length = weights.length →
      sumRat (List.zipWith (fun m w => m + extra * (w / wSum)) mins weights) =
        sumRat mins + extra * (sumRat weights / wSum)
  | [], [], extra, wSum, _ => by
    simp only [List.zipWith_nil_left, sumRat_nil, Rat.div_def]
    grind
  | m :: ms, w :: ws, extra, wSum, hlen => by
    simp only [List.length_cons, Nat.succ.injEq] at hlen
    have ih := sumRat_zipWith_waterfill ms ws extra wSum hlen
    simp only [List.zipWith_cons_cons, sumRat_cons, Rat.div_def]
    grind

/-- Water-filling allocation (feasible branch) sums exactly to `total`. -/
theorem allocate1D_feasible_sum (mins weights : List Rat) (total : Rat)
    (hlen : mins.length = weights.length)
    (hwPos : 0 < sumRat weights) :
    sumRat (List.zipWith (fun m w => m + (total - sumRat mins) * (w / sumRat weights)) mins weights) = total := by
  have h := sumRat_zipWith_waterfill mins weights (total - sumRat mins) (sumRat weights) hlen
  have hne : sumRat weights ≠ 0 := (Rat.lt_iff_le_and_ne.mp hwPos).2.symm
  rw [h, Rat.div_def, Rat.mul_inv_cancel _ hne, Rat.mul_one]
  grind

/-- Proportional scaling (infeasible branch) preserves total budget exactly. -/
theorem allocate1D_infeasible_sum (mins : List Rat) (total : Rat)
    (hmPos : 0 < sumRat mins) :
    sumRat (mins.map (fun m => m * (total / sumRat mins))) = total := by
  rw [sumRat_map_mul]
  have hne : sumRat mins ≠ 0 := (Rat.lt_iff_le_and_ne.mp hmPos).2.symm
  rw [Rat.div_def, ← Rat.mul_assoc, Rat.mul_comm (sumRat mins) total,
      Rat.mul_assoc, Rat.mul_inv_cancel _ hne, Rat.mul_one]

/-- Proportional scaling preserves non-negativity. -/
theorem allocate1D_infeasible_nonneg (mins : List Rat) (total : Rat)
    (ht : 0 ≤ total) (hmPos : 0 < sumRat mins) (hmins : ∀ m ∈ mins, 0 ≤ m) :
    ∀ x ∈ mins.map (fun m => m * (total / sumRat mins)), 0 ≤ x := by
  intro x hx
  rcases List.mem_map.mp hx with ⟨m, hm, rfl⟩
  exact Rat.mul_nonneg (hmins m hm) (div_nonneg_r ht hmPos)

/-- Water-filling slot never falls below its declared minimum when feasible and `w ≥ 0`. -/
theorem allocate1D_slot_ge_min (m w extra wSum : Rat)
    (hextra : 0 ≤ extra) (hw : 0 ≤ w) (hws : 0 < wSum) :
    m ≤ m + extra * (w / wSum) := by
  have hd : 0 ≤ w / wSum := div_nonneg_r hw hws
  have hm : 0 ≤ extra * (w / wSum) := Rat.mul_nonneg hextra hd
  exact le_add_of_nonneg hm

/-- Higher weight receives at least as much extra space in water-filling. -/
theorem allocate1D_feasible_monotone_weight (m w1 w2 extra wSum : Rat)
    (hextra : 0 ≤ extra) (hle : w1 ≤ w2) (hws : 0 < wSum) :
    m + extra * (w1 / wSum) ≤ m + extra * (w2 / wSum) :=
  add_le_add_left_r (mul_le_mul_nonneg_left hextra (div_le_div_of_nonneg_right hle hws))

/-- Shrink-to-Fit row height cap for non-nested Matrix rows. -/
def shrinkToFitRowH (reqH extraPerRow capRatio minCap maxRowH : Rat) : Rat :=
  let capH := ratMin (ratMax (reqH * capRatio) minCap) maxRowH
  ratMin (reqH + extraPerRow) capH

theorem shrink_to_fit_respects_cap (reqH extraPerRow : Rat) :
    shrinkToFitRowH reqH extraPerRow (Rat.divInt 29 20) 34 68 ≤ 68 := by
  unfold shrinkToFitRowH
  exact Rat.le_trans (ratMin_le_right _ _) (ratMin_le_right _ _)

/-- Shrink-to-Fit never shrinks below the requested minimum height (when `reqH ≤ 68`). -/
theorem shrink_to_fit_ge_req (reqH extraPerRow : Rat)
    (hreq : reqH ≤ 68) (hex : 0 ≤ extraPerRow) :
    reqH ≤ shrinkToFitRowH reqH extraPerRow (Rat.divInt 29 20) 34 68 := by
  unfold shrinkToFitRowH
  apply le_ratMin
  · exact le_add_of_nonneg hex
  · apply le_ratMin
    · by_cases h0 : 0 ≤ reqH
      · have hratio : (1 : Rat) ≤ Rat.divInt 29 20 := by
          rw [Rat.divInt_eq_div]
          have h1 := rat_div_le_div (a := 1) (b := 1) (c := 29) (d := 20)
            (by decide) (by decide) (by grind)
          have hl : (1 : Rat) / 1 = 1 := by
            rw [Rat.div_def]
            exact Rat.mul_inv_cancel 1 (by decide)
          rwa [hl] at h1
        have hmul : reqH ≤ reqH * Rat.divInt 29 20 := by
          have hm := mul_le_mul_nonneg_left h0 hratio
          rwa [Rat.mul_one] at hm
        exact Rat.le_trans hmul (le_ratMax_left _ _)
      · have hle34 : reqH ≤ 34 := Rat.le_trans (le_of_not_le_r h0) (by decide)
        exact Rat.le_trans hle34 (le_ratMax_right _ _)
    · exact hreq

/-- Shrink-to-Fit never exceeds the naive stretched height `reqH + extraPerRow`. -/
theorem shrink_to_fit_le_stretched (reqH extraPerRow : Rat) :
    shrinkToFitRowH reqH extraPerRow (Rat.divInt 29 20) 34 68 ≤ reqH + extraPerRow :=
  ratMin_le_left _ _

/-- Summing Shrink-to-Fit heights over all rows never overflows the available height. -/
theorem shrink_to_fit_total_le_avail (extraPerRow : Rat) :
    ∀ reqHs : List Rat,
      sumRat (reqHs.map (fun r => shrinkToFitRowH r extraPerRow (Rat.divInt 29 20) 34 68)) ≤
        sumRat (reqHs.map (fun r => r + extraPerRow))
  | [] => Rat.le_refl
  | r :: rs =>
    add_le_add_r (shrink_to_fit_le_stretched r extraPerRow)
      (shrink_to_fit_total_le_avail extraPerRow rs)

/-- Clamped occupancy ratio in `[0, 1]` used by `L3_SPARSE_UNDERFILL`. -/
def clampOccupancy (used totalArea : Rat) : Rat :=
  if totalArea ≤ 0 then 0 else ratMin 1 (ratMax 0 (used / totalArea))

theorem occupancy_bounds (used totalArea : Rat) : isUnit (clampOccupancy used totalArea) := by
  unfold clampOccupancy
  by_cases h : totalArea ≤ 0
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact ⟨Rat.le_refl, zero_le_one_r⟩
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    exact ⟨le_ratMin zero_le_one_r (le_ratMax_left 0 _), ratMin_le_left 1 _⟩

theorem occupancy_mono_used (u1 u2 totalArea : Rat) (hle : u1 ≤ u2) :
    clampOccupancy u1 totalArea ≤ clampOccupancy u2 totalArea := by
  unfold clampOccupancy
  by_cases h : totalArea ≤ 0
  · rw [ite_eq_left_iff.mpr (fun hn => absurd h hn),
        ite_eq_left_iff.mpr (fun hn => absurd h hn)]
    exact Rat.le_refl
  · rw [ite_eq_right_iff.mpr (fun hp => absurd hp h),
        ite_eq_right_iff.mpr (fun hp => absurd hp h)]
    have hpos : 0 < totalArea := lt_of_not_le_r h
    exact ratMin_le_ratMin Rat.le_refl
      (ratMax_le_ratMax Rat.le_refl (div_le_div_of_nonneg_right hle hpos))

end SlideStack.Layer3Layout
