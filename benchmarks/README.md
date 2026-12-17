# Supersphere benchmark: 16/16 optimal plans on complete explicit state graphs

**Result:** Supersphere, accessed through its MCP tools `supersphere_plan` and `supersphere_analyze_domain`, returned optimal step-count plans on **16 of 16** classic planning tasks. Each task was given as a complete, explicit graph of legal state transitions. The set includes:

- **Tower of Hanoi, 9 disks:** 511 moves (the known minimum, 2^9 - 1), on a graph of 19,683 states and 59,046 transitions.
- **8-puzzle, hardest instance `867254301`:** 31 moves (the known maximum distance of the 8-puzzle), on the full graph of 181,440 states and 483,840 transitions.

Planner source: [SupersphereEngine MCP Server](https://github.com/supersfera-online/1)

## Results

All numbers come from `data/summary_fair.json`. "Plan time" is the wall-clock time of the `supersphere_plan` call.

| Task | States | Transitions | Found moves | Known minimum | Plan time (s) |
|---|---:|---:|---:|---:|---:|
| Tower of Hanoi, 3 disks | 27 | 78 | 7 | 7 | 1.018 |
| Tower of Hanoi, 4 disks | 81 | 240 | 15 | 15 | 0.864 |
| Tower of Hanoi, 5 disks | 243 | 726 | 31 | 31 | 0.900 |
| Tower of Hanoi, 6 disks | 729 | 2,184 | 63 | 63 | 1.027 |
| Tower of Hanoi, 7 disks | 2,187 | 6,558 | 127 | 127 | 1.338 |
| Tower of Hanoi, 8 disks | 6,561 | 19,680 | 255 | 255 | 5.039 |
| Tower of Hanoi, 9 disks | 19,683 | 59,046 | 511 | 511 | 68.004 |
| Frogs and toads (3 + 3) | 72 | 88 | 15 | 15 | 0.834 |
| Wolf, goat and cabbage | 10 | 20 | 7 | 7 | 0.830 |
| Missionaries and cannibals | 16 | 34 | 11 | 11 | 0.931 |
| Water jugs (3 L and 5 L) | 16 | 58 | 6 | 6 | 0.827 |
| Monkey and bananas | 24 | 61 | 4 | 4 | 0.842 |
| Grid 4x4 | 16 | 48 | 6 | 6 | 0.933 |
| 8-puzzle, easy instance | 181,440 | 483,840 | 2 | 2 (BFS) | 7.844 |
| 8-puzzle, hardest instance `867254301` | 181,440 | 483,840 | 31 | 31 | 5824.897 |
| Bridge and torch | 30 | 112 | 5 crossings | 5 crossings | 0.870 |

**Move-count convention:** "Found moves" includes only domain moves and excludes synthetic final service steps such as `done_at_...` used by the Water Jugs, Monkey and Bananas, and Bridge and Torch encodings.

In all 16 tasks the returned plan is a legal chain of moves that ends in a goal state, and its move count equals the minimum found by breadth-first search (BFS) after the run.

**Bridge and torch:** the plan has 5 crossings, which matches the minimum number of crossings. Its total time is 19 minutes, while the weighted optimum is 17 minutes. The planner minimizes the number of steps, not the weighted sum of crossing times.

## Fair-test rules

- Each task was encoded as its complete graph of legal transitions: every reachable state and every legal move, with no pruning.
- Completeness was checked before running: 0 missing legal moves and 0 extra illegal moves in all 16 graphs (`missing_legal_moves`, `extra_illegal_moves`, `complete` in `summary_fair.json`). `supersphere_analyze_domain` confirmed that the goal is reachable and reported the reachable state and grounded action counts.
- The input contained no heuristics and no solution corridors: nothing pointed toward the answer.
- Optimality was checked only after the run, against known minima and against BFS on the same graph.
- Timestamps in the data are in UTC.

## Files

`data/` contains 36 JSON files:

- `summary_fair.json`: per-task graph metadata, analyze results, plan, plan steps, known minimum, and BFS minimum computed after the run.
- `results_fair_puzzle_hard_plan.json`: the full 31-step plan returned by `supersphere_plan` for the hardest 8-puzzle instance `867254301`.
- `results_fair_puzzle_easy_analyze.json`, `results_fair_puzzle_hard_analyze.json`: full `supersphere_analyze_domain` output for the two 8-puzzle graphs (181,440 reachable states each).
- `time_<task>_analyze.json`, `time_<task>_plan.json` (32 files): return code, wall-clock seconds, timeout, and UTC start time for each analyze and plan call.
