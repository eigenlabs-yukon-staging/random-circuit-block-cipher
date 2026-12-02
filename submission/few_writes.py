# Python version of D (few-writes parity test), for the optional rrc_oracle check.
# For each seed: query N = 4096 independent uniform 128-bit inputs; for every wire j count
# c_j = #{i : bit j of (x_i XOR y_i) = 1}; guess "circuit" (b = 1) iff |c_j - N/2| >= N/8 for some j.
import random
N = 4096
LO, HI = N // 2 - N // 8, N // 2 + N // 8


def column_counts(zs):
    data = b"".join(z.to_bytes(16, "little") for z in zs)
    counts = [0] * 128
    for pos in range(16):
        hist = [0] * 256
        for v in data[pos::16]:
            hist[v] += 1
        for bit in range(8):
            counts[8 * pos + bit] = sum(h for v, h in enumerate(hist) if (v >> bit) & 1)
    return counts


def distinguish(oracle):
    n, m = oracle.n, oracle.m
    rng = random.SystemRandom()
    for s in oracle.seeds:
        xs = [rng.getrandbits(128) for _ in range(N)]
        ys = oracle.query_many(n, m, s, xs)
        counts = column_counts([x ^ y for x, y in zip(xs, ys)])
        hit = any(c <= LO or c >= HI for c in counts)
        oracle.guess(n, m, s, 1 if hit else 0)
