"""테스트 공용 도우미: 시각을 고정하는 시계, 손으로 만드는 커밋."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta

# tests/ 밖(B5-2 루트)의 모듈을 import할 수 있게 경로를 추가한다.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from commit_graph import Commit, CommitGraph  # noqa: E402

BASE_TIME = datetime(2024, 1, 15, 9, 0, 0)


class StepClock:
    """호출할 때마다 step분씩 증가하는 가짜 시계(결과를 재현 가능하게)."""

    def __init__(self, start: datetime = BASE_TIME, step_minutes: int = 15) -> None:
        self._now = start
        self._step = timedelta(minutes=step_minutes)

    def __call__(self) -> datetime:
        current = self._now
        self._now += self._step
        return current


class ListClock:
    """미리 정한 시각을 순서대로 돌려주는 시계(시간이 거꾸로 가는 상황 테스트용)."""

    def __init__(self, times: list[datetime]) -> None:
        self._times = list(times)
        self._i = 0

    def __call__(self) -> datetime:
        value = self._times[self._i]
        self._i += 1
        return value


def build_graph(spec: list[tuple[str, tuple[str, ...]]]) -> CommitGraph:
    """[(hash, parents), ...] 순서대로 커밋을 넣어 그래프를 만든다."""
    graph = CommitGraph()
    for seq, (commit_hash, parents) in enumerate(spec):
        graph.add(
            Commit(
                hash=commit_hash,
                message=f"msg {commit_hash}",
                author="Tester",
                timestamp=BASE_TIME + timedelta(minutes=seq),
                parents=parents,
                seq=seq,
                branch="main",
            )
        )
    return graph
