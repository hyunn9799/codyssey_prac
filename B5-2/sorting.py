"""정렬 알고리즘 직접 구현 모듈.

과제 제약상 파이썬 표준 정렬 API를 쓰지 않고 병합 정렬(merge sort)을 직접 구현한다.

병합 정렬 특징
- 시간 복잡도: 평균 O(n log n), 최악 O(n log n)
  (리스트를 절반씩 나누면 깊이가 log n, 각 깊이에서 병합 비용 합이 n)
- 공간 복잡도: O(n) (병합할 때 임시 리스트 사용)
- 안정 정렬(stable): 키가 같은 원소는 입력 순서를 그대로 유지한다.
  -> LOG --sort-by=date|author 에서 동률이면 위상정렬 순서가 유지된다.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, TypeVar

T = TypeVar("T")
KeyFunc = Callable[[T], Any]


def merge_sort(
    items: Iterable[T],
    key: KeyFunc | None = None,
    reverse: bool = False,
) -> list[T]:
    """items를 key 기준으로 정렬한 새 리스트를 돌려준다(원본은 바꾸지 않는다).

    Args:
        items: 정렬할 원소들.
        key: 비교 기준을 만드는 함수. None이면 원소 자체를 비교한다.
             예) key=lambda c: c.timestamp  (날짜 기준)
                 key=lambda c: c.author     (작성자 기준)
        reverse: True면 내림차순. 이때도 동률 원소의 입력 순서는 유지된다.
    """
    # key를 원소마다 한 번만 계산하도록 (키, 원소) 쌍으로 감싼다.
    pairs = [((key(item) if key is not None else item), item) for item in items]
    ordered = _sort_pairs(pairs, reverse)
    return [item for _, item in ordered]


def _sort_pairs(pairs: list[tuple[Any, T]], reverse: bool) -> list[tuple[Any, T]]:
    """분할 정복: 절반으로 나눠 각각 정렬한 뒤 병합한다."""
    if len(pairs) <= 1:
        return list(pairs)
    mid = len(pairs) // 2
    left = _sort_pairs(pairs[:mid], reverse)
    right = _sort_pairs(pairs[mid:], reverse)
    return _merge(left, right, reverse)


def _merge(
    left: list[tuple[Any, T]],
    right: list[tuple[Any, T]],
    reverse: bool,
) -> list[tuple[Any, T]]:
    """이미 정렬된 두 리스트를 하나로 합친다.

    오른쪽 원소가 '엄격하게' 앞설 때만 오른쪽을 먼저 꺼낸다.
    키가 같으면 항상 왼쪽(원래 앞에 있던 원소)을 먼저 꺼내므로 안정 정렬이 된다.
    """
    merged: list[tuple[Any, T]] = []
    i = j = 0
    while i < len(left) and j < len(right):
        if _comes_before(right[j][0], left[i][0], reverse):
            merged.append(right[j])
            j += 1
        else:
            merged.append(left[i])
            i += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


def _comes_before(a: Any, b: Any, reverse: bool) -> bool:
    """정렬 결과에서 키 a가 키 b보다 '엄격하게' 앞에 와야 하면 True."""
    return a > b if reverse else a < b
