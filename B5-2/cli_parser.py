"""명령 한 줄을 (명령어, 위치 인자, 옵션)으로 나누는 파서.

문법 규칙
- 명령어는 대소문자를 구분하지 않는다. (INIT == init)
- 따옴표로 감싼 문자열은 공백이 있어도 인자 하나가 된다. (COMMIT "Add login")
- 옵션은 --이름=값 형식만 허용한다. (SEARCH --author=Alice, LOG --sort-by=date)
- 닫히지 않은 따옴표, 값이 없는 옵션, 같은 옵션 중복은 Invalid args.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field

INVALID_ARGS = "Invalid args"


class ParseError(ValueError):
    """입력 문법 오류. str(error)를 그대로 출력한다."""

    def __init__(self, message: str = INVALID_ARGS) -> None:
        super().__init__(message)


@dataclass
class ParsedCommand:
    """파싱 결과.

    Attributes:
        name: 소문자로 바꾼 명령어 이름.
        args: 옵션이 아닌 인자들(따옴표는 벗겨진 상태).
        options: --key=value 옵션. key는 소문자, value는 입력 그대로.
    """

    name: str
    args: list[str] = field(default_factory=list)
    options: dict[str, str] = field(default_factory=dict)


def tokenize(line: str) -> list[str]:
    """셸과 비슷하게 따옴표를 고려해 공백으로 나눈다."""
    try:
        return shlex.split(line)
    except ValueError as exc:  # 예: 닫히지 않은 따옴표
        raise ParseError() from exc


def parse_line(line: str) -> ParsedCommand | None:
    """한 줄을 파싱한다. 빈 줄이면 None."""
    tokens = tokenize(line)
    if not tokens:
        return None

    command = ParsedCommand(name=tokens[0].lower())
    for token in tokens[1:]:
        if token.startswith("--"):
            key, sep, value = token[2:].partition("=")
            key = key.lower()
            if not sep or not key or not value or key in command.options:
                raise ParseError()
            command.options[key] = value
        else:
            command.args.append(token)
    return command


# ---------------------------------------------------------------------------
# 인자 검증 도우미: 명령마다 받는 인자 모양이 다르므로 main.py에서 골라 쓴다.
# ---------------------------------------------------------------------------


def allow_options(command: ParsedCommand, *allowed: str) -> None:
    """허용하지 않은 옵션이 있으면 Invalid args."""
    for key in command.options:
        if key not in allowed:
            raise ParseError()


def text_arg(command: ParsedCommand) -> str:
    """문자열 인자 하나(사용자명/메시지/키워드).

    따옴표 없이 여러 단어로 입력해도 공백 하나로 이어 붙여 받아 준다.
    예) commit Add login feature  ->  "Add login feature"
    """
    text = " ".join(command.args).strip()
    if not text:
        raise ParseError()
    return text


def exact_args(command: ParsedCommand, count: int) -> list[str]:
    """인자 개수가 정확히 count개여야 하는 명령(BRANCH, SWITCH, PATH, ANCESTORS)."""
    if len(command.args) != count:
        raise ParseError()
    return command.args
