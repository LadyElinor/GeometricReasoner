import Std

/-! Review-only specification. A dated edge points from a derivative to a
parent. Root declarations are separate from node identities. This is a
relational model of the integration, not a verification of the Python parser,
curator declarations, or actual independence. -/
namespace GeometricReasoner.DecisionAncestry

abbrev Node := Nat
abbrev Root := Nat
abbrev DatedEdge := Node → Node → Nat → Prop
abbrev DatedRoot := Node → Root → Nat → Prop

inductive Reach (edges : DatedEdge) (cutoff : Nat) : Node → Node → Prop where
  | self (n : Node) : Reach edges cutoff n n
  | step {a b c : Node} {t : Nat} :
      edges a b t → t ≤ cutoff → Reach edges cutoff b c → Reach edges cutoff a c

theorem reach_monotone {edges : DatedEdge} {early late a b : Nat}
    (le : early ≤ late) (h : Reach edges early a b) : Reach edges late a b := by
  induction h with
  | self n => exact .self n
  | step edge admitted _ ih => exact .step edge (Nat.le_trans admitted le) ih

theorem reach_transitive {edges : DatedEdge} {cutoff a b c : Nat}
    (ab : Reach edges cutoff a b) : Reach edges cutoff b c →
    Reach edges cutoff a c := by
  induction ab with
  | self _ => exact fun bc => bc
  | step edge admitted _ ih => exact fun bc => .step edge admitted (ih bc)

inductive Target where
  | node : Node → Target
  | root : Root → Target

def Depends (edges : DatedEdge) (roots : DatedRoot) (cutoff : Nat)
    (n : Node) : Target → Prop
  | .node ancestor => Reach edges cutoff n ancestor
  | .root root => ∃ ancestor t, Reach edges cutoff n ancestor ∧ roots ancestor root t ∧ t ≤ cutoff

theorem dependency_propagates {edges : DatedEdge} {roots : DatedRoot}
    {cutoff derivative parent : Nat} {target : Target}
    (path : Reach edges cutoff derivative parent)
    (dependency : Depends edges roots cutoff parent target) :
    Depends edges roots cutoff derivative target := by
  cases target with
  | node ancestor => exact reach_transitive path dependency
  | root root =>
    rcases dependency with ⟨ancestor, t, reachable, declaration, known⟩
    exact ⟨ancestor, t, reach_transitive path reachable, declaration, known⟩

theorem dependency_monotone {edges : DatedEdge} {roots : DatedRoot}
    {early late n : Nat} {target : Target} (le : early ≤ late)
    (h : Depends edges roots early n target) : Depends edges roots late n target := by
  cases target with
  | node ancestor => exact reach_monotone le h
  | root root =>
    rcases h with ⟨ancestor, t, reachable, declaration, known⟩
    exact ⟨ancestor, t, reach_monotone le reachable, declaration, Nat.le_trans known le⟩

structure Report where
  claim : Nat
  origin : Node
  supports : Bool
  admitted : Option Nat

def Visible (cutoff : Nat) (r : Report) : Prop :=
  ∃ t, r.admitted = some t ∧ t ≤ cutoff

def Survives (edges : DatedEdge) (roots : DatedRoot) (cutoff : Nat)
    (target : Target) (r : Report) : Prop :=
  Visible cutoff r ∧ ¬ Depends edges roots cutoff r.origin target

theorem no_backdating {r : Report} {cutoff t : Nat}
    (admission : r.admitted = some t) (later : cutoff < t) :
    ¬ Visible cutoff r := by
  intro h
  rcases h with ⟨u, hu, known⟩
  have eq : t = u := Option.some.inj (admission.symm.trans hu)
  rw [← eq] at known
  exact (Nat.not_le_of_lt later) known

theorem unknown_not_visible {r : Report} {cutoff : Nat}
    (admission : r.admitted = none) : ¬ Visible cutoff r := by
  intro h
  rcases h with ⟨t, ht, _⟩
  rw [admission] at ht
  contradiction

theorem shared_root_withdraws_both {edges : DatedEdge} {roots : DatedRoot}
    {cutoff root : Nat} {a b : Report}
    (ha : Depends edges roots cutoff a.origin (.root root))
    (hb : Depends edges roots cutoff b.origin (.root root)) :
    ¬ Survives edges roots cutoff (.root root) a ∧
      ¬ Survives edges roots cutoff (.root root) b := by
  exact ⟨fun h => h.2 ha, fun h => h.2 hb⟩

/-- Stances are tested separately; a shared root cannot decide which is true. -/
def Reported (rows : List Report) (cutoff claim : Nat) (stance : Bool) : Prop :=
  ∃ r, r ∈ rows ∧ r.claim = claim ∧ r.supports = stance ∧ Visible cutoff r

def After (rows : List Report) (edges : DatedEdge) (roots : DatedRoot)
    (cutoff : Nat) (target : Target) (claim : Nat) (stance : Bool) : Prop :=
  ∃ r, r ∈ rows ∧ r.claim = claim ∧ r.supports = stance ∧
    Survives edges roots cutoff target r

theorem withdrawal_cannot_create_stance {rows : List Report} {edges : DatedEdge}
    {roots : DatedRoot} {cutoff claim : Nat} {target : Target} {stance : Bool}
    (h : After rows edges roots cutoff target claim stance) :
    Reported rows cutoff claim stance := by
  rcases h with ⟨r, member, proposition, position, visible, _⟩
  exact ⟨r, member, proposition, position, visible⟩

theorem unaffected_conflict_survives {rows : List Report} {edges : DatedEdge}
    {roots : DatedRoot} {cutoff claim : Nat} {target : Target} {a b : Report}
    (ha : a ∈ rows ∧ a.claim = claim ∧ a.supports = true ∧ Survives edges roots cutoff target a)
    (hb : b ∈ rows ∧ b.claim = claim ∧ b.supports = false ∧ Survives edges roots cutoff target b) :
    After rows edges roots cutoff target claim true ∧
      After rows edges roots cutoff target claim false := by
  exact ⟨⟨a, ha⟩, ⟨b, hb⟩⟩

/-- Disjoint declarations do not constrain a separate independence warrant. -/
def Disjoint (edges : DatedEdge) (roots : DatedRoot) (cutoff a b : Nat) : Prop :=
  ∀ root, ¬ (Depends edges roots cutoff a (.root root) ∧
             Depends edges roots cutoff b (.root root))

def WarrantedIndependence (declaredDisjoint independentBasis : Prop) : Prop :=
  declaredDisjoint ∧ independentBasis

theorem disjoint_without_warrant (disjoint : Prop) (hd : disjoint) :
    disjoint ∧ ¬ WarrantedIndependence disjoint False := by
  exact ⟨hd, fun h => h.2⟩

#print axioms reach_monotone
#print axioms reach_transitive
#print axioms dependency_propagates
#print axioms dependency_monotone
#print axioms no_backdating
#print axioms unknown_not_visible
#print axioms shared_root_withdraws_both
#print axioms withdrawal_cannot_create_stance
#print axioms unaffected_conflict_survives
#print axioms disjoint_without_warrant
end GeometricReasoner.DecisionAncestry
