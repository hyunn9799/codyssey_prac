"""커밋 그래프(DAG)와 탐색 알고리즘 테스트."""

import unittest

from helpers import BASE_TIME, build_graph  # 경로 설정을 위해 먼저 import
from commit_graph import (
    GraphError,
    find_ancestors,
    generate_commit_hash,
    shortest_path,
    topological_order,
)

# 다이아몬드(merge) 그래프:
#
#        bbbbbbb
#       /       \
# aaaaaaa         ddddddd   (ddddddd의 부모: ccccccc, bbbbbbb)
#       \       /
#        ccccccc
DIAMOND = [
    ("aaaaaaa", ()),
    ("ccccccc", ("aaaaaaa",)),
    ("bbbbbbb", ("aaaaaaa",)),
    ("ddddddd", ("ccccccc", "bbbbbbb")),
]


class CommitGraphTest(unittest.TestCase):
    def test_unknown_parent_is_rejected(self):
        # 존재하지 않는 부모를 가리킬 수 없으므로 사이클이 생길 수 없다.
        with self.assertRaises(GraphError):
            build_graph([("aaaaaaa", ("zzzzzzz",))])

    def test_duplicate_hash_is_rejected(self):
        with self.assertRaises(GraphError):
            build_graph([("aaaaaaa", ()), ("aaaaaaa", ())])

    def test_neighbors_are_undirected(self):
        graph = build_graph(DIAMOND)
        self.assertEqual(set(graph.neighbors("aaaaaaa")), {"bbbbbbb", "ccccccc"})
        self.assertEqual(set(graph.neighbors("ddddddd")), {"bbbbbbb", "ccccccc"})


class TopologicalOrderTest(unittest.TestCase):
    def test_parents_come_before_children(self):
        graph = build_graph(DIAMOND)
        order = [c.hash for c in topological_order(graph)]
        position = {h: i for i, h in enumerate(order)}
        for commit in graph.commits():
            for parent in commit.parents:
                self.assertLess(position[parent], position[commit.hash])

    def test_ties_follow_creation_order(self):
        graph = build_graph(DIAMOND)
        order = [c.hash for c in topological_order(graph)]
        self.assertEqual(order, ["aaaaaaa", "ccccccc", "bbbbbbb", "ddddddd"])

    def test_multiple_roots(self):
        graph = build_graph([("r1r1r1r", ()), ("r2r2r2r", ()), ("c1c1c1c", ("r2r2r2r",))])
        order = [c.hash for c in topological_order(graph)]
        self.assertEqual(order, ["r1r1r1r", "r2r2r2r", "c1c1c1c"])


class ShortestPathTest(unittest.TestCase):
    def test_same_commit(self):
        graph = build_graph(DIAMOND)
        self.assertEqual(shortest_path(graph, "aaaaaaa", "aaaaaaa"), ["aaaaaaa"])

    def test_lexicographically_smallest_among_shortest(self):
        graph = build_graph(DIAMOND)
        # 길이 2 경로가 a->b->d, a->c->d 두 개 -> 사전순으로 작은 b 경로
        self.assertEqual(
            shortest_path(graph, "aaaaaaa", "ddddddd"),
            ["aaaaaaa", "bbbbbbb", "ddddddd"],
        )
        self.assertEqual(
            shortest_path(graph, "ddddddd", "aaaaaaa"),
            ["ddddddd", "bbbbbbb", "aaaaaaa"],
        )

    def test_path_between_siblings_goes_through_common_parent(self):
        graph = build_graph(DIAMOND)
        # b와 c는 a를 거치거나 d를 거쳐 갈 수 있다(둘 다 길이 2) -> a가 사전순으로 작다.
        self.assertEqual(
            shortest_path(graph, "bbbbbbb", "ccccccc"),
            ["bbbbbbb", "aaaaaaa", "ccccccc"],
        )

    def test_prefers_shorter_over_lexicographically_smaller(self):
        # a - b - c - d 일직선 + a - e - d 지름길. a->e->d(2칸)가 a->b->c->d(3칸)보다 우선.
        graph = build_graph(
            [
                ("aaaaaaa", ()),
                ("bbbbbbb", ("aaaaaaa",)),
                ("ccccccc", ("bbbbbbb",)),
                ("eeeeeee", ("aaaaaaa",)),
                ("ddddddd", ("ccccccc", "eeeeeee")),
            ]
        )
        self.assertEqual(
            shortest_path(graph, "aaaaaaa", "ddddddd"),
            ["aaaaaaa", "eeeeeee", "ddddddd"],
        )

    def test_no_path_between_separate_roots(self):
        graph = build_graph([("aaaaaaa", ()), ("bbbbbbb", ())])
        self.assertIsNone(shortest_path(graph, "aaaaaaa", "bbbbbbb"))


class AncestorsTest(unittest.TestCase):
    def test_linear_history_by_distance(self):
        graph = build_graph(
            [("aaaaaaa", ()), ("bbbbbbb", ("aaaaaaa",)), ("ccccccc", ("bbbbbbb",))]
        )
        self.assertEqual(
            find_ancestors(graph, "ccccccc"),
            [("bbbbbbb", 1), ("aaaaaaa", 2)],
        )

    def test_merge_visits_each_ancestor_once(self):
        graph = build_graph(DIAMOND)
        # 같은 거리(1)는 hash 사전순, a는 두 경로로 만나지만 한 번만.
        self.assertEqual(
            find_ancestors(graph, "ddddddd"),
            [("bbbbbbb", 1), ("ccccccc", 1), ("aaaaaaa", 2)],
        )

    def test_root_has_no_ancestors(self):
        graph = build_graph(DIAMOND)
        self.assertEqual(find_ancestors(graph, "aaaaaaa"), [])


class CommitHashTest(unittest.TestCase):
    def test_hash_format(self):
        value = generate_commit_hash(0, "Alice", "msg", BASE_TIME, (), lambda h: False)
        self.assertEqual(len(value), 7)
        int(value, 16)  # 16진수가 아니면 ValueError

    def test_collision_is_retried(self):
        first = generate_commit_hash(0, "Alice", "msg", BASE_TIME, (), lambda h: False)
        second = generate_commit_hash(0, "Alice", "msg", BASE_TIME, (), lambda h: h == first)
        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
