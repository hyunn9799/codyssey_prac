"""REPL 명령 단위의 통합 테스트(MiniGitShell.execute)."""

import os
import re
import unittest
from datetime import datetime

from helpers import PROJECT_ROOT, ListClock, StepClock  # 경로 설정을 위해 먼저 import
from main import MiniGitShell
from repository import Repository

HASH_IN_COMMIT_OUTPUT = re.compile(r"^\[[^\]]* ([0-9a-f]{7})\] ")


class ShellTestCase(unittest.TestCase):
    def setUp(self):
        self.shell = MiniGitShell(Repository(clock=StepClock()))

    def run_cmd(self, line):
        return self.shell.execute(line)

    def commit(self, message):
        """COMMIT을 실행하고 출력에서 hash를 뽑아 돌려준다."""
        output = self.run_cmd(f'commit "{message}"')
        match = HASH_IN_COMMIT_OUTPUT.match(output)
        self.assertIsNotNone(match, output)
        return match.group(1)


class ExampleScenarioTest(ShellTestCase):
    """과제 문서의 실행 예시 흐름."""

    def setUp(self):
        super().setUp()
        self.run_cmd('init "Alice"')
        self.c1 = self.commit("Initial commit")
        self.run_cmd("branch feature")
        self.run_cmd("switch feature")
        self.c2 = self.commit("Add login feature")
        self.run_cmd("switch main")
        self.c3 = self.commit("Add payment feature")

    def test_log_parent_first_with_branch_label(self):
        self.assertEqual(
            self.run_cmd("log"),
            "\n".join(
                [
                    f"commit {self.c1} (Alice, 2024-01-15 09:00:00) [main]",
                    "Initial commit",
                    f"commit {self.c2} (Alice, 2024-01-15 09:15:00) [feature]",
                    "Add login feature",
                    f"commit {self.c3} (Alice, 2024-01-15 09:30:00) [main]",
                    "Add payment feature",
                ]
            ),
        )

    def test_path(self):
        self.assertEqual(self.run_cmd(f"path {self.c1} {self.c3}"), f"Path: {self.c1} -> {self.c3}")
        self.assertEqual(
            self.run_cmd(f"path {self.c2} {self.c3}"),
            f"Path: {self.c2} -> {self.c1} -> {self.c3}",
        )

    def test_search(self):
        self.assertEqual(
            self.run_cmd('search "login"'),
            f"Found 1 commit:\n- {self.c2}: Add login feature (Alice)",
        )

    def test_ancestors(self):
        self.assertEqual(
            self.run_cmd(f"ancestors {self.c3}"),
            f"Ancestors of {self.c3} (1):\n- {self.c1}: Initial commit (distance 1)",
        )
        self.assertEqual(
            self.run_cmd(f"ancestors {self.c1}"),
            f"No ancestors: {self.c1} is a root commit.",
        )

    def test_commands_are_case_insensitive(self):
        self.assertEqual(self.run_cmd("LOG"), self.run_cmd("log"))
        self.assertEqual(self.run_cmd("Switch feature"), "Switched to branch: feature")


class CommitAndBranchTest(ShellTestCase):
    def test_before_init(self):
        self.assertEqual(self.run_cmd('commit "x"'), "Not initialized. Use: INIT <user_name>")
        self.assertEqual(self.run_cmd("log"), "Not initialized. Use: INIT <user_name>")

    def test_init_output(self):
        self.assertEqual(
            self.run_cmd('init "Alice Kim"'),
            "Initialized repository.\nCurrent branch: main\nCurrent user: Alice Kim",
        )

    def test_root_commit_output(self):
        self.run_cmd("init Alice")
        output = self.run_cmd('commit "Initial commit"')
        self.assertRegex(output, r"^\[main \(root-commit\) [0-9a-f]{7}\] Initial commit$")

    def test_unquoted_message_is_joined(self):
        self.run_cmd("init Alice")
        output = self.run_cmd("commit Add login feature")
        self.assertTrue(output.endswith("] Add login feature"), output)

    def test_hashes_are_unique(self):
        self.run_cmd("init Alice")
        hashes = {self.commit("same message") for _ in range(50)}
        self.assertEqual(len(hashes), 50)

    def test_branch_errors(self):
        self.run_cmd("init Alice")
        self.assertEqual(self.run_cmd("switch nope"), "Unknown branch: nope")
        self.assertEqual(self.run_cmd("branch main"), "Branch already exists: main")
        self.assertEqual(self.run_cmd("switch main"), "Already on branch: main")
        self.assertEqual(self.run_cmd("branch"), "Invalid args")
        self.assertEqual(self.run_cmd("branch a b"), "Invalid args")

    def test_reinit_changes_user_and_keeps_history(self):
        self.run_cmd("init Alice")
        first = self.commit("Initial commit")
        output = self.run_cmd("init Bob")
        self.assertTrue(output.startswith("Repository already initialized."), output)
        self.assertIn("Current user: Bob", output)
        second = self.commit("Bob work")
        self.assertIn(f"Path: {first} -> {second}", self.run_cmd(f"path {first} {second}"))

    def test_unborn_branch_creates_separate_root(self):
        self.run_cmd("init Alice")
        self.assertEqual(self.run_cmd("branch docs"), "Created branch: docs (no commits yet)")
        main_root = self.commit("Initial commit")
        self.run_cmd("switch docs")
        docs_root = self.commit("Write docs")
        self.assertEqual(self.run_cmd(f"path {main_root} {docs_root}"), "No path")
        self.assertEqual(
            self.run_cmd(f"ancestors {docs_root}"),
            f"No ancestors: {docs_root} is a root commit.",
        )


