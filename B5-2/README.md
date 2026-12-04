# Mini Git — 커밋 그래프로 배우는 자료구조와 알고리즘

**Python 3.10+ / CLI(REPL) / 외부 패키지 설치 불필요 / 필수 과제만 구현(보너스 제외)**

Git의 커밋 구조를 메모리 위에서 흉내 내는 작은 버전 관리 프로그램입니다.
커밋은 **DAG(방향성 비순환 그래프)** 의 노드이고, LOG·PATH·ANCESTORS·SEARCH는 각각
**위상정렬, BFS 최단 경로, BFS 조상 탐색, 역색인 검색** 으로 동작합니다.
정렬은 표준 정렬 API 없이 **병합 정렬을 직접 구현** 했습니다.

> 파일 내용은 추적하지 않습니다(커밋 메타데이터 중심). 데이터는 프로그램을 끄면 사라집니다.

---

## 1. 실행 방법

```bash
cd B5-2
python main.py
```

```text
Mini Git - type HELP for commands, EXIT to quit.
mini-git>
```

`exit` 또는 `quit`(또는 Ctrl+D / Ctrl+C)로 종료합니다.

### 테스트 실행

```bash
cd B5-2
python -m unittest discover -s tests -v
```

---

## 2. 폴더 구조

```text
B5-2/
├── main.py            # 엔트리 포인트: REPL 루프, 명령 → 핸들러 연결, 출력 포맷
├── cli_parser.py      # 명령 파싱: 대소문자 무시, 따옴표 인자, --key=value 옵션
├── repository.py      # 저장소 상태: 사용자, 브랜치, HEAD, 명령별 동작
├── commit_graph.py    # Commit 노드, CommitGraph(DAG), 위상정렬·BFS·조상 탐색, hash 생성
├── sorting.py         # 병합 정렬 직접 구현(안정 정렬, key/reverse 지원)
├── min_heap.py        # 최소 힙 직접 구현(위상정렬의 우선순위 큐)
├── inverted_index.py  # 역색인: keyword → 커밋, author → 커밋
├── tests/             # unittest (외부 패키지 없음)
│   ├── helpers.py
│   ├── test_sorting.py
│   ├── test_commit_graph.py
│   ├── test_inverted_index.py
│   └── test_cli.py
└── README.md
```

**알고리즘(탐색/정렬/인덱싱)은 모두 독립된 모듈의 함수·클래스** 로 분리했습니다.
`repository.py`는 이 함수들을 호출만 하고, `main.py`는 입력과 출력만 다룹니다.

```text
main.py ──▶ cli_parser.py          (문자열 → ParsedCommand)
   │
   └──▶ repository.py ──▶ commit_graph.py  ──▶ min_heap.py, sorting.py
                     ├──▶ inverted_index.py
                     └──▶ sorting.py
```

---

## 3. 명령어

명령어는 **대소문자를 구분하지 않습니다**(`INIT` = `init`). 공백이 있는 인자는 따옴표로 감쌉니다.

| 명령 | 설명 |
|---|---|
| `INIT <user_name>` | 저장소 초기화, `main` 브랜치 생성, HEAD를 `main`에 둠, 현재 사용자 설정. **이미 초기화된 상태면 이력은 유지하고 사용자만 바꿈** |
| `BRANCH <branch_name>` | 현재 HEAD 커밋을 가리키는 새 브랜치 생성. 커밋이 없으면 빈 브랜치 |
| `SWITCH <branch_name>` | HEAD를 해당 브랜치로 이동 |
| `COMMIT <message>` | 현재 HEAD를 부모로 하는 커밋 생성, 역색인 갱신 |
| `LOG` | 전체 커밋을 **부모가 항상 자식보다 먼저** 나오게 출력(위상정렬) |
| `LOG --sort-by=date\|author` | 날짜(오래된 순) / 작성자(이름 오름차순, 대소문자 무시)로 정렬 |
| `PATH <commit1> <commit2>` | 무방향 최단 경로. 여러 개면 사전순 최소 경로. 없으면 `No path` |
| `ANCESTORS <commit_hash>` | 모든 조상을 가까운 순으로 출력(자신 제외) |
| `SEARCH <keyword>` | 메시지에 **모든 단어**가 들어간 커밋(AND 검색) |
| `SEARCH --author=<name>` | 해당 작성자의 커밋(대소문자 무시) |
| `HELP` | 명령 목록 |
| `EXIT` / `QUIT` | 종료 |

