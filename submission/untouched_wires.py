# Python version of the baseline distinguisher D (untouched-wire test), for the optional rrc_oracle check.
# For each seed: query 64 distinct random inputs; guess "circuit" (b = 1) if some wire j has
# output bit j == input bit j on all of them.
import random

Q = 64


def distinguish(oracle):
    n, m = oracle.n, oracle.m
    rng = random.Random()
    for s in oracle.seeds:
        xs = set()
        while len(xs) < Q:
            xs.add(rng.getrandbits(n))
        xs = list(xs)
        ys = oracle.query_many(n, m, s, xs)
        agree = (1 << n) - 1
        for x, y in zip(xs, ys):
            agree &= ~(x ^ y)
        oracle.guess(n, m, s, 1 if agree else 0)
