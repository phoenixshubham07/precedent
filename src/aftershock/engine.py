"""Rule engine: which components a change exposes, at what risk, and why.

Method (threshold decomposition of the widest-path problem):

    R5 defines a component's risk as the maximum, over all paths from the root, of the
    minimum edge risk along the path. So a component's risk is at least level t exactly
    when it is reachable from the root using only edges whose risk is at least t.

The engine therefore runs one breadth-first search per risk level, strongest first. A
component takes the strongest level at which it is reached. Each search keeps a visited
set, so traversal terminates on cyclic graphs, and breadth-first order makes the reported
path the shortest one that justifies the label.

Cost: O(levels x (V + E)), with 3 levels.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from aftershock.graph import DependencyGraph
from aftershock.model import (
    Edge,
    Risk,
    RuleConfig,
    UnknownComponentError,
    first_hop_contracts,
)


@dataclass(frozen=True)
class Impact:
    component_id: str
    risk: Risk
    path: tuple[Edge, ...]  # root -> component; empty for the root itself

    @property
    def hops(self) -> int:
        return len(self.path)

    @property
    def direct(self) -> bool:
        return self.hops == 1


@dataclass(frozen=True)
class ChangeAnalysis:
    root: str
    change_type: str
    first_hop_contracts: frozenset[str]
    impacts: tuple[Impact, ...]  # strongest risk first, then fewest hops, then ID
    config: RuleConfig

    def pairs(self) -> set[tuple[str, str]]:
        """(component_id, risk) pairs: the unit the benchmark scores."""
        return {(i.component_id, i.risk.value) for i in self.impacts}

    def by_component(self) -> dict[str, Impact]:
        return {i.component_id: i for i in self.impacts}


def analyze(
    graph: DependencyGraph,
    component_id: str,
    change_type: str,
    config: RuleConfig | None = None,
) -> ChangeAnalysis:
    config = config or RuleConfig()
    if component_id not in graph:
        raise UnknownComponentError(component_id)
    allowed = first_hop_contracts(change_type, config)

    found: dict[str, Impact] = {}
    for level in reversed(config.risk_order):  # strongest level first
        threshold = config.rank(level)
        reached = _reachable(
            graph,
            component_id,
            first_hop=lambda e: e.contract_type in allowed,  # R2
            usable=lambda e, t=threshold: config.rank(e.risk) >= t,  # R4, R5
        )
        for node, path in reached.items():
            if node not in found:
                found[node] = Impact(node, level, path)

    impacts = list(found.values())
    if config.include_root:
        impacts.append(Impact(component_id, Risk.HIGH, ()))
    impacts.sort(key=lambda i: (-config.rank(i.risk), i.hops, i.component_id))
    return ChangeAnalysis(component_id, change_type, allowed, tuple(impacts), config)


def _reachable(
    graph: DependencyGraph,
    root: str,
    first_hop: Callable[[Edge], bool],
    usable: Callable[[Edge], bool],
) -> dict[str, tuple[Edge, ...]]:
    """Breadth-first search from `root` along usable edges.

    The root is marked visited before the search starts, so it is never re-entered: a
    path that loops back to the changed component and leaves again by a different
    contract is not a meaningful propagation. R3: after the first hop every contract
    type may carry the impact, so `first_hop` applies only to edges leaving the root.
    """
    parent: dict[str, Edge] = {}
    visited = {root}
    queue = deque([root])
    while queue:
        node = queue.popleft()
        for edge in graph.consumers_of(node):
            if edge.consumer in visited or not usable(edge):
                continue
            if node == root and not first_hop(edge):
                continue
            visited.add(edge.consumer)
            parent[edge.consumer] = edge
            queue.append(edge.consumer)

    paths: dict[str, tuple[Edge, ...]] = {}
    for node in parent:
        path: list[Edge] = []
        cursor = node
        while cursor != root:
            edge = parent[cursor]
            path.append(edge)
            cursor = edge.provider
        paths[node] = tuple(reversed(path))
    return paths
