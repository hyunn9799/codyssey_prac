"""역색인 테스트."""

import unittest

import helpers  # noqa: F401  (경로 설정)
from inverted_index import InvertedIndex, tokenize


class TokenizeTest(unittest.TestCase):
    def test_split_and_lower(self):
        self.assertEqual(tokenize("Add Login Feature"), ["add", "login", "feature"])

    def test_strips_surrounding_punctuation(self):
        self.assertEqual(tokenize("Fix bug. (login)"), ["fix", "bug", "login"])

    def test_drops_punctuation_only_tokens(self):
        self.assertEqual(tokenize("wip - !!"), ["wip"])


class InvertedIndexTest(unittest.TestCase):
    def setUp(self):
        self.index = InvertedIndex()
        self.index.add("c1", "Initial commit", "Alice")
        self.index.add("c2", "Add login feature", "Alice")
        self.index.add("c3", "Add payment feature", "Bob")
        self.index.add("c4", "Fix login login bug", "bob")

    def test_single_keyword_case_insensitive(self):
        self.assertEqual(self.index.search_keywords("LOGIN"), ["c2", "c4"])

    def test_multiple_keywords_are_and(self):
        self.assertEqual(self.index.search_keywords("add feature"), ["c2", "c3"])
        self.assertEqual(self.index.search_keywords("login feature"), ["c2"])

    def test_missing_keyword(self):
        self.assertEqual(self.index.search_keywords("deploy"), [])
        self.assertEqual(self.index.search_keywords("login deploy"), [])

    def test_duplicate_token_indexed_once(self):
        self.assertEqual(self.index.search_keywords("login"), ["c2", "c4"])

    def test_author_index_case_insensitive(self):
        self.assertEqual(self.index.search_author("alice"), ["c1", "c2"])
        self.assertEqual(self.index.search_author("BOB"), ["c3", "c4"])
        self.assertEqual(self.index.search_author("Carol"), [])


if __name__ == "__main__":
    unittest.main()
