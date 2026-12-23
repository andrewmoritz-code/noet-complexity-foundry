#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

/*
 * Noet Complexity Foundry — Bare-Metal Bitboard & Orbit-Sieve Engine (mcsp_foundry.c)
 *
 * Modes:
 *   --mode 4bit [out.json]        : Exact 4-bit NPN Orbit Sieve (65,536 -> 222 orbits) + discrete gauges
 *   --mode 5bit-sieve [out.csv]   : Full 2^32 (4,294,967,296 -> 616,126 orbits) 512 MiB Bitset Sieve
 *   --mode 5bit-shard <id> <tot>  : Sharded 5-bit canonical range check for GitHub Actions matrix workers
 */

/* Fast register-level variable swaps for 5-bit truth tables (uint32_t) */
static inline uint32_t swap5_01(uint32_t t) {
    uint32_t m = 0x22222222u; /* bit0=0, bit1=1 */
    uint32_t d = ((t >> 1) ^ t) & m;
    return t ^ d ^ (d << 1);
}
static inline uint32_t swap5_12(uint32_t t) {
    uint32_t m = 0x0C0C0C0Cu; /* bit1=0, bit2=1 */
    uint32_t d = ((t >> 2) ^ t) & m;
    return t ^ d ^ (d << 2);
}
static inline uint32_t swap5_23(uint32_t t) {
    uint32_t m = 0x00F000F0u; /* bit2=0, bit3=1 */
    uint32_t d = ((t >> 4) ^ t) & m;
    return t ^ d ^ (d << 4);
}
static inline uint32_t swap5_34(uint32_t t) {
    uint32_t m = 0x0000FF00u; /* bit3=0, bit4=1 */
    uint32_t d = ((t >> 8) ^ t) & m;
    return t ^ d ^ (d << 8);
}

static inline uint32_t negate5(uint32_t t, int mask) {
    if (mask & 1)  t = ((t & 0x55555555u) << 1)  | ((t & 0xAAAAAAAAu) >> 1);
    if (mask & 2)  t = ((t & 0x33333333u) << 2)  | ((t & 0xCCCCCCCCu) >> 2);
    if (mask & 4)  t = ((t & 0x0F0F0F0Fu) << 4)  | ((t & 0xF0F0F0F0u) >> 4);
    if (mask & 8)  t = ((t & 0x00FF00FFu) << 8)  | ((t & 0xFF00FF00u) >> 8);
    if (mask & 16) t = ((t & 0x0000FFFFu) << 16) | ((t & 0xFFFF0000u) >> 16);
    return t;
}

/* Precompute permutation action via fast transposition chains for all 120 S_5 permutations */
static int perm_seq5[120][12];
static int perm_seq_len5[120];

static void init_s5_chains(void) {
    int p[5], tmp[5];
    int idx = 0;
    for (int a = 0; a < 5; a++)
    for (int b = 0; b < 5; b++) if (b != a)
    for (int c = 0; c < 5; c++) if (c != a && c != b)
    for (int d = 0; d < 5; d++) if (d != a && d != b && d != c) {
        int e = 10 - a - b - c - d;
        p[0] = a; p[1] = b; p[2] = c; p[3] = d; p[4] = e;
        /* Decompose into adjacent swaps via bubble sort on inverse */
        for (int i = 0; i < 5; i++) tmp[i] = i;
        int len = 0;
        for (int target_pos = 0; target_pos < 5; target_pos++) {
            int want = p[target_pos];
            int cur = target_pos;
            while (tmp[cur] != want) cur++;
            while (cur > target_pos) {
                perm_seq5[idx][len++] = cur - 1; /* adjacent swap (cur-1, cur) */
                int s = tmp[cur]; tmp[cur] = tmp[cur - 1]; tmp[cur - 1] = s;
                cur--;
            }
        }
        perm_seq_len5[idx] = len;
        idx++;
    }
}

static inline uint32_t apply_perm5(uint32_t t, int p_idx) {
    int len = perm_seq_len5[p_idx];
    for (int k = 0; k < len; k++) {
        switch (perm_seq5[p_idx][k]) {
            case 0: t = swap5_01(t); break;
            case 1: t = swap5_12(t); break;
            case 2: t = swap5_23(t); break;
            case 3: t = swap5_34(t); break;
        }
    }
    return t;
}

/* 4-bit Orbit Sieve + Discrete Nechiporuk Partition Gauge */
static int influence4_x8(uint16_t tt) {
    int flips = 0;
    for (int x = 0; x < 16; x++) {
        int fx = (tt >> x) & 1;
        for (int b = 0; b < 4; b++) {
            if (fx != ((tt >> (x ^ (1 << b))) & 1)) flips++;
        }
    }
    return flips / 2;
}

static int partition_subfuncs4(uint16_t tt) {
    int splits[3][2] = {{0,1}, {0,2}, {0,3}};
    int others[3][2] = {{2,3}, {1,3}, {1,2}};
    int total_distinct = 0;
    for (int s = 0; s < 3; s++) {
        int seen = 0;
        for (int a = 0; a < 4; a++) {
            int sub = 0;
            for (int b = 0; b < 4; b++) {
                int x = (((a & 1) << splits[s][0]) | (((a >> 1) & 1) << splits[s][1]) |
                         ((b & 1) << others[s][0]) | (((b >> 1) & 1) << others[s][1]));
                sub |= (((tt >> x) & 1) << b);
            }
            seen |= (1 << sub);
        }
        for (int k = 0; k < 16; k++) if ((seen >> k) & 1) total_distinct++;
    }
    return total_distinct;
}

