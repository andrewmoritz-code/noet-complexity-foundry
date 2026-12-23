#!/usr/bin/env python3
"""
Noet Complexity Foundry — Generalized Solitaire 3-SAT Gadget Compiler & CNF Round-Tripper
Bridges 3-SAT / Quiet-13 Boolean formulas <-> Generalized FreeCell deals <-> Planning DIMACS CNF.
"""
import argparse
import json
import random
from typing import List, Tuple, Dict

def generate_3sat(n_vars: int, alpha: float, mode: str = "wild", seed: int = 42) -> Tuple[List[Tuple[int, int, int]], List[int]]:
    rng = random.Random(seed)
    m_clauses = int(round(n_vars * alpha))
    planted = [rng.choice([-1, 1]) * (i + 1) for i in range(n_vars)]
    clauses = []
    while len(clauses) < m_clauses:
        vars3 = rng.sample(range(1, n_vars + 1), 3)
        if mode == "wild":
            lits = tuple(v * rng.choice([-1, 1]) for v in vars3)
        elif mode == "quiet13":
            # Moment-matched Quiet-13: p1 = 0.75 (1 true literal), p2 = 0.0, p3 = 0.25 (3 true literals)
            k_sat = 1 if rng.random() < 0.75 else 3
            true_positions = set(rng.sample(range(3), k_sat))
            lits_list = []
            for idx, v in enumerate(vars3):
                p_lit = planted[v - 1]
                lits_list.append(p_lit if idx in true_positions else -p_lit)
            lits = tuple(lits_list)
        else:
            raise ValueError(f"Unknown mode: {mode}")
        clauses.append(lits)
    return clauses, planted

def compile_3sat_to_freecell_deal(n_vars: int, clauses: List[Tuple[int, int, int]]) -> Dict:
    """
    Compiles an n-variable, m-clause 3-SAT instance into a generalized FreeCell gadget layout
    (Helmert-style variable-choice columns + clause-unlock cascades with 0 initial spare free cells).
    Each Boolean variable x_i gets a Choice Pair column where committing one branch occupies the
    single working slot for that variable's truth channel and unlocks matching clause tokens.
    """
    columns = []
    # Variable choice gadgets
    for i in range(1, n_vars + 1):
        columns.append({
            "column_id": f"VAR_{i}_TRUE",
            "role": "variable_branch",
            "variable": i,
            "polarity": True,
            "cards_bottom_to_top": [
                f"LOCK_V{i}",
                f"CLAIM_LIT_+{i}",
                f"GATE_V{i}_T"
            ]
        })
        columns.append({
            "column_id": f"VAR_{i}_FALSE",
            "role": "variable_branch",
            "variable": i,
            "polarity": False,
            "cards_bottom_to_top": [
                f"LOCK_V{i}",
                f"CLAIM_LIT_-{i}",
                f"GATE_V{i}_F"
            ]
        })

    # Clause verification cascades
    for c_idx, (l1, l2, l3) in enumerate(clauses, start=1):
        fmt = lambda lit: f"+{lit}" if lit > 0 else f"{lit}"
        columns.append({
            "column_id": f"CLAUSE_{c_idx}",
            "role": "clause_cascade",
            "literals": [l1, l2, l3],
            "cards_bottom_to_top": [
                f"FOUNDATION_KEY_C{c_idx}",
                f"NEEDS_ANY({fmt(l1)},{fmt(l2)},{fmt(l3)})"
            ]
        })

    total_cards = sum(len(col["cards_bottom_to_top"]) for col in columns)
    return {
        "game": "Generalized_FreeCell_3SAT_Gadget",
        "n_vars": n_vars,
        "n_clauses": len(clauses),
        "n_columns": len(columns),
        "free_cells": 1,
        "total_cards": total_cards,
        "columns": columns
    }

def roundtrip_deal_to_dimacs(deal: Dict) -> Tuple[int, List[List[int]]]:
    """
    Re-encodes the spatial FreeCell card-gadget dependencies into planning/constraint CNF:
      - Variable i branch selection: T_i (var 2i-1) XOR F_i (var 2i)
      - Literal channel unlock indicators + Clause foundation unlock variables
    """
    n_vars = deal["n_vars"]
    cnf: List[List[int]] = []
    next_var = 1

    t_var = {}
    f_var = {}
    for i in range(1, n_vars + 1):
        t_var[i] = next_var; next_var += 1
        f_var[i] = next_var; next_var += 1
        # Exactly one branch can clear the variable lock without deadlocking the single buffer slot
        cnf.append([t_var[i], f_var[i]])
        cnf.append([-t_var[i], -f_var[i]])

    for col in deal["columns"]:
        if col["role"] == "clause_cascade":
            c_unlock = next_var; next_var += 1
            lits = col["literals"]
            mapped = [(t_var[abs(l)] if l > 0 else f_var[abs(l)]) for l in lits]
            # Foundation key clears only if c_unlock is true AND at least one literal channel opened
            cnf.append([c_unlock])
            cnf.append([-c_unlock] + mapped)

    return next_var - 1, cnf

def write_dimacs(num_vars: int, cnf: List[List[int]], path: str) -> None:
    with open(path, "w") as f:
        f.write(f"p cnf {num_vars} {len(cnf)}\n")
        for cl in cnf:
            f.write(" ".join(str(x) for x in cl) + " 0\n")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vars", type=int, default=20)
    ap.add_argument("--alpha", type=float, default=4.267)
    ap.add_argument("--mode", choices=["wild", "quiet13"], default="wild")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-deal", default="deal.json")
    ap.add_argument("--out-cnf", default="roundtrip.cnf")
    args = ap.parse_args()

    clauses, _ = generate_3sat(args.vars, args.alpha, args.mode, args.seed)
    deal = compile_3sat_to_freecell_deal(args.vars, clauses)
    with open(args.out_deal, "w") as f:
        json.dump(deal, f, indent=2)
    n_cnf_vars, cnf = roundtrip_deal_to_dimacs(deal)
    write_dimacs(n_cnf_vars, cnf, args.out_cnf)
    print(f"[SOLITAIRE COMPILER] {args.mode} 3-SAT ({args.vars} vars, {len(clauses)} clauses) -> "
          f"{deal['total_cards']} cards across {deal['n_columns']} columns -> Round-trip CNF ({n_cnf_vars} vars, {len(cnf)} clauses)")
