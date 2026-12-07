"""Research-only monotone support DAG and proposal-level counterfactuals."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from graphlib import TopologicalSorter
from itertools import combinations
from types import MappingProxyType
from typing import Literal

from .fragility import _recompute


@dataclass(frozen=True)
class Node:
    key: str
    kind: Literal["raw", "all", "any"]
    provider: str
    source: str
    timestamp: str
    version: str
    parents: tuple[str, ...] = ()
    valid: bool = True


class EvidenceGraph:
    def __init__(self, nodes: tuple[Node, ...]):
        by_id = {n.key: n for n in nodes}
        if not nodes or len(by_id) != len(nodes) or len(nodes) > 4096:
            raise ValueError("empty, duplicate or oversized graph")
        for n in nodes:
            if (
                not all(
                    isinstance(s, str) and s.strip()
                    for s in (n.key, n.provider, n.source, n.version)
                )
                or n.kind not in ("raw", "all", "any")
                or type(n.valid) is not bool
                or (n.kind == "raw") != (not n.parents)
                or type(n.parents) is not tuple
                or not set(n.parents) <= by_id.keys()
                or len(set(n.parents)) != len(n.parents)
                or datetime.fromisoformat(n.timestamp).tzinfo is None
                or any(
                    datetime.fromisoformat(by_id[p].timestamp)
                    > datetime.fromisoformat(n.timestamp)
                    for p in n.parents
                )
            ):
                raise ValueError("invalid evidence or parent chronology")
        self.order = tuple(
            TopologicalSorter({n.key: n.parents for n in nodes}).static_order()
        )
        self.nodes = MappingProxyType(by_id)

    def group(self, field: Literal["source", "provider"], name: str) -> frozenset[str]:
        if field not in {"source", "provider"}:
            raise ValueError("unknown grouping")
        keys = frozenset(
            n.key for n in self.nodes.values() if getattr(n, field) == name
        )
        if not keys:
            raise ValueError("unknown group")
        return keys

    def active(self, failed=frozenset()) -> frozenset[str]:
        if not failed <= self.nodes.keys():
            raise ValueError("unknown failure")
        live = set()
        for key in self.order:
            n = self.nodes[key]
            test = any if n.kind == "any" else all
            if n.valid and key not in failed and test(p in live for p in n.parents):
                live.add(key)
        return frozenset(live)

    def minimum(
        self,
        actions: dict[str, tuple[int, frozenset[str]]],
        decision: Callable,
        *,
        support=False,
    ):
        """Exact disruption, or minimum purchased groups reproducing baseline."""
        if len(actions) > 16 or any(
            type(c) is not int or c <= 0 or not ids or not ids <= self.nodes.keys()
            for c, ids in actions.values()
        ):
            raise ValueError("invalid intervention or exact limit exceeded")
        base = decision(self.active())
        raw = {n.key for n in self.nodes.values() if n.kind == "raw"}
        best = None
        for size in range(len(actions) + 1):
            for names in combinations(sorted(actions), size):
                cost = sum(actions[x][0] for x in names)
                if best is not None and cost >= best[0]:
                    continue
                affected = frozenset().union(*(actions[x][1] for x in names))
                value = decision(self.active(raw - affected if support else affected))
                if (value == base) == support:
                    best = (cost, names, value)
        return best

    def proposal(self, dependencies, failed=frozenset(), fusion_policy=None):
        if any(not set(d.evidence_ids) <= self.nodes.keys() for d in dependencies):
            raise ValueError("unbound financial dependency")
        return _recompute(
            dependencies, set(self.active(failed)), len(dependencies), fusion_policy
        )[:3]
