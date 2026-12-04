"""커밋 노드, 커밋 그래프(DAG), 그래프 탐색 알고리즘.

그래프 표현
- 노드: Commit (hash, message, author, timestamp, parents ...)
- 간선: 자식 -> 부모 (커밋이 부모 hash를 들고 있음)
- 저장: dict[hash -> Commit] (해시맵이라 hash 조회가 평균 O(1))
- 탐색 편의를 위해 부모 -> 자식 역방향 목록(_children)도 함께 유지한다.

왜 DAG(방향성 비순환 그래프)인가?
- 새 커밋은 '이미 존재하는' 커밋만 부모로 가질 수 있다(add에서 검사).
- 따라서 새로 생기는 간선은 항상 '새 노드 -> 과거 노드' 방향이다.
- 과거 노드에서 새 노드로 가는 간선은 생길 수 없으므로 사이클이 만들어지지 않는다.
- 부모가 2개 이상(merge)일 수 있어서 트리가 아니라 일반 DAG다.
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from min_heap import MinHeap
from sorting import merge_sort

HASH_LENGTH = 7


class GraphError(Exception):
    """그래프 불변식(DAG, hash 유일성)을 깨려는 시도."""


@dataclass(frozen=True)
class Commit:
    """커밋 노드.

    Attributes:
        hash: 세션 내 유일한 7자리 16진수 문자열.
        message: 커밋 메시지.
        author: 작성자 이름.
        timestamp: 생성 시각.
        parents: 부모 커밋 hash 튜플(루트는 빈 튜플, merge면 2개 이상).
        seq: 생성 순번(0부터). 위상정렬에서 동시에 출력 가능한 커밋의 우선순위로 쓴다.
        branch: 커밋을 만들 때 HEAD가 있던 브랜치 이름(LOG의 [main] 표시용).
    """

    hash: str
    message: str
    author: str
    timestamp: datetime
    parents: tuple[str, ...]
    seq: int
    branch: str


class CommitGraph:
    """hash로 커밋을 찾는 해시맵 + 부모/자식 인접 목록."""

    def __init__(self) -> None:
        self._commits: dict[str, Commit] = {}
        self._children: dict[str, list[str]] = {}
        self._order: list[str] = []  # 생성 순서

    def __len__(self) -> int:
        return len(self._commits)

    def __contains__(self, commit_hash: object) -> bool:
        return commit_hash in self._commits

    def add(self, commit: Commit) -> None:
        """커밋을 추가한다. hash 중복이나 존재하지 않는 부모는 거부한다(DAG 보장)."""
        if commit.hash in self._commits:
            raise GraphError(f"Duplicate commit hash: {commit.hash}")
        seen: set[str] = set()
        for parent in commit.parents:
            if parent not in self._commits:
                raise GraphError(f"Unknown parent: {parent}")
            if parent in seen:
                raise GraphError(f"Duplicate parent: {parent}")
            seen.add(parent)

        self._commits[commit.hash] = commit
        self._children[commit.hash] = []
        for parent in commit.parents:
            self._children[parent].append(commit.hash)
        self._order.append(commit.hash)

    def get(self, commit_hash: str) -> Commit | None:
        """hash로 커밋을 찾는다(평균 O(1)). 없으면 None."""
        return self._commits.get(commit_hash)

    def commits(self) -> list[Commit]:
        """모든 커밋을 생성 순서대로 돌려준다."""
        return [self._commits[h] for h in self._order]

    def parents(self, commit_hash: str) -> tuple[str, ...]:
        return self._commits[commit_hash].parents

    def children(self, commit_hash: str) -> list[str]:
        return list(self._children[commit_hash])

    def neighbors(self, commit_hash: str) -> list[str]:
        """간선을 무방향으로 볼 때의 이웃(부모 + 자식). PATH에서 사용."""
        return list(self._commits[commit_hash].parents) + self._children[commit_hash]


def generate_commit_hash(
    seq: int,
    author: str,
    message: str,
    timestamp: datetime,
    parents: tuple[str, ...],
    exists: Callable[[str], bool],
) -> str:
    """커밋 내용을 SHA-1로 해시해 앞 7자리를 hash로 쓴다.

    seq(생성 순번)를 넣어 같은 내용이라도 매번 다른 값이 나오게 하고,
    그래도 7자리가 이미 쓰였다면(충돌) nonce를 1씩 올려 다시 만든다.
    -> 세션 안에서 hash 중복이 절대 생기지 않는다.
    """
    nonce = 0
    while True:
        payload = "\n".join(
            [
                str(seq),
                str(nonce),
                author,
                message,
                timestamp.isoformat(),
                ",".join(parents),
            ]
        )
        candidate = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:HASH_LENGTH]
        if not exists(candidate):
            return candidate
        nonce += 1


# ---------------------------------------------------------------------------
# 탐색 알고리즘
# ---------------------------------------------------------------------------


def topological_order(graph: CommitGraph) -> list[Commit]:
    """부모가 항상 자식보다 먼저 나오는 순서(위상정렬, Kahn 알고리즘).

    1. 각 커밋의 '아직 출력되지 않은 부모 수'(진입차수)를 센다.
    2. 진입차수 0인 커밋(루트)을 최소 힙에 넣는다.
    3. 힙에서 생성 순번(seq)이 가장 작은 커밋을 꺼내 출력하고,
       그 자식들의 진입차수를 1씩 줄여 0이 되면 힙에 넣는다.
    4. 출력 개수가 전체보다 적으면 사이클이 있다는 뜻이다.

    시간 복잡도: O((V + E) log V)  (V: 커밋 수, E: 부모 간선 수, 힙 연산 log V)
    """
    remaining_parents = {c.hash: len(c.parents) for c in graph.commits()}
    ready = MinHeap()
    for commit in graph.commits():
        if not commit.parents:
            ready.push((commit.seq, commit.hash))

    ordered: list[Commit] = []
    while ready:
        _, commit_hash = ready.pop()
        ordered.append(graph.get(commit_hash))
        for child in graph.children(commit_hash):
            remaining_parents[child] -= 1
            if remaining_parents[child] == 0:
                ready.push((graph.get(child).seq, child))

    if len(ordered) != len(graph):
        raise GraphError("Cycle detected in commit graph")
    return ordered


def bfs_distances(graph: CommitGraph, source: str) -> dict[str, int]:
    """source에서 무방향 간선으로 갈 수 있는 모든 커밋까지의 최단 거리(간선 수)."""
    distances = {source: 0}
    queue: deque[str] = deque([source])
    while queue:
        current = queue.popleft()
        for neighbor in graph.neighbors(current):
            if neighbor not in distances:
                distances[neighbor] = distances[current] + 1
                queue.append(neighbor)
    return distances


def shortest_path(graph: CommitGraph, start: str, goal: str) -> list[str] | None:
    """start와 goal 사이의 최단 경로(간선은 무방향). 없으면 None.

    최단 경로가 여러 개면 'h1->h2->...' 문자열이 사전순으로 가장 작은 경로를 고른다.

    방법(역방향 BFS + 그리디)
    1. goal에서 BFS를 돌려 모든 노드의 'goal까지 거리'를 구한다.
    2. start에서 출발해, 거리가 정확히 1 줄어드는 이웃 중 hash가 가장 작은 것을 고른다.
       거리가 1씩 줄어드는 이웃만 고르므로 항상 최단 경로 위에 있고,
       어떤 선택을 해도 goal까지 이어질 수 있다.

    왜 사전순 최소인가?
    - 최단 경로들은 노드 개수가 모두 같고, hash 길이도 모두 7자리로 같다.
    - 그래서 문자열 비교는 '처음으로 달라지는 위치의 hash' 비교와 같다.
    - 매 위치에서 가능한 가장 작은 hash를 고르면 처음 달라지는 위치에서 항상 이긴다.

    시간 복잡도: BFS O(V + E) + 경로 복원 O(E) = O(V + E)
    """
    if start == goal:
        return [start]

    distance_to_goal = bfs_distances(graph, goal)
    if start not in distance_to_goal:
        return None

    path = [start]
    current = start
    while current != goal:
        target_distance = distance_to_goal[current] - 1
        best: str | None = None
        for neighbor in graph.neighbors(current):
            if distance_to_goal.get(neighbor) == target_distance:
                if best is None or neighbor < best:
                    best = neighbor
        path.append(best)
        current = best
    return path


def find_ancestors(graph: CommitGraph, commit_hash: str) -> list[tuple[str, int]]:
    """commit_hash에서 부모 방향으로 도달 가능한 모든 조상과 거리.

    - 레벨 단위 BFS: 부모(거리 1) -> 조부모(거리 2) ... 순으로 출력한다.
    - 같은 거리 안에서는 hash 사전순(병합 정렬)으로 정한다.
    - visited 집합으로 merge 때문에 여러 경로로 만나는 조상을 한 번만 출력한다.
    - 입력 커밋 자신은 포함하지 않는다.

    시간 복잡도: O(V + E) + 레벨별 정렬 O(V log V)
    """
    visited = {commit_hash}
    frontier = [commit_hash]
    distance = 0
    result: list[tuple[str, int]] = []
    while frontier:
        distance += 1
        next_level: list[str] = []
        for node in frontier:
            for parent in graph.parents(node):
                if parent not in visited:
                    visited.add(parent)
                    next_level.append(parent)
        next_level = merge_sort(next_level)
        for parent in next_level:
            result.append((parent, distance))
        frontier = next_level
    return result
