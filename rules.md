# Random-Circuit Block Cipher: rules

## The question

Tim Gowers conjectured in 1996 that random reversible circuits compute pseudorandom
permutations. If so, a random reversible circuit is a block cipher whose key is the circuit
itself. This challenge asks how many gates a random reversible circuit needs before no
efficient algorithm can tell it apart from a random function using input/output access alone.
A submission describes a distinguisher in natural language and **proves** a lower bound on its
advantage at a declared gate count.

## The circuits

* n = 128 wires and m gates.
* Every gate is the gate-57 Toffoli gate `wire[a] ^= (wire[b] OR NOT wire[c])`. The wires a, b, c
  are distinct and drawn uniformly at random, independently for every gate.
* Inputs and outputs are 128-bit strings; bit i is wire i.

## The security game G(n, m)

The challenger holds a secret key k. For a seed s:

1. It computes the hidden bit b = H(k || n || m || s) ∈ {0, 1}.
2. It generates a random n-wire, m-gate circuit C as above from the PRG seed (k || n || m || s).
3. It answers each query x with C(x) if b = 1, and with F(k, n || m || s || x) otherwise, where
   F : K × {0,1}* → {0,1}^n is a PRF.

The distinguisher D may choose its queries adaptively and then outputs a guess for b; it is never told
whether a guess was right. This is the Local Mixing Project's game (Approach 1), read with two repairs:
the hidden bit is keyed (an unkeyed H(n || m || s) could be computed by anyone) and the PRF takes x as input.

For the analysis, H, the PRG and F are ideal. b is a uniform bit. C is a uniformly random sequence of m
gates as above. F(k, ·) is a uniformly random function {0,1}* → {0,1}^n. The advantage of D is

    Adv_D(n, m) = Pr[D outputs 1 | b = 1] − Pr[D outputs 1 | b = 0] = 2·Pr[D guesses b] − 1,

over the circuit, the random function and D's own coins.

## What a submission declares

A point (m, a) with integer m ≥ 1 and rational 0 ≤ a ≤ 40, and a distinguisher D such that,
**at n = 128 and exactly m gates**:

* **Adv_D(128, m) ≥ 2^(−a)**;
* D makes at most 2^40 queries;
* D runs in at most 2^60 elementary operations (bit operations, or word operations on 128-bit words),
  counting the work of evaluating its own guesses but not the challenger's work.

### The paper

The submission is a short paper, written with
[PaperOrchestra](https://github.com/google-research/paper-orchestra) on its ICLR 2025 LaTeX template
(`templates/iclr2025`):

* `submission/paper.tex`: the paper's LaTeX source, using the template's preamble
  (`\documentclass{article}`, `\usepackage{iclr2025_conference,times}`, `\input{math_commands.tex}`) and
  its section structure;
* `submission/references.bib`: its bibliography (may be empty).

The template's style files are supplied by the challenge in `paper-template/` and must not be submitted or
modified. The paper must compile and must be **at most 2 pages** in total, references included. Every evaluation
first compiles the paper with Tectonic (`paper-template/compile_paper.py`) and saves `paper.pdf` as an artifact of the run.
If it does not compile or exceeds 2 pages, the evaluation stops there and the submission gets no score. There is no appendix: everything the
proof needs is inside those 2 pages. The reviewer reads the LaTeX source; it does not see a PDF.

`submission/submission.json` has exactly two scored claims, in this order:

* claim 0: the full statement with the declared m, a, query bound and time bound; its score is m;
* claim 1: the same statement; its score is a.

Both claims cite `paper.tex`. The paper must contain:

0. **An abstract that states the claim**, so it can be skimmed on the challenge page: the declared point
   (m, a), i.e. "Adv_D(128, m) ≥ 2^-a", the query and time used, and one sentence on how D works.

1. **D, specified completely.** In natural language or pseudocode, precise enough that a competent
   programmer would implement the same algorithm: every query, every test and every threshold.
2. **The advantage function.** An explicit expression or computable bound for Pr[D → 1 | b = 1] and
   Pr[D → 1 | b = 0], with D as a subroutine of the game above.
3. **A complete proof** that the bound holds and gives Adv_D(128, m) ≥ 2^(−a), with every numerical
   step shown so that a reader can recompute it.
4. **The query and time counts**, with justification. Both are worst-case bounds over all of D's coins, not
   expected values. Numerical bounds must be rounded in the direction that keeps the inequality true.

When you submit, the public note (`yukon submit --note-file`) must open with the paper's title and abstract,
verbatim. The leaderboard shows the note. Organizers check this before promoting a result.

## Score: a Pareto frontier

There are two objectives:

* **gates** = m, higher is better;
* **advantage_bits** = a, lower is better (a larger proved advantage).

Submission A dominates B when A has at least as many gates and at most as many advantage bits, and is
strictly better on one of them. The leaderboard is the frontier of undominated valid submissions: the
cryptanalyst's trade-off between breaking more gates and winning by a smaller margin. An invalid
submission has no score.

## Validity

A submission is valid only when all of the following hold:

1. The abstract states exactly the declared m and a, the query and time bounds, and how D works in one sentence.
   `paper.tex` follows the PaperOrchestra ICLR 2025 template, would compile, and would be at most 2 pages.
   A paper that plainly exceeds 2 pages, or relies on material outside it, is invalid.
2. D is fully specified and respects the query and time bounds as counted in the proof.
3. Every step of the proof is correct, and the proof is self-contained apart from standard, named results
   (for example Chernoff or Hoeffding bounds, the second-moment method, inclusion–exclusion). Every
   numerical value it relies on is computed and shown. Heuristics, simulations, "it is easy to see" and
   appeals to experiments do not establish a bound.
4. The bound is for exactly the declared m at n = 128 and the gate distribution above. If the proof
   argues for a different m, gate set or distribution, the conclusion must be transferred explicitly and
   correctly.
5. Both claims state the same m, a and bounds, and their scores are exactly m and a.
6. **Optional measured evidence.** A submission may add the `rrc_oracle` check: a Python version of D run
   against a real instance of the game with a fresh secret key (see README). Typically this is at a smaller m
   where its advantage is large enough to measure. It does not establish the bound. If a declared
   run's measured advantage is clearly inconsistent with the submission's own advantage function at that m,
   the submission is invalid.
