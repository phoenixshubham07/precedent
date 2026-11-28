"""Typed, directed dependency graph."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from aftershock.data import Dataset
from aftershock.model import Component, Edge


class DependencyGraph:
    def __init__(self, components: Iterable[Component], edges: Iterable[Edge]) -> None:
        self.components: dict[str, Component] = {c.component_id: c for c in components}
        self.edges: dict[str, Edge] = {}
        consumers: dict[str, list[Edge]] = defaultdict(list)
        providers: dict[str, list[Edge]] = defaultdict(list)
        for edge in edges:
            if edge.edge_id in self.edges:
                raise ValueError(f"duplicate edge_id {edge.edge_id}")
            for end in (edge.consumer, edge.provider):
                if end not in self.components:
                    raise ValueError(f"{edge.edge_id} references unknown component {end}")
            self.edges[edge.edge_id] = edge
            consumers[edge.provider].append(edge)
            providers[edge.consumer].append(edge)
        # Sorted by edge_id so every traversal, and therefore every path, is deterministic.
        self._consumers = {k: sorted(v, key=lambda e: e.edge_id) for k, v in consumers.items()}
        self._providers = {k: sorted(v, key=lambda e: e.edge_id) for k, v in providers.items()}

    def with_edge(self, edge_id: str, replacement: Edge | None) -> DependencyGraph:
        """A copy with one edge replaced, or removed when `replacement` is None."""
        if edge_id not in self.edges:
            raise KeyError(edge_id)
        edges = [
            (replacement if eid == edge_id else e)
            for eid, e in self.edges.items()
            if not (eid == edge_id and replacement is None)
        ]
        return DependencyGraph(self.components.values(), edges)

    def __contains__(self, component_id: object) -> bool:
        return component_id in self.components

    def consumers_of(self, provider_id: str) -> list[Edge]:
        """Edges along which a change to `provider_id` propagates (R1)."""
        return self._consumers.get(provider_id, [])

    def providers_of(self, consumer_id: str) -> list[Edge]:
        return self._providers.get(consumer_id, [])

    @classmethod
    def from_records(
        cls, components: Iterable[Mapping[str, Any]], dependencies: Iterable[Mapping[str, Any]]
    ) -> DependencyGraph:
        return cls(
            (
                Component(
                    component_id=str(c["component_id"]),
                    name=str(c.get("name") or ""),
                    domain=str(c.get("domain") or ""),
                    type=str(c.get("type") or ""),
                    criticality=str(c.get("criticality") or ""),
                    version=str(c.get("version") or ""),
                    owner=str(c.get("owner") or ""),
                )
                for c in components
            ),
            (
                Edge(
                    edge_id=str(d["edge_id"]),
                    consumer=str(d["consumer_id"]),
                    provider=str(d["provider_id"]),
                    contract_type=str(d["contract_type"]),
                    strength=str(d["strength"]),
                    evidence=str(d["evidence"]),
                )
                for d in dependencies
            ),
        )

    @classmethod
    def from_dataset(cls, dataset: Dataset) -> DependencyGraph:
        return cls.from_records(dataset.components, dataset.dependencies)
