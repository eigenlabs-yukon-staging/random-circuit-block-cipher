"""Organizer-owned checker for the Random-Circuit Block Cipher challenge.

It runs a submitted distinguisher against the real-or-random oracle and measures
its advantage.  The distinguisher is untrusted Python; it runs in a separate
child process and talks to this process only through a pipe.  This process
draws a fresh secret key from os.urandom *after* the child has started, marks
itself non-dumpable (so a same-uid child cannot read its memory or file
descriptors through /proc or ptrace), and for every query computes BOTH the
random-circuit output and the PRF output, so response timing does
not depend on the hidden bit.

Experiment, for each seed s in 0..T-1 (n = 128 wires, m gates):
  b_s   = one bit of BLAKE2b keyed with k over ("bit", n, m, s)
  C_s   = n-wire, m-gate random reversible circuit; every gate is the gate-57
          Toffoli  wire[a] ^= (wire[b] OR NOT wire[c])  with a, b, c distinct and
          uniform, drawn from a BLAKE2b-keyed stream over ("circuit", n, m, s)
  F     = PRF: the first n bits of BLAKE2b keyed with k over ("prf", n, m, s, x)
  query(s, x) returns C_s(x) if b_s = 1, else F(k, n||m||s||x)
This follows the challenge's security game, read with two repairs: the hidden
bit is keyed (H(k||n||m||s); an unkeyed H(n||m||s) would be public) and the PRF
takes x as input (F(k, n||m||s) alone would ignore the query).
The distinguisher calls guess(s, bit) at most once per seed; a missing guess
counts as wrong.  advantage = 2 * correct / T - 1, and the reported lower bound
subtracts the one-sided Hoeffding deviation at confidence 1 - 2^-20.
The check passes when that lower bound is greater than 0.
"""
import ctypes
import hashlib
import json
import math
import os
import select
import subprocess
import sys
import time

N = 128
MASK = (1 << N) - 1
LOG_INV_DELTA = 20 * math.log(2)          # delta = 2^-20
CHILD_SECONDS = 90.0                      # wall budget for the distinguisher, oracle time included
MAX_BATCH = 65536
MAX_LINE = 16 * 1024 * 1024
MAX_QUERIES = 50_000_000
CACHE = 64                                # circuits kept in memory; older ones are re-derived from k

HARNESS = r'''
import json, os, sys, time
_pin = os.fdopen(os.dup(0), "rb", buffering=0)
_pout = os.fdopen(os.dup(1), "wb", buffering=0)
_null = os.open(os.devnull, os.O_RDONLY); os.dup2(_null, 0); os.dup2(2, 1)
sys.stdin = open(os.devnull); sys.stdout = sys.stderr
_buf = b""
def _readline():
    global _buf
    while b"\n" not in _buf:
        chunk = _pin.read(1 << 20)
        if not chunk:
            raise SystemExit(0)
        _buf += chunk
    line, _, _buf = _buf.partition(b"\n")
    return json.loads(line)
def _send(obj):
    _pout.write(json.dumps(obj, separators=(",", ":")).encode() + b"\n")
_setup = _readline()
_start = time.monotonic()
class Oracle:
    """The only interface to the experiment.  query/guess follow the challenge's API,
    query(n, m, s, x) -> y and guess(n, m, s, b); n and m must be this run's values."""
    n = _setup["n"]; m = _setup["m"]; seeds = list(range(_setup["seeds"]))
    def _nm(self, n, m):
        if (n, m) != (self.n, self.m):
            raise ValueError(f"this run is n={self.n}, m={self.m}")
    def query(self, n, m, s, x):
        return self.query_many(n, m, s, [x])[0]
    def query_many(self, n, m, s, xs):
        self._nm(n, m)
        _send({"op": "q", "s": s, "x": list(xs)})
        r = _readline()
        if "error" in r:
            raise RuntimeError(r["error"])
        return r["y"]
    def guess(self, n, m, s, b):
        self._nm(n, m)
        _send({"op": "g", "s": s, "b": int(b)})
        r = _readline()
        if "error" in r:
            raise RuntimeError(r["error"])
    def time_left(self):
        return _setup["budget"] - (time.monotonic() - _start)
_ns = {"__name__": "distinguisher"}
exec(compile(_setup["source"], "distinguisher.py", "exec"), _ns)
_ns["distinguish"](Oracle())
_send({"op": "done"})
'''


