"""Mini Git 엔트리 포인트.

실행: python main.py

mini-git> 프롬프트에서 명령을 입력하면 [파싱 -> 실행 -> 출력]을 반복한다.
exit 또는 quit(또는 Ctrl+D / Ctrl+C)로 종료한다.
"""

from __future__ import annotations

from typing import Callable

from cli_parser import ParsedCommand, ParseError, allow_options, exact_args, parse_line, text_arg
from commit_graph import Commit
from repository import SORT_KEYS, MiniGitError, Repository

PROMPT = "mini-git> "
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

HELP_TEXT = """\
Commands (case-insensitive, quote arguments that contain spaces):
  INIT <user_name>              Initialize repository / change current user
  BRANCH <branch_name>          Create a branch at HEAD
  SWITCH <branch_name>          Move HEAD to a branch
  COMMIT <message>              Create a commit whose parent is HEAD
  LOG [--sort-by=date|author]   Show commits (default: parents before children)
  PATH <commit1> <commit2>      Shortest path between two commits
  ANCESTORS <commit_hash>       All ancestors of a commit
  SEARCH <keyword>              Commits whose message contains every word
  SEARCH --author=<name>        Commits by an author
  HELP                          Show this help
  EXIT | QUIT                   Quit"""


# ---------------------------------------------------------------------------
# 출력 포맷
# ---------------------------------------------------------------------------


def format_commit_header(commit: Commit) -> str:
    """LOG 한 항목의 첫 줄: commit <hash> (<author>, <time>) [<branch>]"""
    when = commit.timestamp.strftime(TIME_FORMAT)
    return f"commit {commit.hash} ({commit.author}, {when}) [{commit.branch}]"


def format_log(commits: list[Commit]) -> str:
    if not commits:
        return "No commits yet."
    lines = []
    for commit in commits:
        lines.append(format_commit_header(commit))
        lines.append(commit.message)
    return "\n".join(lines)


def format_commit_list(commits: list[Commit]) -> str:
    """SEARCH 결과 목록."""
    if not commits:
        return "No commits found."
    noun = "commit" if len(commits) == 1 else "commits"
    lines = [f"Found {len(commits)} {noun}:"]
    for commit in commits:
        lines.append(f"- {commit.hash}: {commit.message} ({commit.author})")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 명령 실행기
# ---------------------------------------------------------------------------


class MiniGitShell:
    """명령 한 줄을 받아 Repository를 조작하고 출력 문자열을 돌려준다."""

    def __init__(self, repo: Repository | None = None) -> None:
        self.repo = repo or Repository()
        self.running = True
        self._handlers: dict[str, Callable[[ParsedCommand], str]] = {
            "init": self._init,
            "branch": self._branch,
            "switch": self._switch,
            "commit": self._commit,
            "log": self._log,
            "path": self._path,
            "ancestors": self._ancestors,
            "search": self._search,
            "help": self._help,
            "exit": self._exit,
            "quit": self._exit,
        }

    def execute(self, line: str) -> str:
        """한 줄 실행. 오류도 메시지 문자열로 돌려준다(프로그램은 계속 실행)."""
        try:
            command = parse_line(line)
            if command is None:
                return ""
            handler = self._handlers.get(command.name)
            if handler is None:
                return f"Unknown command: {command.name}"
            return handler(command)
        except (ParseError, MiniGitError) as error:
            return str(error)

    # ---------------------------------------------------------- 핸들러
    def _init(self, command: ParsedCommand) -> str:
        allow_options(command)
        created = self.repo.init(text_arg(command))
        first_line = (
            "Initialized repository."
            if created
            else "Repository already initialized. History kept, user changed."
        )
        return "\n".join(
            [
                first_line,
                f"Current branch: {self.repo.current_branch}",
                f"Current user: {self.repo.user}",
            ]
        )

    def _branch(self, command: ParsedCommand) -> str:
        allow_options(command)
        (name,) = exact_args(command, 1)
        target = self.repo.create_branch(name)
        if target is None:
            return f"Created branch: {name} (no commits yet)"
        return f"Created branch: {name}"

    def _switch(self, command: ParsedCommand) -> str:
        allow_options(command)
        (name,) = exact_args(command, 1)
        if not self.repo.switch(name):
            return f"Already on branch: {name}"
        return f"Switched to branch: {name}"

    def _commit(self, command: ParsedCommand) -> str:
        allow_options(command)
        commit = self.repo.commit(text_arg(command))
        root = " (root-commit)" if not commit.parents else ""
        return f"[{commit.branch}{root} {commit.hash}] {commit.message}"

    def _log(self, command: ParsedCommand) -> str:
        allow_options(command, "sort-by")
        exact_args(command, 0)
        sort_by = command.options.get("sort-by")
        if sort_by is not None:
            sort_by = sort_by.lower()
            if sort_by not in SORT_KEYS:
                raise ParseError()
        return format_log(self.repo.log(sort_by))

    def _path(self, command: ParsedCommand) -> str:
        allow_options(command)
        start, goal = exact_args(command, 2)
        path = self.repo.path(start, goal)
        if path is None:
            return "No path"
        return "Path: " + " -> ".join(path)

    def _ancestors(self, command: ParsedCommand) -> str:
        allow_options(command)
        (commit_hash,) = exact_args(command, 1)
        commit = self.repo.resolve(commit_hash)
        ancestors = self.repo.ancestors(commit.hash)
        if not ancestors:
            return f"No ancestors: {commit.hash} is a root commit."
        lines = [f"Ancestors of {commit.hash} ({len(ancestors)}):"]
        for ancestor, distance in ancestors:
            lines.append(f"- {ancestor.hash}: {ancestor.message} (distance {distance})")
        return "\n".join(lines)

    def _search(self, command: ParsedCommand) -> str:
        allow_options(command, "author")
        author = command.options.get("author")
        if author is not None:
            if command.args:  # 키워드와 --author를 동시에 쓰면 모호하다.
                raise ParseError()
            return format_commit_list(self.repo.search_author(author))
        return format_commit_list(self.repo.search(text_arg(command)))

    def _help(self, command: ParsedCommand) -> str:
        return HELP_TEXT

    def _exit(self, command: ParsedCommand) -> str:
        self.running = False
        return "Bye."


def run_repl() -> None:
    """mini-git> 프롬프트 REPL. exit/quit 또는 EOF(Ctrl+D)/Ctrl+C로 종료."""
    shell = MiniGitShell()
    print("Mini Git - type HELP for commands, EXIT to quit.")
    while shell.running:
        try:
            line = input(PROMPT)
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break
        output = shell.execute(line)
        if output:
            print(output)


if __name__ == "__main__":
    run_repl()
