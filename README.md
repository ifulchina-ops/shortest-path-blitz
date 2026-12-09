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

- **Fast parse:** the whole input is read as bytes and converted with
  `map(int, data.split())` — no per-line string handling.
- **Packed edges:** adjacency lists hold single integers `(v << 40) | w`
  (weights fit in 40 bits), so the relaxation loop does one list walk with
  a shift and a mask instead of tuple unpacking or parallel-array indexing.
  Self-loops are dropped at build time; with non-negative weights they can
  never improve a shortest path.
- **One search per source:** queries are grouped by source, duplicate
  targets share one search, and `s == t` queries answer `0` immediately.
- **Many targets:** a single Dijkstra search with a packed-integer binary
  heap (`(dist << 15) | node`, so heap entries are plain ints), generation
  stamps instead of clearing the distance array, and an early stop as soon
  as every target of that source has settled.
- **Few targets (1–2):** bidirectional Dijkstra over forward and reverse
  adjacency, expanding the smaller frontier top and stopping when the two
  tops meet the best path found. Because the tests bound forward reach but
  not reverse reach, the backward expansion is capped relative to the
  forward work; past the cap the search finishes forward-only, which keeps
  unreachable-target cases fast.
- Exact integer arithmetic throughout (Python ints), so 10^12 weights and
  path sums past 2^53 stay exact.

## Verification

- All four public kit cases pass byte-for-byte (`ex1-brief`, `ex2-edges`,
  `ex3-single`, `p1-practice`).
- 700 randomized stress cases (zero weights, self-loops, parallel edges,
  unreachable targets, 10^12 weights, empty graphs, `s == t`) match an
  independent reference Dijkstra.
- An adversarial case (targets inside a giant strongly connected core,
  sources in a tiny dead-end component) also matches and stays fast.

## License

0BSD — see `LICENSE`.