def emit(**fields):
    base = {"passed": False, "n": N, "m": 0, "seeds": 0, "answered": 0, "correct": 0,
            "queries": 0, "advantage": 0.0, "advantage_lower_bound": -1.0, "gates": 0,
            "seconds": 0.0, "message": ""}
    base.update(fields)
    base["message"] = base["message"][:480]
    print(json.dumps(base))
    sys.exit(0)


def make_non_dumpable():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl(4, 0, 0, 0, 0)               # PR_SET_DUMPABLE = 4
    return libc.prctl(3, 0, 0, 0, 0) == 0   # PR_GET_DUMPABLE = 3


class Stream:
    """Keyed BLAKE2b counter-mode byte stream."""
    def __init__(self, key, label):
        self.key, self.label, self.ctr, self.buf = key, label, 0, b""

    def bits(self, k):
        need = (k + 7) // 8
        while len(self.buf) < need:
            self.buf += hashlib.blake2b(self.label + self.ctr.to_bytes(8, "big"), key=self.key).digest()
            self.ctr += 1
        out, self.buf = self.buf[:need], self.buf[need:]
        return int.from_bytes(out, "big") & ((1 << k) - 1)

    def below(self, bound):
        k = bound.bit_length()
        while True:
            v = self.bits(k)
            if v < bound:
                return v


def label(kind, m, s):
    return f"{kind}|{N}|{m}|{s}|".encode()


def sample_gates(key, m, s):
    st = Stream(key, label("circuit", m, s))
    gates = []
    for _ in range(m):
        a = st.below(N)
        b = st.below(N - 1); b += b >= a
        lo, hi = min(a, b), max(a, b)
        c = st.below(N - 2); c += c >= lo; c += c >= hi
        gates.append((a, b, c))
    return gates


def eval_one(gates, x):
    for a, b, c in gates:
        if (x >> b) & 1 or not (x >> c) & 1:
            x ^= 1 << a
    return x


def eval_many(gates, xs):
    if len(xs) < 48:
        return [eval_one(gates, x) for x in xs]
    width = len(xs)
    full = (1 << width) - 1
    rows = [format(x, "0128b") for x in xs]                 # row i, char j = bit 127-j of xs[i]
    w = [int("".join(col)[::-1], 2) for col in zip(*rows)]  # w[j]: bit i = bit 127-j of xs[i]
    w.reverse()                                             # w[j]: bit i = bit j of xs[i]
    for a, b, c in gates:
        w[a] ^= w[b] | (full ^ w[c])
    cols = [format(v, f"0{width}b") for v in reversed(w)]   # col for bit 127..0, char = input width-1-i
    return [int("".join(r), 2) for r in zip(*cols)][::-1]


