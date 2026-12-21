import heapq
import itertools
import json
import math
import os
from collections import Counter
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
        self._surveys: dict[frozenset[str], tuple] = {}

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

    def survey(self, initial_symmetry: frozenset[str]) -> tuple:
        """What can happen, who leaves each fact, and what a fact costs at least."""
        if initial_symmetry not in self._surveys:
            era = self.unfold(initial_symmetry)

            # Keep only the remnants that can happen, indexed by what they leave.
            sources: dict[str, list[int]] = {}
            for i, r in enumerate(self.remnants):
                if all(fact in era for fact in r.pre):
                    for fact in r.eff - initial_symmetry:
                        sources.setdefault(fact, []).append(i)

            # A remnant leaves len(eff) facts at most, so each open goal is
            # worth at least this share of a step and of a price.
            share = {}
            toll = {}
            for fact, producers in sources.items():
                made_by = [self.remnants[i] for i in producers]
                share[fact] = 1 / max(len(r.eff) for r in made_by)
                toll[fact] = min(r.mass / len(r.eff) for r in made_by)
            self._surveys[initial_symmetry] = era, sources, share, toll
        return self._surveys[initial_symmetry]

    def in_order(self, steps, initial_symmetry: frozenset[str]) -> list[str]:
        """Names of the steps in an order in which they can run."""
        steps = sorted(steps)
        era = SupersphereEngine([self.remnants[i] for i in steps]).unfold(
            initial_symmetry
        )
        steps.sort(key=lambda i: max((era[f] for f in self.remnants[i].pre), default=0))
        return [self.remnants[i].name for i in steps]

    def evolve(
        self, target_information: list[str], vacuum_state: list[str]
    ) -> list[str] | None:
        """Shortest path from symmetry to the target, or None if there is none.

        Every step costs the same constant c, so fewer steps always win.
        Complexity only decides between paths of equal length: cheaper wins.
        """
        initial_symmetry = frozenset(vacuum_state)
        target_info = frozenset(target_information) - initial_symmetry
        era, sources, share, toll = self.survey(initial_symmetry)
        if any(fact not in era for fact in target_info):
            return None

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
                    i, path = path
                    structure.append(i)
                return self.in_order(structure, initial_symmetry)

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
                    push(new_time, price + action.mass, next_goals, (i, path))

        return None

    def all_paths(
        self,
        target_information: list[str],
        vacuum_state: list[str],
        limit: int = 10,
        effort: int = 1_000_000,
    ) -> tuple[list[list[str]], bool]:
        """Every path from symmetry to the target, short first, then cheap.

        A path is a set of steps none of which can be dropped. The same steps in
        another order are the same path. Returns the paths and whether these are
        all of them: the search stops after `limit` paths or `effort` of work.
        """
        initial_symmetry = frozenset(vacuum_state)
        target_info = frozenset(target_information) - initial_symmetry
        era, sources, share, toll = self.survey(initial_symmetry)
        if any(fact not in era for fact in target_info):
            return [], True

        order = itertools.count()
        chaos_frontier: list[tuple] = []

        # chosen: which step leaves each needed fact.
        # after: the steps that have to wait for each needed fact.
        def push(chosen, after):
            steps = set(chosen.values())
            left = set().union(*(self.remnants[i].eff for i in steps))
            open_facts = [fact for fact in after if fact not in chosen]
            new = [fact for fact in open_facts if fact not in left]
            heapq.heappush(
                chaos_frontier,
                (
                    max(
                        len(steps)
                        + math.ceil(sum(share[fact] for fact in new) - 1e-9),
                        max((era[f] + len(after[f]) for f in open_facts), default=0),
                    ),
                    round(
                        sum(self.remnants[i].mass for i in steps)
                        + sum(toll[fact] for fact in new),
                        9,
                    ),
                    -len(chosen),
                    next(order),
                    chosen,
                    after,
                    open_facts,
                ),
            )

        def link(fact, i, chosen, after):
            """Let step i leave the fact; None if it would wait for itself."""
            chosen = {**chosen, fact: i}
            after = dict(after)
            waiting = [(fact, after[fact])]
            while waiting:
                f, later = waiting.pop()
                if f in after and f != fact and later <= after[f]:
                    continue
                after[f] = later = later | after.get(f, frozenset())
                if f in chosen:
                    if chosen[f] in later:
                        return None
                    later = later | {chosen[f]}
                    waiting += [
                        (p, later)
                        for p in self.remnants[chosen[f]].pre
                        if p not in initial_symmetry
                    ]
            return chosen, after

        def tight(steps, chosen):
            """No step can be dropped."""
            made = Counter(f for i in steps for f in self.remnants[i].eff)
            if all(made[fact] == 1 for fact in chosen):
                return True
            return not any(
                target_info
                <= SupersphereEngine([self.remnants[j] for j in steps if j != i])
                .unfold(initial_symmetry)
                .keys()
                for i in steps
            )

        push({}, dict.fromkeys(sorted(target_info), frozenset()))
        found: list[list[str]] = []
        seen: set[frozenset[int]] = set()

        while chaos_frontier and effort > 0:
            *_, chosen, after, open_facts = heapq.heappop(chaos_frontier)
            if not open_facts:
                steps = frozenset(chosen.values())
                if steps not in seen:
                    seen.add(steps)
                    if tight(steps, chosen):
                        if len(found) == limit:
                            return found, False
                        found.append(self.in_order(steps, initial_symmetry))
                continue

            fact = max(open_facts, key=lambda f: (era[f] + len(after[f]), f))
            for i in sources[fact]:
                effort -= len(after)
                if i not in after[fact]:
                    branch = link(fact, i, chosen, after)
                    if branch is not None:
                        push(*branch)

        return found, not chaos_frontier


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
    happened: list[str] | None = None,
    max_paths: int = 10,
) -> str:
    """Plan a sequence of actions to reach goals from initial state using backward-chaining A* search.

    For goals that are still ahead, shows every path: the shortest in `steps`,
    the rest in `other_paths` (short first, then cheap). For goals that have
    already happened, shows the one path made only of what happened.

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
        happened: every fact that has come true since the initial state. If the
            goals are among them, the answer is the path that led there;
            otherwise the search goes on from these facts.
        max_paths: how many paths to show at most, the shortest one included

    Returns:
        JSON with plan steps or failure message. `all_paths_shown` is false if
        there may be more paths than listed.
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

    def listed(names: list[str]) -> dict[str, Any]:
        return {
            "steps": [{"era": i, "action": n} for i, n in enumerate(names, 1)],
            "total_steps": len(names),
        }

    if happened:
        now = {*initial_state, *happened}
        if now.issuperset(goals):
            # What did not happen is not taken into account.
            engine = SupersphereEngine([r for r in remnants if r.eff <= now])
            plan = engine.evolve(goals, initial_state)
            answer = {"status": "success", "happened": True, **listed(plan or [])}
            if plan is None:
                answer["note"] = "the listed facts do not add up to a path"
            return json.dumps(answer, indent=2)
        initial_state = sorted(now)

    engine = SupersphereEngine(remnants)
    plan = engine.evolve(goals, initial_state)

    if plan is not None:
        paths, complete = [], False
        if max_paths > 1:
            paths, complete = engine.all_paths(goals, initial_state, max_paths)
        others = [p for p in paths if set(p) != set(plan)][: max_paths - 1]
        return json.dumps(
            {
                "status": "success",
                **listed(plan),
                "other_paths": [listed(p) for p in others],
                "all_paths_shown": complete,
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