### 인자 규칙

- 문자열 인자 하나를 받는 명령(`INIT`, `COMMIT`, `SEARCH`)은 따옴표가 없어도 남은 단어를 이어 붙여 받습니다.
  `commit Add login feature` → 메시지 `Add login feature`
- 개수가 정해진 명령(`BRANCH`, `SWITCH`, `PATH`, `ANCESTORS`)은 개수가 다르면 `Invalid args`입니다.
- 옵션은 `--이름=값` 형식만 허용합니다(`--author Bob`처럼 띄어 쓰면 `Invalid args`).
- 커밋 hash는 7자리를 정확히 입력합니다(대소문자 무시).

### 에러 메시지

| 상황 | 출력 |
|---|---|
| 인자 개수·형식 오류, 닫히지 않은 따옴표, 잘못된 옵션 | `Invalid args` |
| 없는 브랜치로 SWITCH | `Unknown branch: <name>` |
| 없는 커밋 hash | `Unknown commit: <hash>` |
| 이미 있는 브랜치 이름 | `Branch already exists: <name>` |
| INIT 전에 다른 명령 | `Not initialized. Use: INIT <user_name>` |
| 모르는 명령 | `Unknown command: <name>` |

---

## 4. 실행 예시

> 아래는 시각을 15분 간격으로 고정해 만든 출력입니다. 실제 실행하면 hash와 시각이 달라집니다.

```text
mini-git> init "Alice"
Initialized repository.
Current branch: main
Current user: Alice

mini-git> commit "Initial commit"
[main (root-commit) 2c542ee] Initial commit

mini-git> branch feature
Created branch: feature

mini-git> switch feature
Switched to branch: feature

mini-git> commit "Add login feature"
[feature ae7deb2] Add login feature

mini-git> switch main
Switched to branch: main

mini-git> commit "Add payment feature"
[main 0417f6a] Add payment feature

mini-git> log
commit 2c542ee (Alice, 2024-01-15 09:00:00) [main]
Initial commit
commit ae7deb2 (Alice, 2024-01-15 09:15:00) [feature]
Add login feature
commit 0417f6a (Alice, 2024-01-15 09:30:00) [main]
Add payment feature

mini-git> path ae7deb2 0417f6a
Path: ae7deb2 -> 2c542ee -> 0417f6a

mini-git> ancestors 0417f6a
Ancestors of 0417f6a (1):
- 2c542ee: Initial commit (distance 1)

mini-git> search "login"
Found 1 commit:
- ae7deb2: Add login feature (Alice)

mini-git> init "Bob"
Repository already initialized. History kept, user changed.
Current branch: main
Current user: Bob

mini-git> commit "Fix login bug"
[main 61bac0e] Fix login bug

mini-git> search "login bug"
Found 1 commit:
- 61bac0e: Fix login bug (Bob)

mini-git> search --author=alice
Found 3 commits:
- 2c542ee: Initial commit (Alice)
- ae7deb2: Add login feature (Alice)
- 0417f6a: Add payment feature (Alice)

mini-git> log --sort-by=author
commit 2c542ee (Alice, 2024-01-15 09:00:00) [main]
Initial commit
commit ae7deb2 (Alice, 2024-01-15 09:15:00) [feature]
Add login feature
commit 0417f6a (Alice, 2024-01-15 09:30:00) [main]
Add payment feature
commit 61bac0e (Bob, 2024-01-15 09:45:00) [main]
Fix login bug

mini-git> path 2c542ee zzzzzzz
Unknown commit: zzzzzzz

mini-git> switch develop
Unknown branch: develop

mini-git> path onlyone
Invalid args
```

### `No path`가 나오는 경우

루트 커밋이 하나뿐이면 모든 커밋이 (무방향으로) 이어져 있어서 `No path`가 나올 수 없습니다.
**첫 커밋 전에 만든 브랜치는 빈 브랜치** 가 되고, 그 브랜치의 첫 커밋은 별도의 루트가 됩니다.

```text
mini-git> init Alice
Initialized repository.
Current branch: main
Current user: Alice

mini-git> branch docs
Created branch: docs (no commits yet)

mini-git> commit "Initial commit"
[main (root-commit) 2c542ee] Initial commit

mini-git> switch docs
Switched to branch: docs

mini-git> commit "Write docs"
[docs (root-commit) 51dd79f] Write docs

mini-git> path 2c542ee 51dd79f
No path
```

