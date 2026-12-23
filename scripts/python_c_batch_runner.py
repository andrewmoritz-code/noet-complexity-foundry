#!/usr/bin/env python3
"""
Noet Complexity Foundry — 20-Shard C-Accelerated Numerical & Monte Carlo Batch Runner
Domain-agnostic, zero-auth math presets compiled on-the-fly with gcc -O3:
  - binomial_step_monte_carlo : Discrete capacity/step-cliff Monte Carlo under stochastic attendance
  - walksat_phase_sweep       : Random 3-SAT WalkSAT phase-transition flip & solve-rate sweep
  - poisson_series_mc         : Head-to-head Poisson series / schedule fatigue Monte Carlo
"""
import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

C_KERNEL = r"""
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <math.h>

static uint64_t rng_state;
static inline uint64_t xorshift64(void) {
    uint64_t x = rng_state;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    return rng_state = x;
}
static inline double rand_u01(void) {
    return (xorshift64() >> 11) * (1.0 / 9007199254740992.0);
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

int main(int argc, char **argv) {
    if (argc < 3) return 1;
    const char *mode = argv[1];
    uint64_t seed = strtoull(argv[2], NULL, 10);
    rng_state = seed ? seed : 88172645463325252ULL;

    if (strcmp(mode, "binomial_step") == 0) {
        int n_min = atoi(argv[3]);
        int n_max = atoi(argv[4]);
        double p_attend = atof(argv[5]);
        int group_size = atoi(argv[6]);
        double unit_rev = atof(argv[7]);
        double step_cost = atof(argv[8]);
        double fixed_cost = atof(argv[9]);
        int trials = atoi(argv[10]);
        if (group_size < 1) group_size = 1;
        if (trials < 100) trials = 100;

        double *samples = (double *)malloc(sizeof(double) * (size_t)trials);
        printf("[");
        int first = 1;
        for (int n = n_min; n <= n_max; n++) {
            int staff_steps = (n + group_size - 1) / group_size;
            double sum = 0.0, sum_sq = 0.0;
            int loss_cnt = 0;
            for (int t = 0; t < trials; t++) {
                int active = 0;
                for (int i = 0; i < n; i++) {
                    if (rand_u01() < p_attend) active++;
                }
                double net = active * unit_rev - staff_steps * step_cost - fixed_cost;
                samples[t] = net;
                sum += net;
                sum_sq += net * net;
                if (net < 0.0) loss_cnt++;
            }
            qsort(samples, (size_t)trials, sizeof(double), cmp_double);
            double mean = sum / trials;
            double p05 = samples[(int)(0.05 * trials)];
            double p50 = samples[(int)(0.50 * trials)];
            double p95 = samples[(int)(0.95 * trials)];
            if (!first) printf(",");
            first = 0;
            printf("{\"n_units\":%d,\"steps\":%d,\"mean_net\":%.4f,\"p05_net\":%.4f,"
                   "\"median_net\":%.4f,\"p95_net\":%.4f,\"loss_prob\":%.6f}",
                   n, staff_steps, mean, p05, p50, p95, (double)loss_cnt / trials);
        }
        printf("]\n");
        free(samples);
        return 0;
    }

    if (strcmp(mode, "poisson_series") == 0) {
        double lam_a = atof(argv[3]);
        double lam_b = atof(argv[4]);
        int best_of = atoi(argv[5]);
        double b2b_pen = atof(argv[6]);
        int trials = atoi(argv[7]);
        int target_wins = (best_of / 2) + 1;
        int a_series_wins = 0;
        long total_games = 0;

        for (int t = 0; t < trials; t++) {
            int wa = 0, wb = 0, g = 0;
            while (wa < target_wins && wb < target_wins) {
                g++;
                double eff_a = (g == 2 || g == 4 || g == 6) ? (lam_a * (1.0 - b2b_pen)) : lam_a;
                double la = exp(-eff_a), lb = exp(-lam_b);
                int ga = 0, gb = 0;
                double pa = rand_u01(), pb = rand_u01();
                while (pa > la) { pa *= rand_u01(); ga++; }
                while (pb > lb) { pb *= rand_u01(); gb++; }
                if (ga > gb) wa++;
                else if (gb > ga) wb++;
                else {
                    if (rand_u01() < (eff_a / (eff_a + lam_b))) wa++;
                    else wb++;
                }
            }
            if (wa == target_wins) a_series_wins++;
            total_games += g;
        }
        printf("{\"trials\":%d,\"a_win_prob\":%.6f,\"mean_series_length\":%.4f}\n",
               trials, (double)a_series_wins / trials, (double)total_games / trials);
        return 0;
    }

    if (strcmp(mode, "walksat_sweep") == 0) {
        int n_vars = atoi(argv[3]);
        double alpha = atof(argv[4]);
        int instances = atoi(argv[5]);
        int max_flips = atoi(argv[6]);
        if (n_vars < 5) n_vars = 5;
        if (n_vars > 500) n_vars = 500;
        int m_clauses = (int)(n_vars * alpha + 0.5);

        int (*clauses)[3] = malloc(sizeof(int[3]) * (size_t)m_clauses);
        int *assign = malloc(sizeof(int) * (size_t)(n_vars + 1));
        int *unsat_idx = malloc(sizeof(int) * (size_t)m_clauses);
        int solved = 0;
        long total_flips = 0;

        for (int inst = 0; inst < instances; inst++) {
            for (int c = 0; c < m_clauses; c++) {
                int v1 = (int)(xorshift64() % (uint64_t)n_vars) + 1;
                int v2, v3;
                do { v2 = (int)(xorshift64() % (uint64_t)n_vars) + 1; } while (v2 == v1);
                do { v3 = (int)(xorshift64() % (uint64_t)n_vars) + 1; } while (v3 == v1 || v3 == v2);
                clauses[c][0] = (xorshift64() & 1) ? v1 : -v1;
                clauses[c][1] = (xorshift64() & 1) ? v2 : -v2;
                clauses[c][2] = (xorshift64() & 1) ? v3 : -v3;
            }
            for (int v = 1; v <= n_vars; v++) assign[v] = (xorshift64() & 1) ? 1 : -1;

            int flips = 0;
            for (; flips < max_flips; flips++) {
                int u_cnt = 0;
                for (int c = 0; c < m_clauses; c++) {
                    int sat = 0;
                    for (int k = 0; k < 3; k++) {
                        int lit = clauses[c][k];
                        int val = assign[lit > 0 ? lit : -lit];
                        if ((lit > 0 && val > 0) || (lit < 0 && val < 0)) { sat = 1; break; }
                    }
                    if (!sat) unsat_idx[u_cnt++] = c;
                }
                if (u_cnt == 0) { solved++; break; }
                int pick_c = unsat_idx[xorshift64() % (uint64_t)u_cnt];
                int pick_lit = clauses[pick_c][xorshift64() % 3];
                int var = pick_lit > 0 ? pick_lit : -pick_lit;
                assign[var] = -assign[var];
            }
            total_flips += flips;
        }
        printf("{\"n_vars\":%d,\"alpha\":%.4f,\"instances\":%d,\"solved\":%d,\"mean_flips\":%.2f}\n",
               n_vars, alpha, instances, solved, (double)total_flips / instances);
        free(clauses); free(assign); free(unsat_idx);
        return 0;
    }
    return 2;
}
"""

