import Std

/-! Mathematical checks for GeometricReasoner. The parsing and the Python
implementation are outside the scope of these statements. -/

namespace GeometricReasoner

/-- Gate [2, -2, 1]. The agenda counts each input slot at most once. -/
theorem gate_correct (active arity : Nat) (bound : active ≤ arity) :
    2 * (active : Int) - 2 * (arity : Int) + 1 > 0 ↔ active = arity := by
  omega

section Deduction

variable {α : Type} (rules : α → List α → Prop)

/-- Facts have an empty list of prerequisites. -/
def Closed (P : α → Prop) : Prop :=
  ∀ x body, rules x body → (∀ y, y ∈ body → P y) → P x

/-- A certificate in reverse chronological order. Each rule draws premises
only from entries already proved. -/
inductive Justified : List α → Prop where
  | empty : Justified []
  | step {known : List α} {x : α} {body : List α} :
      Justified known → rules x body →
      (∀ y, y ∈ body → y ∈ known) → Justified (x :: known)

/-- Every checked step is forced in every closed collection of claims. -/
theorem sound {trace : List α} (valid : Justified rules trace)
    {P : α → Prop} (closed : Closed rules P) :
    ∀ x, x ∈ trace → P x := by
  induction valid with
  | empty => simp
  | @step known x body _ rule ready ih =>
    intro z hz
    rcases List.mem_cons.mp hz with eq | old
    · subst z
      exact closed x body rule (fun y hy => ih y (ready y hy))
    · exact ih z old

/-- Justification plus saturation characterizes exactly the least closure,
even with cycles. Signed facts can be represented by distinct atoms. -/
theorem least_closure {trace : List α} (valid : Justified rules trace)
    (saturated : Closed rules (fun x => x ∈ trace)) (x : α) :
    x ∈ trace ↔ ∀ P : α → Prop, Closed rules P → P x := by
  constructor
  · intro hx P closed
    exact sound rules valid closed x hx
  · intro forced
    exact forced (fun y => y ∈ trace) saturated

end Deduction

/-- Both coordinate rows of the fitted 2 by 4 matrix, over exact rationals. -/
theorem move_correct (x y dx dy : Rat) :
    (1 * x + 0 * y + 1 * dx + 0 * dy, 0 * x + 1 * y + 0 * dx + 1 * dy)
    = (x + dx, y + dy) := by
  simp only [Rat.zero_mul, Rat.one_mul, Rat.add_zero, Rat.zero_add]

section Displacement

/- One coordinate at a time. Edge a b d means position(b) = position(a) + d.
A reversed step carries the negative displacement. -/
variable {V : Type} (Edge : V → V → Rat → Prop)

inductive Path : V → V → Rat → Prop where
  | start (a : V) : Path a a 0
  | forward {a b c : V} {s d : Rat} :
      Path a b s → Edge b c d → Path a c (s + d)
  | backward {a b c : V} {s d : Rat} :
      Path a b s → Edge c b d → Path a c (s - d)

def Fits (p : V → Rat) : Prop :=
  ∀ a b d, Edge a b d → p b = p a + d

theorem translation {p : V → Rat} (ok : Fits Edge p) (t : Rat) :
    Fits Edge (fun x => t + p x) := by
  intro a b d e
  change t + p b = t + p a + d
  rw [ok a b d e, Rat.add_assoc]

theorem path_sum {p : V → Rat} (ok : Fits Edge p)
    {a b : V} {d : Rat} (path : Path Edge a b d) :
    p b = p a + d := by
  induction path with
  | start => exact (Rat.add_zero (p a)).symm
  | @forward b c s d _ e ih =>
    rw [ok b c d e, ih, Rat.add_assoc]
  | @backward b c s d _ e ih =>
    calc
      p c = p b - d := by rw [ok c b d e, Rat.add_sub_cancel]
      _ = p a + (s - d) := by rw [ih, Rat.sub_eq_add_neg, Rat.sub_eq_add_neg, Rat.add_assoc]

/-- The two paths in a conflict report exclude any simultaneous assignment. -/
theorem conflicting_paths {a b : V} {s t : Rat} (left : Path Edge a b s)
    (right : Path Edge a b t) (different : s ≠ t) :
    ¬ ∃ p, Fits Edge p := by
  rintro ⟨p, ok⟩
  exact different (Rat.add_left_cancel (p a)
    ((path_sum Edge ok left).symm.trans (path_sum Edge ok right)))

/-- A cut with no crossing edges permits any shift of the target while the
source stays fixed. Thus an unconnected target has no unique offset. -/
theorem independent_shift {p : V → Rat} (ok : Fits Edge p)
    (side : V → Bool) (cut : ∀ x y d, Edge x y d → side x = side y)
    {a b : V} (left : side a = false) (right : side b = true) (t : Rat) :
    ∃ q, Fits Edge q ∧ q a = p a ∧ q b = t + p b := by
  refine ⟨fun v => if side v then t + p v else p v, ?_, ?_, ?_⟩
  · intro x y d e
    dsimp
    rw [cut x y d e, ok x y d e]
    cases side y <;> simp [Rat.add_assoc]
  · simp [left]
  · simp [right]

end Displacement
end GeometricReasoner

namespace GeometricReasoner.DecisionReview

/-- Origin labels are supplied by a curator. Reprints share a label. -/
def Supported (rows : List (Nat × Nat)) (claim origin : Nat) :=
  (claim, origin) ∈ rows

theorem duplicate_invariant (rows : List (Nat × Nat)) (r : Nat × Nat)
    (known : r ∈ rows) (c o : Nat) :
    Supported (r :: rows) c o ↔ Supported rows c o := by
  simp only [Supported, List.mem_cons]
  constructor
  · rintro (h | h)
    · exact h.symm ▸ known
    · exact h
  · exact Or.inr

theorem survives_withdrawal (rows : List (Nat × Nat)) (c excluded : Nat) :
    (∃ o, Supported (rows.filter (fun r => r.2 != excluded)) c o) ↔
      ∃ o, Supported rows c o ∧ o ≠ excluded := by
  simp [Supported, List.mem_filter]

#print axioms duplicate_invariant
#print axioms survives_withdrawal
end GeometricReasoner.DecisionReview
