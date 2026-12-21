import heapq
import itertools
import json
import math
import os
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("supersphere_mcp")


class InformationRemnant:
    def __init__(
        self,
        name: str,
        preconditions: list[str],
        effects: list[str],
        complexity: float = 1,
    ):
        self.name = name
        self.pre = set(preconditions)
        self.eff = set(effects)
        self.mass = complexity


class SupersphereEngine:
    def __init__(self, remnants: list[InformationRemnant]):
        self.remnants = remnants
        self.c = 1

    def unfold(self, initial_symmetry: frozenset[str]) -> dict[str, int]:
        """Let everything that can happen happen.

        Returns the earliest era in which each fact can appear. A fact that is
        missing from the result can never appear, so the search ignores it.
        """
        era = dict.fromkeys(initial_symmetry, 0)
        needed_by: dict[str, list[int]] = {}
        missing = []
        for i, r in enumerate(self.remnants):
            absent = [fact for fact in r.pre if fact not in era]
            missing.append(len(absent))
            for fact in absent:
                needed_by.setdefault(fact, []).append(i)

        ready = [i for i, n in enumerate(missing) if n == 0]
        now = 0
        while ready:
            now += self.c
            appeared = []
            for i in ready:
                for fact in self.remnants[i].eff:
                    if fact not in era:
                        era[fact] = now
                        appeared.append(fact)
            ready = []
            for fact in appeared:
                for i in needed_by.get(fact, ()):
                    missing[i] -= 1
                    if missing[i] == 0:
                        ready.append(i)
        return era

    def evolve(
        self, target_information: list[str], vacuum_state: list[str]
    ) -> list[str] | None:
        """Shortest path from symmetry to the target, or None if there is none.

        Every step costs the same constant c, so fewer steps always win.
        Complexity only decides between paths of equal length: cheaper wins.
        """
        initial_symmetry = frozenset(vacuum_state)
        target_info = frozenset(target_information) - initial_symmetry

        era = self.unfold(initial_symmetry)
        if any(fact not in era for fact in target_info):
            return None

        # Keep only the remnants that can happen, indexed by what they leave.
        sources: dict[str, list[int]] = {}
        for i, r in enumerate(self.remnants):
            if all(fact in era for fact in r.pre):
                for fact in r.eff - initial_symmetry:
                    sources.setdefault(fact, []).append(i)

        # A remnant leaves len(eff) facts at most, so each open goal is worth at
        # least this share of a step and of a price.
        share = {}
        toll = {}
        for fact, producers in sources.items():
            made_by = [self.remnants[i] for i in producers]
            share[fact] = 1 / max(len(r.eff) for r in made_by)
            toll[fact] = min(r.mass / len(r.eff) for r in made_by)

        def pressure(goals: frozenset[str]) -> tuple[int, float]:
            """Steps and price that are still needed at the very least."""
            if not goals:
                return 0, 0
            steps = max(
                max(era[fact] for fact in goals),
                math.ceil(sum(share[fact] for fact in goals) - 1e-9),
            )
            return steps, sum(toll[fact] for fact in goals)

        order = itertools.count()
        chaos_frontier: list[tuple] = []

        def push(time_elapsed, price, goals, path):
            steps_left, price_left = pressure(goals)
            heapq.heappush(
                chaos_frontier,
                (
                    time_elapsed + steps_left,
                    round(price + price_left, 9),
                    -time_elapsed,  # on a tie, finish the path already started
                    next(order),
                    price,
                    goals,
                    path,
                ),
            )

        push(0, 0, target_info, None)
        seen_symmetries: set[frozenset[str]] = set()

        while chaos_frontier:
            _, _, past, _, price, current_goals, path = heapq.heappop(
                chaos_frontier
            )

            if not current_goals:
                structure = []
                while path is not None:
                    name, path = path
                    structure.append(name)
                return structure

            if current_goals in seen_symmetries:
                continue
            seen_symmetries.add(current_goals)

            new_time = self.c - past
            for i in sorted({i for f in current_goals for i in sources[f]}):
                action = self.remnants[i]
                next_goals = (
                    (current_goals - action.eff) | action.pre
                ) - initial_symmetry
                if next_goals not in seen_symmetries:
                    push(
                        new_time,
                        price + action.mass,
                        next_goals,
                        (action.name, path),
                    )

        return None


@mcp.tool(
    name="supersphere_plan",
    annotations={
        "title": "SupersphereEngine Backward-Chaining Planner",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def supersphere_plan(
    actions: list[dict[str, Any]],
    goals: list[str],
    initial_state: list[str] | None = None,
) -> str:
    """Plan a sequence of actions to reach goals from initial state using backward-chaining A* search.

    Each action dict must have keys:
      - name (str): action identifier
      - preconditions (list[str]): required facts
      - effects (list[str]): produced facts
      - complexity (float, optional): price, default 1; the cheapest of
        equally short paths wins

    Args:
        actions: list of action definitions
        goals: target facts to achieve
        initial_state: starting facts (empty list if from scratch)

    Returns:
        JSON with plan steps or failure message
    """
    if initial_state is None:
        initial_state = []

    remnants = [
        InformationRemnant(
            name=a["name"],
            preconditions=a.get("preconditions", []),
            effects=a.get("effects", []),
            complexity=a.get("complexity", 1),
        )
        for a in actions
    ]

    engine = SupersphereEngine(remnants)
    plan = engine.evolve(goals, initial_state)

    if plan is not None:
        return json.dumps(
            {
                "status": "success",
                "steps": [
                    {"era": i + 1, "action": step}
                    for i, step in enumerate(plan)
                ],
                "total_steps": len(plan),
            },
            indent=2,
        )

    return json.dumps({"status": "failure", "reason": "no plan found"})


@mcp.tool(
    name="supersphere_analyze_domain",
    annotations={
        "title": "Analyze Domain Reachability",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def supersphere_analyze_domain(
    actions: list[dict[str, Any]],
    initial_state: list[str] | None = None,
) -> str:
    """Analyze which goals are reachable from initial state given a set of actions.

    Args:
        actions: list of action definitions (same format as supersphere_plan)
        initial_state: starting facts

    Returns:
        JSON with reachable facts and unreachable preconditions
    """
    if initial_state is None:
        initial_state = []

    state = set(initial_state)
    all_effects: set[str] = set()
    all_preconditions: set[str] = set()

    for a in actions:
        all_effects.update(a.get("effects", []))
        all_preconditions.update(a.get("preconditions", []))

    changed = True
    while changed:
        changed = False
        for a in actions:
            pre = set(a.get("preconditions", []))
            eff = set(a.get("effects", []))
            if pre.issubset(state) and not eff.issubset(state):
                state.update(eff)
                changed = True

    unreachable = all_preconditions - state - all_effects

    return json.dumps(
        {
            "reachable_facts": sorted(state),
            "total_reachable": len(state),
            "unreachable_preconditions": sorted(unreachable),
            "grounded_actions": len(
                [
                    a
                    for a in actions
                    if set(a.get("preconditions", [])).issubset(state)
                ]
            ),
        },
        indent=2,
    )


if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport == "stdio":
        mcp.run()
    else:
        port = int(os.environ.get("PORT", 8080))
        mcp.run(transport=transport, host="0.0.0.0", port=port)
