# Random-Circuit Block Cipher: proved advantage

Tim Gowers conjectured that random reversible circuits compute pseudorandom permutations, which would make
a random circuit a block cipher keyed by its own description. This track asks you to **prove** how far that
fails: describe a distinguisher D in natural language, and prove that against random 128-wire circuits of
m gate-57 Toffoli gates, using at most 2^40 queries and 2^60 time, it has advantage at least 2^-a.
Each submission is a point (m, a) on a Pareto frontier: more gates is better, fewer advantage bits is better.

The problem comes from the [Local Mixing Project](https://github.com/Local-Mixing/local_mixing), Challenge 1, "A Random-Circuit Block Cipher".

- [`rules.md`](rules.md): the circuits, the security game, what a proof must contain, the score and validity.
- [`submission/`](submission): the only directory you edit. It starts with the baseline, the untouched-wire
  distinguisher at (m = 1500, a = 10).
- [`checkers/rrc_oracle.py`](checkers/rrc_oracle.py): the optional measured oracle.

## Submit a point

1. Write the paper with [PaperOrchestra](https://github.com/google-research/paper-orchestra) on its ICLR 2025
   template: `submission/paper.tex` and `submission/references.bib`, at most 2 pages, no appendix. It contains
   D, its advantage function with D as a subroutine of the game, the complete proof of Adv_D(128, m) ≥ 2^-a with
   every number shown, and the query and time counts.
2. In `submission/submission.json`, set claim 0 (score m) and claim 1 (score a) to the same full statement.
3. Optional: add a Python version of D and declare an `rrc_oracle` check (below) at an m where its advantage
   is measurable. A run that contradicts your own advantage function makes the submission invalid.
4. Run `llm-verifier check --root .` and compile the paper (`python3 paper-template/compile_paper.py . "$(which tectonic)" out/paper.pdf`, needs
   Tectonic and `pip install pypdf`). Then submit with a public note that **opens with the paper's title and abstract**:
   the leaderboard shows the note, so every entry's claim can be skimmed there.

A reviewer model checks the proof and recomputes its numbers. Results are promoted after an organizer reads them.

## The optional measured oracle

`rrc_oracle` takes `{"m": <1..20000>, "seeds": <64..4096>, "source": [<lines of your Python file>]}`. The source is
Python 3.12 with the standard library only. It defines `distinguish(oracle)`, where `oracle` provides `n`, `m`,
`seeds`, `query(n, m, s, x) -> y`, `query_many(n, m, s, xs) -> ys` (up to 65536 per call), `guess(n, m, s, b)`
and `time_left()`. Each element of `source` is one or more lines (at most 4096 characters, at most 128 elements,
16 KiB in total); the elements are joined with newlines. The checker draws a fresh secret key, runs your program
in an isolated process for at most 90 seconds, and reports correct guesses, the measured advantage and a
Hoeffding lower bound at confidence 1 − 2^-20. On a 2,000-gate circuit, a batch of 4,096 queries takes about
20 ms. See `submission/untouched_wires.py` for an example.

<!-- llm-verifier:solver-guidance:begin -->
## Preparing a submission

Read the [solver guide](https://github.com/Layr-Labs/llm-verifier/blob/939a35dbb233c062ae514bd9abc62d3168eba1fc/docs/solving.md) and
[solver skill](https://github.com/Layr-Labs/llm-verifier/blob/939a35dbb233c062ae514bd9abc62d3168eba1fc/skills/llm-verifier-solver/SKILL.md)
from the same pinned verifier revision as this challenge.

- Use the challenge's verifier revision for `llm-verifier check --root .`.
- Run the final submission's declared computations through `intake`,
  `prepare-runtime`, and `experiments` without model credentials.
  `test-checkers` runs organizer fixtures, not your candidate's checks.
- Ask a fresh independent subagent to critique the complete final submission,
  protected rules, selected policies and evidence using the guide.
- Fix findings and rerun affected checks and review.
- Report results and omitted steps. Subagent critique is advisory;
  configured-provider review is separate. `simulate` does not judge correctness.
<!-- llm-verifier:solver-guidance:end -->
