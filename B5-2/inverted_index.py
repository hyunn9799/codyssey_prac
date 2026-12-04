"""역색인(Inverted Index).

책 뒤의 '찾아보기'처럼 '단어 -> 그 단어가 나오는 커밋 목록'을 미리 만들어 둔다.

- keyword 인덱스: 토큰 -> [commit_hash, ...]
- author  인덱스: 작성자 -> [commit_hash, ...]

순회 검색과 비교 (N: 커밋 수, L: 메시지 평균 길이)
- 순회 검색: 매 검색마다 모든 커밋 메시지를 확인 -> O(N * L)
- 역색인   : dict에서 토큰 조회 O(1) + 결과 목록 길이 K만큼 -> O(K)
  (색인 비용은 커밋할 때 메시지 길이만큼 한 번만 낸다: O(L))
"""

from __future__ import annotations

import string

_PUNCTUATION = string.punctuation


def normalize_token(raw: str) -> str:
    """토큰 정규화: 소문자로 바꾸고 앞뒤 문장부호를 떼어낸다('Bug.' -> 'bug')."""
    return raw.lower().strip(_PUNCTUATION)


def tokenize(text: str) -> list[str]:
    """공백 기준 split 후 정규화. 빈 토큰은 버린다."""
    tokens = []
    for raw in text.split():
        token = normalize_token(raw)
        if token:
            tokens.append(token)
    return tokens


def normalize_author(name: str) -> str:
    """작성자 키 정규화: 대소문자 무시, 연속 공백 하나로."""
    return " ".join(name.split()).lower()


class InvertedIndex:
    """keyword/author 두 종류의 역색인. 값 목록은 커밋 생성 순서를 유지한다."""

    def __init__(self) -> None:
        self._by_keyword: dict[str, list[str]] = {}
        self._by_author: dict[str, list[str]] = {}

    def add(self, commit_hash: str, message: str, author: str) -> None:
        """새 커밋을 두 인덱스에 등록한다. 한 메시지 안의 중복 토큰은 한 번만 넣는다."""
        seen: set[str] = set()
        for token in tokenize(message):
            if token in seen:
                continue
            seen.add(token)
            self._by_keyword.setdefault(token, []).append(commit_hash)
        self._by_author.setdefault(normalize_author(author), []).append(commit_hash)

    def search_keywords(self, query: str) -> list[str]:
        """query의 모든 토큰을 포함하는 커밋 hash 목록(AND, 생성 순서).

        가장 짧은 후보 목록을 기준으로 나머지 목록(set)과 교집합을 구한다.
        -> 비용은 가장 짧은 목록 길이에 비례한다.
        """
        tokens = tokenize(query)
        if not tokens:
            return []

        postings: list[list[str]] = []
        for token in tokens:
            hashes = self._by_keyword.get(token)
            if not hashes:
                return []  # 하나라도 없는 단어가 있으면 AND 결과는 비어 있다.
            postings.append(hashes)

        base_index = 0
        for i in range(1, len(postings)):
            if len(postings[i]) < len(postings[base_index]):
                base_index = i
        others = [set(p) for i, p in enumerate(postings) if i != base_index]

        result = []
        for commit_hash in postings[base_index]:
            if all(commit_hash in other for other in others):
                result.append(commit_hash)
        return result

    def search_author(self, name: str) -> list[str]:
        """작성자의 커밋 hash 목록(대소문자 무시, 생성 순서)."""
        return list(self._by_author.get(normalize_author(name), []))