def prf(key, prefix, x):
    return int.from_bytes(hashlib.blake2b(prefix + x.to_bytes(N // 8, "big"), key=key,
                                          digest_size=N // 8).digest(), "big")


def main():
    started = time.monotonic()
    inputs = json.load(sys.stdin)
    m, seeds = inputs["m"], inputs["seeds"]
    source = "\n".join(inputs["source"])
    if not make_non_dumpable():
        emit(m=m, seeds=seeds, message="oracle could not protect its key (prctl failed); nothing measured")
    child = subprocess.Popen([sys.executable, "-I", "-S", "-c", HARNESS],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env={"PATH": "/usr/local/bin:/usr/bin:/bin"}, cwd="/tmp", close_fds=True)
    key = os.urandom(32)                    # drawn after the child exists; never sent anywhere
    bits, circuits, ideals, guesses = {}, {}, {}, {}

    def ensure(s):
        if s not in bits:
            bits[s] = hashlib.blake2b(label("bit", m, s), key=key).digest()[0] & 1
            ideals[s] = label("prf", m, s)
        if s not in circuits:
            if len(circuits) >= CACHE:
                circuits.pop(next(iter(circuits)))
            circuits[s] = sample_gates(key, m, s)

    child.stdin.write(json.dumps({"n": N, "m": m, "seeds": seeds, "budget": CHILD_SECONDS,
                                  "source": source}).encode() + b"\n")
    child.stdin.flush()
    deadline = time.monotonic() + CHILD_SECONDS
    queries, buf, note, out_fd = 0, b"", "", child.stdout.fileno()
    while True:
        while b"\n" not in buf:
            left = deadline - time.monotonic()
            if left <= 0:
                note = "time budget reached"
                break
            ready, _, _ = select.select([out_fd], [], [], left)
            if not ready:
                continue
            chunk = os.read(out_fd, 1 << 20)
            if not chunk:
                note = "distinguisher exited"
                break
            buf += chunk
            if len(buf) > MAX_LINE:
                note = "message too large"
                break
        if b"\n" not in buf:
            break
        line, _, buf = buf.partition(b"\n")
        try:
            msg = json.loads(line)
            op = msg["op"]
        except Exception:
            note = "malformed message"
            break
        if op == "done":
            note = "distinguisher finished"
            break
        s = msg.get("s")
        if type(s) is not int or not 0 <= s < seeds:
            reply = {"error": "unknown seed"}
        elif op == "q":
            xs = msg.get("x")
            if (type(xs) is not list or not 1 <= len(xs) <= MAX_BATCH
                    or any(type(x) is not int or not 0 <= x <= MASK for x in xs)):
                reply = {"error": "x must be a list of 1..65536 integers in [0, 2^128)"}
            elif queries + len(xs) > MAX_QUERIES:
                reply = {"error": "query cap reached"}
            else:
                ensure(s)
                real = eval_many(circuits[s], xs)               # both branches always computed
                ideal = [prf(key, ideals[s], x) for x in xs]
                queries += len(xs)
                reply = {"y": real if bits[s] else ideal}
        elif op == "g":
            if msg.get("b") not in (0, 1):
                reply = {"error": "b must be 0 or 1"}
            else:
                guesses.setdefault(s, msg["b"])               # first guess per seed counts
                reply = {"ok": True}
        else:
            reply = {"error": "unknown op"}
        try:
            child.stdin.write(json.dumps(reply, separators=(",", ":")).encode() + b"\n")
            child.stdin.flush()
        except (BrokenPipeError, OSError):
            note = "distinguisher closed its pipe"
            break
    child.kill()
    try:
        _, err = child.communicate(timeout=5)
    except Exception:
        err = b""
    for s in guesses:
        if s not in bits:
            bits[s] = hashlib.blake2b(label("bit", m, s), key=key).digest()[0] & 1
    correct = sum(1 for s, g in guesses.items() if g == bits[s])
    adv = 2 * correct / seeds - 1
    lb = 2 * (correct / seeds - math.sqrt(LOG_INV_DELTA / (2 * seeds))) - 1
    passed = lb > 0
    tail = err.decode("utf-8", "replace").strip().splitlines()[-1:] if err else []
    msg = note + ("; stderr: " + tail[0] if tail and not passed else "")
    emit(passed=passed, m=m, seeds=seeds, answered=len(guesses), correct=correct, queries=queries,
         advantage=round(adv, 6), advantage_lower_bound=round(max(lb, -1.0), 6),
         gates=m if passed else 0, seconds=round(time.monotonic() - started, 3), message=msg)


main()
