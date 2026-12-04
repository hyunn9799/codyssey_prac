"""저장소 상태(사용자, 브랜치, HEAD)와 명령별 동작.

출력 문자열 만들기는 main.py가 담당하고, 여기서는 상태 변경과 조회만 한다.
알고리즘 자체는 commit_graph / sorting / inverted_index 모듈에 있다.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable

from commit_graph import (
    Commit,
    CommitGraph,
    find_ancestors,
    generate_commit_hash,
    shortest_path,
    topological_order,
)
from inverted_index import InvertedIndex
from sorting import merge_sort

DEFAULT_BRANCH = "main"

# LOG --sort-by=<기준> 에서 쓰는 비교 키. 기준을 추가하려면 여기에 함수만 넣으면 된다.
SORT_KEYS: dict[str, Callable[[Commit], object]] = {
    "date": lambda commit: commit.timestamp,
    "author": lambda commit: commit.author.lower(),
}


class MiniGitError(Exception):
    """사용자에게 그대로 보여줄 오류. str(error)가 출력 메시지다."""


class NotInitializedError(MiniGitError):
    def __init__(self) -> None:
        super().__init__("Not initialized. Use: INIT <user_name>")


class UnknownBranchError(MiniGitError):
    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown branch: {name}")


class UnknownCommitError(MiniGitError):
    def __init__(self, commit_hash: str) -> None:
        super().__init__(f"Unknown commit: {commit_hash}")


class Repository:
    """메모리 위에서만 동작하는 Mini Git 저장소.

    branches는 '브랜치 이름 -> 그 브랜치가 가리키는 커밋 hash'다.
    아직 커밋이 없는 브랜치는 None을 가리킨다(빈 브랜치).
    HEAD는 current_branch이고, HEAD 커밋은 branches[current_branch]다.
    """

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or datetime.now
        self.user: str | None = None
        self.current_branch: str | None = None
        self.branches: dict[str, str | None] = {}
        self.graph = CommitGraph()
        self.index = InvertedIndex()

    # ------------------------------------------------------------------ 상태
    @property
    def is_initialized(self) -> bool:
        return self.current_branch is not None

    @property
    def head(self) -> str | None:
        """현재 브랜치가 가리키는 커밋 hash. 커밋이 없으면 None."""
        self._require_init()
        return self.branches[self.current_branch]

    def _require_init(self) -> None:
        if not self.is_initialized:
            raise NotInitializedError()

    def resolve(self, commit_hash: str) -> Commit:
        """hash 문자열로 커밋을 찾는다(대소문자 무시, 정확히 일치)."""
        self._require_init()
        commit = self.graph.get(commit_hash.lower())
        if commit is None:
            raise UnknownCommitError(commit_hash)
        return commit

    # -------------------------------------------------------- 저장소/브랜치
    def init(self, user: str) -> bool:
        """저장소를 초기화한다.

        처음이면 main 브랜치를 만들고 HEAD를 main에 둔 뒤 True를 돌려준다.
        이미 초기화되어 있으면 커밋/브랜치는 그대로 두고 사용자만 바꾼 뒤 False.
        """
        self.user = user
        if self.is_initialized:
            return False
        self.branches[DEFAULT_BRANCH] = None
        self.current_branch = DEFAULT_BRANCH
        return True

    def create_branch(self, name: str) -> str | None:
        """현재 HEAD 커밋을 가리키는 새 브랜치를 만들고, 그 커밋 hash를 돌려준다."""
        self._require_init()
        if not name or any(ch.isspace() for ch in name):
            raise MiniGitError("Invalid args")
        if name in self.branches:
            raise MiniGitError(f"Branch already exists: {name}")
        target = self.head
        self.branches[name] = target
        return target

    def switch(self, name: str) -> bool:
        """HEAD를 name 브랜치로 옮긴다. 이미 그 브랜치면 False."""
        self._require_init()
        if name not in self.branches:
            raise UnknownBranchError(name)
        if name == self.current_branch:
            return False
        self.current_branch = name
        return True

    # ------------------------------------------------------------------ 커밋
    def commit(self, message: str) -> Commit:
        """현재 HEAD를 부모로 하는 새 커밋을 만들고 역색인을 갱신한다."""
        self._require_init()
        parent = self.head
        parents: tuple[str, ...] = (parent,) if parent is not None else ()
        timestamp = self._clock()
        seq = len(self.graph)
        commit_hash = generate_commit_hash(
            seq=seq,
            author=self.user,
            message=message,
            timestamp=timestamp,
            parents=parents,
            exists=lambda h: h in self.graph,
        )
        commit = Commit(
            hash=commit_hash,
            message=message,
            author=self.user,
            timestamp=timestamp,
            parents=parents,
            seq=seq,
            branch=self.current_branch,
        )
        self.graph.add(commit)
        self.branches[self.current_branch] = commit_hash
        self.index.add(commit_hash, message, self.user)
        return commit

    # -------------------------------------------------------------- 조회
    def log(self, sort_by: str | None = None) -> list[Commit]:
        """전체 커밋 목록.

        sort_by가 없으면 위상정렬 순서(부모가 항상 먼저).
        sort_by가 'date'/'author'면 위상정렬 결과를 병합 정렬(안정)로 다시 정렬한다.
        -> 동률이면 위상정렬 순서가 그대로 유지된다.
        """
        self._require_init()
        ordered = topological_order(self.graph)
        if sort_by is None:
            return ordered
        if sort_by not in SORT_KEYS:
            raise MiniGitError("Invalid args")
        return merge_sort(ordered, key=SORT_KEYS[sort_by])

    def path(self, start: str, goal: str) -> list[str] | None:
        """두 커밋 사이의 최단 경로 hash 목록. 경로가 없으면 None."""
        start_commit = self.resolve(start)
        goal_commit = self.resolve(goal)
        return shortest_path(self.graph, start_commit.hash, goal_commit.hash)

    def ancestors(self, commit_hash: str) -> list[tuple[Commit, int]]:
        """(조상 커밋, 거리) 목록. 가까운 순, 같은 거리는 hash 사전순."""
        commit = self.resolve(commit_hash)
        return [
            (self.graph.get(h), distance)
            for h, distance in find_ancestors(self.graph, commit.hash)
        ]

    def search(self, keyword: str) -> list[Commit]:
        """메시지에 keyword의 모든 단어가 들어간 커밋(역색인 AND 검색)."""
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_keywords(keyword)]

    def search_author(self, name: str) -> list[Commit]:
        """특정 작성자의 커밋(역색인 검색)."""
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_author(name)]