static int run_4bit_sieve(const char *out_json) {
    init_s5_chains();
    uint8_t *visited = (uint8_t *)calloc(65536, 1);
    int orbits = 0;
    FILE *fp = fopen(out_json, "w");
    if (!fp) return 1;
    fprintf(fp, "{\n  \"n_bits\": 4,\n  \"total_functions\": 65536,\n  \"orbits\": [\n");

    for (int tt = 0; tt < 65536; tt++) {
        if (visited[tt]) continue;
        /* Lift 4-bit tt into 5-bit independent of x4: duplicate 16 bits into upper 16 bits */
        uint32_t tt32 = ((uint32_t)tt) | (((uint32_t)tt) << 16);
        int member_cnt = 0;
        /* Only use the 24 permutations fixing variable 4 */
        for (int p = 0; p < 120; p++) {
            uint32_t pt = apply_perm5(tt32, p);
            if ((pt & 0xFFFFu) != (pt >> 16)) continue; /* skips perms moving x4 */
            uint16_t base16 = (uint16_t)(pt & 0xFFFFu);
            for (int neg = 0; neg < 16; neg++) {
                uint16_t xf = (uint16_t)(negate5((uint32_t)base16, neg) & 0xFFFFu);
                if (!visited[xf]) { visited[xf] = 1; member_cnt++; }
                uint16_t inv = (uint16_t)(~xf);
                if (!visited[inv]) { visited[inv] = 1; member_cnt++; }
            }
        }
        if (orbits > 0) fprintf(fp, ",\n");
        fprintf(fp, "    {\"id\": %d, \"canon_hex\": \"0x%04X\", \"orbit_size\": %d, \"influence\": %.3f, \"nechiporuk_2v2\": %d}",
                orbits, tt, member_cnt, influence4_x8((uint16_t)tt) / 8.0, partition_subfuncs4((uint16_t)tt));
        orbits++;
    }
    fprintf(fp, "\n  ],\n  \"npn_orbit_count\": %d\n}\n", orbits);
    fclose(fp);
    free(visited);
    printf("[4-BIT SIEVE] Exact NPN orbits: %d (covering all 65,536 functions)\n", orbits);
    return 0;
}

/* Full 5-Bit (2^32 = 4,294,967,296 -> 616,126 orbits) 512 MiB Bitset Sieve */
static int run_5bit_full_sieve(const char *out_csv, uint64_t limit_tt) {
    init_s5_chains();
    /* 2^32 bits = 512 MiB */
    size_t words = (1ULL << 26);
    uint64_t *visited = (uint64_t *)calloc(words, sizeof(uint64_t));
    if (!visited) {
        fprintf(stderr, "Failed to allocate 512 MiB bitset.\n");
        return 1;
    }
    FILE *fp = fopen(out_csv, "w");
    if (fp) fprintf(fp, "orbit_id,canon_hex,orbit_size\n");

    clock_t t0 = clock();
    uint64_t orbits = 0;
    uint64_t max_scan = (limit_tt > 0 && limit_tt < (1ULL << 32)) ? limit_tt : (1ULL << 32);

    for (uint64_t tt64 = 0; tt64 < max_scan; tt64++) {
        uint32_t tt = (uint32_t)tt64;
        if (visited[tt >> 6] & (1ULL << (tt & 63))) continue;

        int member_cnt = 0;
        for (int p = 0; p < 120; p++) {
            uint32_t pt = apply_perm5(tt, p);
            for (int neg = 0; neg < 32; neg++) {
                uint32_t xf = negate5(pt, neg);
                uint64_t m1 = 1ULL << (xf & 63);
                if (!(visited[xf >> 6] & m1)) {
                    visited[xf >> 6] |= m1;
                    member_cnt++;
                }
                uint32_t inv = ~xf;
                uint64_t m2 = 1ULL << (inv & 63);
                if (!(visited[inv >> 6] & m2)) {
                    visited[inv >> 6] |= m2;
                    member_cnt++;
                }
            }
        }
        if (fp) fprintf(fp, "%llu,0x%08X,%d\n", (unsigned long long)orbits, tt, member_cnt);
        orbits++;
    }
    double sec = (double)(clock() - t0) / CLOCKS_PER_SEC;
    if (fp) fclose(fp);
    free(visited);
    printf("[5-BIT SIEVE] Scanned %llu tables in %.3fs -> discovered %llu canonical NPN orbits.\n",
           (unsigned long long)max_scan, sec, (unsigned long long)orbits);
    return 0;
}

int main(int argc, char **argv) {
    if (argc >= 3 && strcmp(argv[1], "--mode") == 0 && strcmp(argv[2], "4bit") == 0) {
        return run_4bit_sieve(argc >= 4 ? argv[3] : "orbits_4bit.json");
    }
    if (argc >= 3 && strcmp(argv[1], "--mode") == 0 && strcmp(argv[2], "5bit-sieve") == 0) {
        const char *out = (argc >= 4) ? argv[3] : "orbits_5bit.csv";
        uint64_t lim = (argc >= 5) ? strtoull(argv[4], NULL, 0) : 0;
        return run_5bit_full_sieve(out, lim);
    }
    printf("Usage:\n  %s --mode 4bit [out.json]\n  %s --mode 5bit-sieve [out.csv] [optional_max_tt]\n", argv[0]);
    return 0;
}