def compile_kernel(bin_path: Path) -> None:
    c_path = bin_path.with_suffix(".c")
    src = "#include <string.h>\n" + C_KERNEL
    c_path.write_text(src)
    subprocess.run(["gcc", "-O3", "-Wall", str(c_path), "-lm", "-o", str(bin_path)], check=True)

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=20)
    ap.add_argument("--scale", type=int, default=60)
    ap.add_argument("--out", type=str, required=True)
    args = ap.parse_args()

    raw_params = os.environ.get("PARAMS_JSON", "{}") or "{}"
    try:
        params = json.loads(raw_params)
        if not isinstance(params, dict):
            params = {}
    except Exception:
        params = {}

    preset = str(params.get("preset", "binomial_step_monte_carlo"))
    seed_base = int(params.get("seed", 10000))
    seed = seed_base + args.shard * 7919

    t0 = time.time()
    with tempfile.TemporaryDirectory() as td:
        bin_path = Path(td) / "batch_kernel"
        compile_kernel(bin_path)

        if preset == "binomial_step_monte_carlo":
            n_min = int(params.get("n_min", max(1, args.scale - 6)))
            n_max = int(params.get("n_max", args.scale + 6))
            p_attend = float(params.get("attend_prob", 0.879))
            group_size = int(params.get("group_size", 2))
            unit_rev = float(params.get("unit_value", 1.0))
            step_cost = float(params.get("step_cost", 1.45))
            fixed_cost = float(params.get("fixed_cost", 0.0))
            trials = min(int(params.get("trials_per_shard", 100000)), 1000000)
            proc = subprocess.run(
                [str(bin_path), "binomial_step", str(seed), str(n_min), str(n_max),
                 str(p_attend), str(group_size), str(unit_rev), str(step_cost),
                 str(fixed_cost), str(trials)],
                capture_output=True, text=True, check=True
            )
            payload = {"preset": preset, "trials_per_shard": trials, "curve": json.loads(proc.stdout)}

        elif preset == "poisson_series_mc":
            lam_a = float(params.get("lambda_a", 3.15))
            lam_b = float(params.get("lambda_b", 2.95))
            best_of = int(params.get("best_of", 7))
            b2b_pen = float(params.get("b2b_penalty", 0.06))
            trials = min(int(params.get("trials_per_shard", 250000)), 2000000)
            proc = subprocess.run(
                [str(bin_path), "poisson_series", str(seed), str(lam_a), str(lam_b),
                 str(best_of), str(b2b_pen), str(trials)],
                capture_output=True, text=True, check=True
            )
            payload = {"preset": preset, **json.loads(proc.stdout)}

        else:  # walksat_phase_sweep
            a_min = float(params.get("alpha_min", 3.8))
            a_max = float(params.get("alpha_max", 4.6))
            alpha = a_min + (a_max - a_min) * (args.shard / max(1, args.shards - 1))
            instances = min(int(params.get("instances_per_shard", 40)), 500)
            max_flips = min(int(params.get("max_flips", args.scale * 250)), 500000)
            proc = subprocess.run(
                [str(bin_path), "walksat_sweep", str(seed), str(args.scale),
                 f"{alpha:.4f}", str(instances), str(max_flips)],
                capture_output=True, text=True, check=True
            )
            payload = {"preset": "walksat_phase_sweep", **json.loads(proc.stdout)}

    payload["shard"] = args.shard
    payload["elapsed_sec"] = round(time.time() - t0, 4)
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2))
    print(f"[PYTHON_C_BATCH] Shard {args.shard} ({preset}) complete in {payload['elapsed_sec']}s")

if __name__ == "__main__":
    main()
