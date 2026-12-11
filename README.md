# Shortest Path Blitz: Fastest Solver Wins

![competition](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)
![rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/ifulchina-ops/shortest-path-blitz/rank.svg)
![reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/ifulchina-ops/shortest-path-blitz/reward.svg)

Bounty: https://make.fun/c/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6

A Python 3.13 shortest-path solver for large sparse directed graphs with
non-negative integer weights (0 to 10^12). It reads the single case file in
`/input` and writes one answer per query to `/output`: the exact minimum
total weight from `s` to `t`, or `-1` when `t` is unreachable.

## How it works

- **Fast parse:** the input bytes are turned into a JSON array (spaces and
  newlines become commas) and parsed by the C scanner in `_json`, which
  builds the integer list about twice as fast as `map(int, data.split())`
  at the largest sizes. A length check guards the fast path; anything
  unexpected falls back to the plain split parse.
- **Packed edges and packed distances:** adjacency lists hold single
  integers `(w << 15) | v`. A heap entry for distance `d` at node `u` is
  `(d << 15) | u`, so relaxing an edge is one addition, and the stored
  best entry per node doubles as the stale-entry test. Generation stamps
  avoid clearing the distance arrays between searches.
- **One search per source:** queries are grouped by source through an
  array indexed by source id, duplicate targets share one search,
  `s == t` answers `0` immediately, and unreachable targets keep a preset
  `-1`. With no edges at all (`M = 0`) the answers are written directly.
- **Small integer weights (max edge weight at most 128):** Dial's bucket
  search over a circular bucket array — pushes and pops are list appends
  and pops instead of heap sifts — with a scan guard that falls back to
  the heap search if distances run unexpectedly far.
- **Few targets (1–2), larger weights:** bidirectional Dijkstra over
  forward and reverse adjacency, expanding the smaller frontier top and
  stopping when the two tops meet the best path found. Because the tests
  bound forward reach but not reverse reach, the backward expansion is
  capped relative to the forward work; past the cap the search finishes
  forward-only, which keeps unreachable-target cases fast.
- **Many targets:** a single forward Dijkstra that stops as soon as every
  target of that source has settled.
- The cyclic garbage collector is disabled (the structures are acyclic
  and short-lived) and the process exits with `os._exit` after the output
  is written, skipping interpreter teardown.
- Exact integer arithmetic throughout (Python ints), so 10^12 weights and
  path sums past 2^53 stay exact.

## Verification

- All four public kit cases pass byte-for-byte (`ex1-brief`, `ex2-edges`,
  `ex3-single`, `p1-practice`).
- 346 generated cases (zero weights and zero cycles, self-loops, parallel
  edges, unreachable targets, `s == t`, repeated queries, 10^12 weights
  with answers past 2^53, `M = 0`, `N = 1`, 50,000 queries from few and
  from many sources, lines and grids) match an independent reference
  Dijkstra and the previous entry exactly, with zero mismatches.
- On local suites mimicking the hidden-test regimes, this version runs
  about 1.3x faster in total than the previous entry (about 1.95x on the
  many-ties regime, where the bucket search applies), with no regime
  slower.

## License

0BSD — see `LICENSE`.
