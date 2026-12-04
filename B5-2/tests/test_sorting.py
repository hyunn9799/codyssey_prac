"""병합 정렬과 최소 힙 테스트."""

import random
import unittest
from collections import Counter

import helpers  # noqa: F401  (경로 설정)
from min_heap import MinHeap
from sorting import merge_sort


def is_non_decreasing(values):
    return all(values[i] <= values[i + 1] for i in range(len(values) - 1))


class MergeSortTest(unittest.TestCase):
    def test_basic_cases(self):
        self.assertEqual(merge_sort([]), [])
        self.assertEqual(merge_sort([1]), [1])
        self.assertEqual(merge_sort([3, 1, 2]), [1, 2, 3])
        self.assertEqual(merge_sort([5, 4, 3, 2, 1]), [1, 2, 3, 4, 5])
        self.assertEqual(merge_sort([2, 1, 2, 1]), [1, 1, 2, 2])

    def test_does_not_modify_input(self):
        data = [3, 1, 2]
        merge_sort(data)
        self.assertEqual(data, [3, 1, 2])

    def test_random_inputs_are_sorted_permutations(self):
        rng = random.Random(42)
        for size in (0, 1, 2, 7, 50, 333):
            data = [rng.randint(-20, 20) for _ in range(size)]
            result = merge_sort(data)
            self.assertTrue(is_non_decreasing(result))
            self.assertEqual(Counter(result), Counter(data))

    def test_key_function(self):
        words = ["ccc", "a", "bb"]
        self.assertEqual(merge_sort(words, key=len), ["a", "bb", "ccc"])

    def test_stable_for_equal_keys(self):
        records = [("bob", 1), ("alice", 2), ("bob", 3), ("alice", 4)]
        result = merge_sort(records, key=lambda r: r[0])
        self.assertEqual(result, [("alice", 2), ("alice", 4), ("bob", 1), ("bob", 3)])

    def test_reverse_is_still_stable(self):
        records = [("a", 1), ("b", 2), ("a", 3), ("b", 4)]
        result = merge_sort(records, key=lambda r: r[0], reverse=True)
        self.assertEqual(result, [("b", 2), ("b", 4), ("a", 1), ("a", 3)])


class MinHeapTest(unittest.TestCase):
    def test_pops_in_ascending_order(self):
        rng = random.Random(7)
        data = [rng.randint(0, 100) for _ in range(200)]
        heap = MinHeap()
        for value in data:
            heap.push(value)
        popped = [heap.pop() for _ in range(len(data))]
        self.assertTrue(is_non_decreasing(popped))
        self.assertEqual(Counter(popped), Counter(data))
        self.assertFalse(heap)

    def test_pop_empty_raises(self):
        with self.assertRaises(IndexError):
            MinHeap().pop()


if __name__ == "__main__":
    unittest.main()
