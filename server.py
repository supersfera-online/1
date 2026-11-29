import heapq
import json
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

    def get_entropic_pressure(
        self, goals: set[str], initial_state: set[str]
    ) -> int:
        return len(goals - initial_state)

    def evolve(
        self, target_information: list[str], vacuum_state: list[str]
    ) -> list[str] | None:
        target_info = set(target_information)
        initial_symmetry = set(vacuum_state)

        chaos_frontier: list[tuple[float, float, list[str], set[str]]] = []
        initial_pressure = self.get_entropic_pressure(
            target_info, initial_symmetry
        )
        heapq.heappush(
            chaos_frontier, (initial_pressure, 0, [], target_info)
        )

        seen_symmetries: set[tuple[str, ...]] = set()

        while chaos_frontier:
            pressure, time_elapsed, current_structure, current_goals = (
                heapq.heappop(chaos_frontier)
            )

            if not current_goals or current_goals.issubset(initial_symmetry):
                return current_structure[::-1]

            state_signature = tuple(sorted(current_goals))
            if state_signature in seen_symmetries:
                continue
            seen_symmetries.add(state_signature)

            for action in self.remnants:
                if action.eff & current_goals:
                    next_goals = (current_goals - action.eff) | action.pre
                    next_goals -= initial_symmetry

                    new_time = time_elapsed + self.c
                    new_pressure = (
                        self.get_entropic_pressure(
                            next_goals, initial_symmetry
                        )
                        + new_time / max(action.mass, 0.1)
                    )

                    heapq.heappush(
                        chaos_frontier,
                        (
                            new_pressure,
                            new_time,
                            current_structure + [action.name],
                            next_goals,
                        ),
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
      - complexity (float, optional): informational mass, default 1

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

    if plan:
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
