"""Directed change associations and chronological holdouts, independent of Git I/O."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from heapq import nsmallest
from itertools import combinations
from math import sqrt

from .git import Change, Commit


def lower_bound(both: int, total: int, z: float = 1.281551565545) -> float:
    """One-sided 90% Wilson bound, used as a ranking penalty for small samples."""
    if total == 0:
        return 0.0
    p = both / total
    zz = z * z
    return (
        p + zz / (2 * total) - z * sqrt((p * (1 - p) + zz / (4 * total)) / total)
    ) / (1 + zz / total)


@dataclass(frozen=True)
class Edge:
    anchor: str
    path: str
    joint: int
    anchor_count: int
    peer_count: int
    samples: int
    score: float


@dataclass(frozen=True)
class Check:
    trials: int
    offered: int
    hits: int
    frequent_hits: int
    k: int
    commits: int


class Model:
    """Each live path points at a generation. Reusing a deleted name starts fresh."""

    def __init__(self, min_joint: int = 3, max_files: int = 18) -> None:
        if min_joint < 1 or max_files < 2:
            raise ValueError("Invalid evidence or commit size threshold.")
        self.min_joint, self.max_files = min_joint, max_files
        self.by_path: dict[str, int] = {}
        self.live: dict[int, str] = {}
        self.count: Counter[int] = Counter()
        self.neighbors: dict[int, Counter[int]] = defaultdict(Counter)
        self.events: list[tuple[str, frozenset[int]]] = []
        self.skipped: Counter[str] = Counter()
        self._serial = 0

    def _new(self) -> int:
        self._serial += 1
        return self._serial

    def skip_reason(self, commit: Commit) -> str | None:
        if commit.root:
            return "root"
        if not commit.changes:
            return "empty"
        if len(commit.changes) > self.max_files:
            return "bulk"
        return None

    def observe(self, commit: Commit) -> None:
        # Resolve all IDs before changing names, including swaps in one commit.
        updates: list[tuple[Change, int]] = []
        for change in commit.changes:
            uid = self.by_path.get(change.before)
            if uid is None or change.status in {"A", "C"}:
                uid = self._new()
            updates.append((change, uid))
        for change, uid in updates:
            if change.status in {"R", "D"}:
                self.by_path.pop(change.before, None)
                self.live.pop(uid, None)
        for change, uid in updates:
            if change.status != "D":
                replaced = self.by_path.get(change.path)
                if replaced is not None and replaced != uid:
                    self.live.pop(replaced, None)
                self.live[uid] = change.path
                self.by_path[change.path] = uid

        # Even a skipped format sweep can contain a meaningful rename or deletion.
        reason = self.skip_reason(commit)
        if reason:
            self.skipped[reason] += 1
            return
        touched = frozenset(uid for _, uid in updates)
        self.events.append((commit.oid, touched))
        self.count.update(touched)
        for a, b in combinations(touched, 2):
            self.neighbors[a][b] += 1
            self.neighbors[b][a] += 1

    def rank(self, paths: set[str], k: int) -> list[Edge]:
        best: dict[int, Edge] = {}
        samples = len(self.events)
        if not samples:
            return []
        for path in sorted(paths):
            anchor = self.by_path.get(path)
            if anchor is None:
                continue
            for uid, joint in self.neighbors.get(anchor, {}).items():
                peer = self.live.get(uid)
                if joint < self.min_joint or peer is None or peer in paths:
                    continue
                score = (
                    lower_bound(joint, self.count[anchor]) - self.count[uid] / samples
                )
                if score <= 0:
                    continue
                edge = Edge(
                    path,
                    peer,
                    joint,
                    self.count[anchor],
                    self.count[uid],
                    samples,
                    score,
                )
                prev = best.get(uid)
                if prev is None or (edge.score, joint) > (prev.score, prev.joint):
                    best[uid] = edge
        return sorted(best.values(), key=lambda e: (-e.score, -e.joint, e.path))[:k]

    def evidence(self, edge: Edge) -> dict:
        """Return examples on both sides, plus a fixed-size strip of history."""
        a, b = self.by_path[edge.anchor], self.by_path[edge.path]
        together: list[str] = []
        apart: list[str] = []
        for oid, changed in reversed(self.events):
            if a in changed:
                group = together if b in changed else apart
                if len(group) < 3:
                    group.append(oid)
            if len(together) == 3 and len(apart) == 3:
                break
        strip = [
            {"oid": oid, "mask": int(a in changed) + 2 * int(b in changed)}
            for oid, changed in self.events[-48:]
        ]
        return {"together": together, "apart": apart, "strip": strip}

    def frequent(self, paths: set[str], k: int) -> list[str]:
        options = (
            name
            for uid, name in self.live.items()
            if self.count[uid] and name not in paths
        )
        return nsmallest(k, options, key=lambda p: (-self.count[self.by_path[p]], p))


def learn(
    commits: list[Commit],
    *,
    min_joint: int = 3,
    max_files: int = 18,
    k: int = 3,
    holdout: int = 0,
) -> tuple[Model, Check]:
    """Hide each edited file once and predict it strictly before observing its commit."""
    model = Model(min_joint, max_files)
    trials = offered = hits = frequent_hits = evaluated = 0
    for i, commit in enumerate(commits):
        # Only ordinary modifications enter the holdout. Births, deaths and
        # renames would make the notion of a 'missing path' ambiguous.
        if (
            i >= len(commits) - holdout
            and not model.skip_reason(commit)
            and len(commit.changes) >= 2
            and all(c.status == "M" for c in commit.changes)
        ):
            evaluated += 1
            touched = {c.path for c in commit.changes}
            baseline = model.frequent(set(), k + len(touched))
            for target in sorted(touched):
                visible = touched - {target}
                guesses = model.rank(visible, k)
                trials += 1
                offered += bool(guesses)
                hits += any(edge.path == target for edge in guesses)
                frequent_hits += target in [p for p in baseline if p not in visible][:k]
        model.observe(commit)
    return model, Check(trials, offered, hits, frequent_hits, k, evaluated)
