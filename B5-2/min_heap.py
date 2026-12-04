"""최소 힙(우선순위 큐) 직접 구현.

LOG의 위상정렬(Kahn 알고리즘)에서 '지금 출력 가능한 커밋 중 가장 먼저 만들어진 것'을
빠르게 꺼내기 위해 사용한다. 표준 정렬/힙 모듈 대신 직접 구현했다.

- push: O(log n)  (맨 끝에 넣고 부모와 비교하며 위로 올림)
- pop : O(log n)  (루트를 꺼내고 마지막 원소를 루트로 옮긴 뒤 아래로 내림)
"""

from __future__ import annotations

from typing import Any


class MinHeap:
    """배열 기반 이진 최소 힙. 원소끼리 < 비교가 가능해야 한다(예: 튜플)."""

    def __init__(self) -> None:
        self._data: list[Any] = []

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return bool(self._data)

    def push(self, item: Any) -> None:
        """원소를 넣는다."""
        self._data.append(item)
        self._sift_up(len(self._data) - 1)

    def pop(self) -> Any:
        """가장 작은 원소를 꺼낸다. 비어 있으면 IndexError."""
        if not self._data:
            raise IndexError("pop from empty heap")
        smallest = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return smallest

    def _sift_up(self, index: int) -> None:
        while index > 0:
            parent = (index - 1) // 2
            if self._data[index] < self._data[parent]:
                self._swap(index, parent)
                index = parent
            else:
                break

    def _sift_down(self, index: int) -> None:
        size = len(self._data)
        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index
            if left < size and self._data[left] < self._data[smallest]:
                smallest = left
            if right < size and self._data[right] < self._data[smallest]:
                smallest = right
            if smallest == index:
                return
            self._swap(index, smallest)
            index = smallest

    def _swap(self, i: int, j: int) -> None:
        self._data[i], self._data[j] = self._data[j], self._data[i]