---

## 5. 설계 결정

구현 전에 질문하고 답하며 정한 내용입니다.

| 주제 | 결정 | 이유 |
|---|---|---|
| 파일 구조 | 역할별 모듈 분리 | 알고리즘을 독립 함수로 두고 따로 테스트하기 위해 |
| 커밋 hash | `(순번, nonce, author, message, timestamp, parents)`의 SHA-1 앞 7자리, 이미 있으면 nonce+1로 재생성 | Git과 비슷한 모양. **길이가 고정이라 PATH의 사전순 비교가 단순해짐** |
| 정렬 | 병합 정렬 | 최악도 O(n log n), **안정 정렬**이라 동률이면 위상 순서 유지 |
| LOG 범위 | 저장소의 전체 커밋 + 커밋을 만든 브랜치 표시 `[main]` | 과제 예시와 같은 출력 |
| 위상정렬 | Kahn 알고리즘 + 동시에 가능하면 **먼저 만든 커밋 우선**(최소 힙) | 출력이 결정적이고 시간 흐름과 맞음 |
| PATH | 도착점에서 BFS로 거리 계산 → 출발점부터 **거리가 1 줄어드는 이웃 중 hash 최소** 선택 | O(V+E), 정답임을 설명하기 쉬움 |
| ANCESTORS | 레벨 BFS, **가까운 순**, 같은 거리는 hash 사전순, 자신 제외, 거리 표시 | merge가 있어도 한 번씩만 출력 |
| SEARCH 여러 단어 | AND(교집합) | 역색인 목록 교집합을 보여주기 좋음 |
| 따옴표 없는 인자 | 문자열 인자는 이어 붙여 허용, 개수 고정 인자는 엄격 | 편의성과 규칙의 균형 |
| `--sort-by=date` | 오래된 순(오름차순) | author 정렬과 방향 통일 |
| INIT 재실행 | 이력 유지, 사용자만 변경 | 작성자 여러 명을 만들어 author 검색/정렬을 확인할 수 있게 |
| 커밋 전 BRANCH | 빈 브랜치 허용 | 루트가 여러 개인 그래프를 만들어 `No path` 재현 |
| 키워드 정규화 | 공백 split + lower + **앞뒤 문장부호 제거** | `bug.`도 `bug`로 찾기 위해(과제 최소 기준에 한 단계 추가) |

---

## 6. 핵심 개념 정리

### 6-1. 커밋 그래프는 왜 DAG인가?

- 각 커밋은 부모 커밋의 hash를 가집니다 → **방향 간선 (자식 → 부모)**.
- 부모는 0개(루트), 1개(일반 커밋), 2개 이상(merge)일 수 있어서 트리가 아니라 **그래프** 입니다.
- 새 커밋은 **이미 존재하는 커밋만** 부모로 삼을 수 있습니다(`CommitGraph.add`가 검사).
  새 간선은 항상 "새 노드 → 과거 노드" 방향이므로 과거에서 미래로 돌아오는 간선이 없고, **사이클이 생길 수 없습니다.**
- 커밋은 hash를 키로 한 `dict`에 저장해서 **hash 조회가 평균 O(1)** 입니다.

### 6-2. LOG: "부모가 먼저" = 위상정렬(Kahn 알고리즘)

1. 커밋마다 "아직 출력하지 않은 부모 수"(진입차수)를 셉니다.
2. 진입차수가 0인 커밋(루트)을 최소 힙에 넣습니다. 키는 생성 순번(seq)입니다.
3. 힙에서 하나 꺼내 출력하고, 그 자식들의 진입차수를 1씩 줄여 0이 되면 힙에 넣습니다.
4. 출력 개수가 전체보다 적으면 사이클이 있다는 뜻입니다(DAG 검증 효과).

- 시간 복잡도: **O((V + E) log V)** (힙 연산 때문에 log V)
- 최신순 나열(timestamp 정렬)은 시계가 틀리면 부모-자식 순서가 깨질 수 있지만,
  위상정렬은 **그래프 구조만으로** 순서를 보장합니다(테스트 `test_sort_by_date_differs_from_topological_order`).

### 6-3. PATH: 무방향 BFS 최단 경로 + 사전순 최소

