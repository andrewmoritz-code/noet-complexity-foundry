# Noet Complexity Foundry — Single Run Readout
**Generated:** 2026-12-23 19:36 UTC | **Variables:** `60` | **Solitaire Board:** `872` cards / `376` columns

## 1. Pipeline Gates
- **Lean 4 Proof Gate:** `success`
- **5-Bit MCSP Sieve:** `success` (4-bit shapes: `222` | 5-bit shapes: `616126`)
- **20-Shard Solitaire SAT Matrix:** `success`

## 2. Kissat Solver Scoreboard (All Shards Combined)
| Deal Type | Shards | Winnable (SAT) | Deadlocked (UNSAT) | Timeout | Median Decisions (Min–Max) | Median Conflicts (Min–Max) | Median Time |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Quiet-13 (Backwards Planted)** | 20 | 0 | 0 | 20 | - (-–-) | - (-–-) | -s |
| **Wild (Random 4.267 Cliff)** | 20 | 0 | 0 | 20 | - (-–-) | - (-–-) | -s |

## 3. Copy-Paste Block for Rook (Click Copy Icon Top-Right)
```json
{
  "generated_at": "2026-12-23 19:36 UTC",
  "gates": {
    "lean4": "success",
    "mcsp_5bit": "success",
    "solitaire_shards": "success"
  },
  "mcsp": {
    "orbits_4bit": 222,
    "orbits_5bit": 616126
  },
  "deal": {
    "n_vars": 60,
    "n_clauses": 256,
    "n_columns": 376,
    "total_cards": 872,
    "free_cells": 1
  },
  "quiet13": {
    "shards": 20,
    "sat": 0,
    "unsat": 0,
    "timeout": 20,
    "decisions": null,
    "conflicts": null,
    "propagations": null,
    "seconds": null
  },
  "wild": {
    "shards": 20,
    "sat": 0,
    "unsat": 0,
    "timeout": 20,
    "decisions": null,
    "conflicts": null,
    "propagations": null,
    "seconds": null
  }
}
```
