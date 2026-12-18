"""입력 검증과 데이터 모델."""
from dataclasses import asdict, dataclass, field
from datetime import date
import re
from typing import Any


class BudgetError(Exception):
    def __init__(self, message: str, hint: str = "명령의 --help를 확인하세요.") -> None:
        super().__init__(message)
        self.hint = hint


def valid_date(value: str) -> str:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise BudgetError("날짜 형식이 올바르지 않습니다.", "YYYY-MM-DD로 입력하세요. 예 2024-01-15")
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise BudgetError("존재하지 않는 날짜입니다.", "달력의 연도·월·일을 확인하세요.") from error
    return value


def valid_month(value: str) -> str:
    valid_date(value + "-01")
    return value


def positive_int(value: str) -> int:
    if not re.fullmatch(r"[0-9]+", value) or int(value) <= 0:
        raise BudgetError("금액과 개수는 양의 정수여야 합니다.", "0보다 큰 정수를 입력하세요.")
    return int(value)


def split_tags(value: str) -> list[str]:
    return list(dict.fromkeys(tag.strip() for tag in value.split(",") if tag.strip()))


@dataclass(frozen=True)
class Transaction:
    id: str
    type: str
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not all(isinstance(x, str) for x in (self.id, self.type, self.date, self.category, self.memo)):
            raise BudgetError("거래 문자열 필드가 손상됐습니다.", "원본 JSONL의 필드 형식을 확인하세요.")
        if not self.id or not self.category.strip():
            raise BudgetError("ID와 카테고리는 비어 있을 수 없습니다.")
        valid_date(self.date)
        if self.type not in ("income", "expense"):
            raise BudgetError("지원하지 않는 거래 유형입니다.", "income 또는 expense를 입력하세요.")
        if type(self.amount) is not int or self.amount <= 0:
            raise BudgetError("금액은 양의 정수여야 합니다.", "0보다 큰 정수 금액을 입력하세요.")
        if not isinstance(self.tags, list) or not all(isinstance(x, str) for x in self.tags):
            raise BudgetError("태그 형식이 잘못됐습니다.", "JSONL의 tags는 문자열 배열이어야 합니다.")

    @property
    def sort_key(self) -> tuple[str, str]:
        return self.date, self.id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