- 간선을 무방향으로 보면 이웃 = 부모 + 자식입니다. 가중치가 없으므로 **BFS가 최단 거리** 를 줍니다.
- 방법
  1. **도착점에서** BFS를 돌려 모든 노드의 "도착점까지 거리"를 구합니다.
  2. 출발점에서 시작해, 거리가 정확히 1 줄어드는 이웃 중 **hash가 가장 작은 것** 을 고릅니다.
- 왜 사전순 최소인가?
  최단 경로들은 노드 수가 같고 hash 길이도 7자리로 같아서, `"h1->h2->..."` 문자열 비교는
  "처음 달라지는 위치의 hash 비교"와 같습니다. 매 위치에서 가능한 최소 hash를 고르면 항상 이깁니다.
  거리가 1씩 줄어드는 이웃만 고르므로 고른 길은 반드시 도착점까지 이어집니다.
- 시간 복잡도: **O(V + E)**

### 6-4. ANCESTORS: 부모 방향 BFS

- 부모 방향으로만 레벨 단위 BFS를 돌고, `visited` 집합으로 같은 조상을 두 번 출력하지 않습니다
  (merge 커밋은 같은 조상에 여러 경로로 도달할 수 있음).
- 시간 복잡도: **O(V + E)** + 같은 거리끼리 hash 정렬 O(V log V)

### 6-5. 정렬: 병합 정렬

| 항목 | 값 |
|---|---|
| 평균 시간 | O(n log n) |
| 최악 시간 | O(n log n) |
| 추가 공간 | O(n) |
| 안정 정렬 | **예** |

- 리스트를 절반으로 계속 나누면 깊이가 log n이고, 각 깊이에서 병합 비용 합이 n이라 n log n입니다.
- 병합할 때 **오른쪽 원소가 엄격히 작을 때만** 오른쪽을 먼저 꺼내므로, 키가 같으면 원래 순서가 유지됩니다(안정).
- `merge_sort(items, key=..., reverse=...)` 형태라 **비교 기준을 함수로 바꿔 끼울 수 있습니다.**
  `repository.SORT_KEYS`에 `date`, `author` 키 함수가 있습니다.
- 참고: 퀵 정렬은 평균 O(n log n), 최악 O(n²), 불안정. 삽입 정렬은 O(n²), 안정.

### 6-6. 역색인(Inverted Index)

```text
keyword 인덱스                     author 인덱스
"add"     -> [ae7deb2, 0417f6a]    "alice" -> [2c542ee, ae7deb2, 0417f6a]
"login"   -> [ae7deb2, 61bac0e]    "bob"   -> [61bac0e]
"payment" -> [0417f6a]
```

- 커밋할 때 메시지를 토큰으로 나눠 `토큰 → 커밋 목록`에 추가합니다(커밋당 O(L), L은 메시지 길이).
- 검색할 때는 `dict`에서 토큰 목록을 바로 꺼냅니다.

| 방법 | 검색 1회 비용 |
|---|---|
| 모든 커밋 순회 | O(N × L) — 커밋 수 N에 비례 |
| 역색인 | O(1) 조회 + 결과 길이 K → **O(K)** |

- 여러 단어(AND)는 **가장 짧은 목록을 기준** 으로 나머지 목록(set)과 교집합을 구해 비용을 줄입니다.

---

## 7. 과제 제약 준수

- [x] 표준 정렬 API 미사용 — 병합 정렬과 최소 힙을 직접 구현 (`tests/test_cli.py`의 `ConstraintTest`가 소스를 검사)
- [x] 그래프 전용 라이브러리 미사용 — `dict`, `list`, `set`, `collections.deque`만 사용
- [x] 알고리즘 로직을 독립 함수·클래스로 분리, 주요 함수에 docstring 작성
- [x] 커밋 hash 세션 내 유일(충돌 시 재생성)
- [x] 파일 내용 추적, 네트워크, 파일 저장 없음(메모리에서만 동작)

---

## 8. 한계와 확장 아이디어

- 보너스(`DIFF`, `MERGE`, 정렬 성능 비교)는 구현하지 않았습니다.
  단, `CommitGraph`와 탐색 알고리즘은 부모가 여러 개인 커밋(merge)을 이미 지원하며 테스트로 검증합니다.
- hash 앞부분만 입력하는 축약 hash는 지원하지 않습니다.
- 한국어 조사("로그인을")는 별도 형태소 분석 없이 하나의 토큰으로 색인됩니다.