class LogSortTest(ShellTestCase):
    def test_sort_by_author_is_stable(self):
        self.run_cmd("init Carol")
        c1 = self.commit("one")
        self.run_cmd("init alice")
        c2 = self.commit("two")
        self.run_cmd("init Bob")
        c3 = self.commit("three")
        self.run_cmd("init Alice")
        c4 = self.commit("four")
        output = self.run_cmd("log --sort-by=author")
        order = re.findall(r"^commit ([0-9a-f]{7})", output, flags=re.MULTILINE)
        # alice/Alice는 대소문자 무시로 동률 -> 원래(위상) 순서 유지
        self.assertEqual(order, [c2, c4, c3, c1])

    def test_sort_by_date_differs_from_topological_order(self):
        # 시계가 거꾸로 가는 상황: 자식이 부모보다 이른 시각을 가진다.
        clock = ListClock(
            [datetime(2024, 1, 15, 9, 30), datetime(2024, 1, 15, 9, 0), datetime(2024, 1, 15, 9, 15)]
        )
        self.shell = MiniGitShell(Repository(clock=clock))
        self.run_cmd("init Alice")
        c1 = self.commit("first")
        c2 = self.commit("second")
        c3 = self.commit("third")
        topo = re.findall(r"^commit ([0-9a-f]{7})", self.run_cmd("log"), flags=re.MULTILINE)
        by_date = re.findall(
            r"^commit ([0-9a-f]{7})", self.run_cmd("LOG --SORT-BY=DATE"), flags=re.MULTILINE
        )
        self.assertEqual(topo, [c1, c2, c3])  # 부모가 항상 먼저
        self.assertEqual(by_date, [c2, c3, c1])  # 시각 오름차순

    def test_invalid_sort_option(self):
        self.run_cmd("init Alice")
        self.assertEqual(self.run_cmd("log --sort-by=size"), "Invalid args")
        self.assertEqual(self.run_cmd("log --sort-by"), "Invalid args")
        self.assertEqual(self.run_cmd("log extra"), "Invalid args")

    def test_empty_log(self):
        self.run_cmd("init Alice")
        self.assertEqual(self.run_cmd("log"), "No commits yet.")


class SearchTest(ShellTestCase):
    def setUp(self):
        super().setUp()
        self.run_cmd("init Alice")
        self.c1 = self.commit("Add login feature")
        self.run_cmd('init "Bob"')
        self.c2 = self.commit("Fix login bug.")

    def test_keyword_and_author(self):
        self.assertEqual(
            self.run_cmd("search login"),
            f"Found 2 commits:\n- {self.c1}: Add login feature (Alice)\n- {self.c2}: Fix login bug. (Bob)",
        )
        self.assertEqual(
            self.run_cmd('search "login bug"'),
            f"Found 1 commit:\n- {self.c2}: Fix login bug. (Bob)",
        )
        self.assertEqual(
            self.run_cmd("search --author=bob"),
            f"Found 1 commit:\n- {self.c2}: Fix login bug. (Bob)",
        )

    def test_no_result_and_invalid(self):
        self.assertEqual(self.run_cmd("search deploy"), "No commits found.")
        self.assertEqual(self.run_cmd("search"), "Invalid args")
        self.assertEqual(self.run_cmd("search login --author=Bob"), "Invalid args")
        self.assertEqual(self.run_cmd("search --name=Bob"), "Invalid args")


class ParserAndErrorTest(ShellTestCase):
    def test_errors(self):
        self.run_cmd("init Alice")
        c1 = self.commit("Initial commit")
        self.assertEqual(self.run_cmd("path"), "Invalid args")
        self.assertEqual(self.run_cmd(f"path {c1}"), "Invalid args")
        self.assertEqual(self.run_cmd(f"path {c1} zzzzzzz"), "Unknown commit: zzzzzzz")
        self.assertEqual(self.run_cmd("ancestors 1234567"), "Unknown commit: 1234567")
        self.assertEqual(self.run_cmd('commit "unclosed'), "Invalid args")
        self.assertEqual(self.run_cmd("commit"), "Invalid args")
        self.assertEqual(self.run_cmd("push origin"), "Unknown command: push")
        self.assertEqual(self.run_cmd("   "), "")

    def test_hash_is_case_insensitive(self):
        self.run_cmd("init Alice")
        c1 = self.commit("Initial commit")
        self.assertEqual(self.run_cmd(f"path {c1.upper()} {c1}"), f"Path: {c1}")

    def test_exit_and_quit(self):
        for word in ("exit", "QUIT"):
            shell = MiniGitShell()
            self.assertEqual(shell.execute(word), "Bye.")
            self.assertFalse(shell.running)


class ConstraintTest(unittest.TestCase):
    """과제 제약: 표준 정렬 API와 그래프 라이브러리를 쓰지 않는다."""

    FORBIDDEN = ["sorted" + "(", ".sort" + "(", "import " + "heapq", "import " + "networkx", "import " + "bisect"]

    def test_source_files_do_not_use_forbidden_apis(self):
        for name in os.listdir(PROJECT_ROOT):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(PROJECT_ROOT, name), encoding="utf-8") as f:
                source = f.read()
            for pattern in self.FORBIDDEN:
                self.assertNotIn(pattern, source, f"{name} uses {pattern}")


if __name__ == "__main__":
    unittest.main()
