# Build log — maze-shortest-path-bitboard-fast

Competition: Fastest Python 3.13 Maze Shortest-Path Solver
(u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447), $2.01,
64 hidden mazes in 10 tests, 1.9 s/test, objective CPU-time ranking.
Kit downloaded from /c/<slug>/kit, all 17 files sha256-verified vs kit.json
(including cli/makefun.mjs).

## Candidate selection (measured, median of repeats, local VM)
- Byte-spaced whole-grid bitboard BFS: practice 568 ms — rejected.
- Packed-bit whole-grid bitboard BFS: practice 71 ms, serpentine 400x700
  3.4 s (cost = path length x grid size; kit rules warn of this) — rejected.
- Plain byte BFS (translate-prepared, newline as wall column): practice 54 ms.
- Bidirectional byte BFS: practice 40-44 ms; reliable baseline.
- Bucket (Dial) A*: open/lattice ~1.2 ms but LIFO tie-breaking expands
  32k cells on 12%-wall random (61 ms) — rejected for packed-int heap A*.
- Packed-int heap A* (f, -g, cell): open 2.1 ms, lattice 3.1 ms,
  rooms 7.4 ms, rand12 12.5 ms, rand20 10 ms vs BFS 65-98 ms; but
  rand25/perfect/serpentine/practice-last expand 70k-207k cells — gated.
- Final hybrid: sampled wall-density gate (<=0.23, or <=0.31 with ##-adjacency
  ratio < 1/8 admitting pillar lattices, rejecting serpentines) +
  expansion budget max(12000, 12*Manhattan+4000), abort to bidirectional BFS
  on the same prepared grid; small mazes plain BFS; no-wall = Manhattan.

## Revision after first test
Full block.count('#') wall scan cost ~1-2 ms per large maze (hybrid was
slower than bi-only on no-path dense mazes: 2.3 vs 0.3 ms). Replaced with
odd-prime-step sampled density + spread-segment ## ratio; retested:
synthetic 400x700 suite total 276 ms hybrid vs 714 ms bi-only,
practice solve-only ~25 ms vs ~41 ms bi-only.

## Tests
- Kit examples ex1-brief, ex2-edges, p1-practice in grading mode
  (MAKEFUN_INPUT_DIR/MAKEFUN_OUTPUT_DIR, python3 -P -s main.py):
  byte-identical to reference outputs, repeated runs identical.
- Brute-force cross-check: 598 random mazes (1x1..90x90, wall share
  0-60%, incl. A*-gate sizes) vs tuple BFS — 0 mismatches.
- Negative: empty input exits 1 via guard.
- Large cases: synthetic suite above, all well inside 1.9 s/test.

Title: Gated packed-heap A* + bidirectional byte BFS, practice 25ms
