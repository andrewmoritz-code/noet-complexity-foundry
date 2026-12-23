/-
  Noet Complexity Foundry — Lean 4 Formal Proof Gate
  Auditable base definitions for Boolean n-bit functions, idempotence loopholes,
  and NPN symmetry transformations.
-/

namespace Foundry

/-- An n-bit Boolean input vector maps Fin n to Bool. -/
abbrev BitVecN (n : Nat) := Fin n → Bool

/-- An n-bit Boolean truth table maps each input vector to Bool. -/
abbrev BoolFunc (n : Nat) := BitVecN n → Bool

/-- Boolean AND idempotence (x && x = x): the core algebraic collapse separating {0,1} from general fields. -/
theorem bool_and_idempotent (x : Bool) : (x && x) = x := by
  cases x <;> rfl

/-- Boolean XOR self-cancellation ((x != x) = false): minus-sign parity cancellation in GF(2). -/
theorem bool_xor_cancel (x : Bool) : (x != x) = false := by
  cases x <;> rfl

/-- Output negation is an involution on any n-bit Boolean function. -/
def negateOutput {n : Nat} (f : BoolFunc n) : BoolFunc n :=
  fun x => !(f x)

theorem negateOutput_involutive {n : Nat} (f : BoolFunc n) :
    negateOutput (negateOutput f) = f := by
  funext x
  dsimp [negateOutput]
  cases f x <;> rfl

end Foundry
