"""JSONL 순차 읽기와 임시 파일을 통한 교체."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable, Iterator

from .models import BudgetError, Transaction, positive_int, valid_month


def read_rows(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("객체가 아님")
                yield row
            except (ValueError, TypeError) as error:
                raise BudgetError(f"{path.name} {number}행이 손상됐습니다.", "파일을 백업한 뒤 해당 JSONL 행을 확인하세요.") from error


def atomic_write(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    """같은 디렉터리에 모두 쓴 후 한 번만 교체한다."""
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".budget-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class Repository:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.transactions = directory / "transactions.jsonl"
        self.categories = directory / "categories.jsonl"
        self.budgets = directory / "budgets.jsonl"

    @contextmanager
    def session(self) -> Iterator[None]:
        """동시 CLI 실행을 거부한다. 강제 종료 후 잠금은 수동 확인한다."""
        self.directory.mkdir(parents=True, exist_ok=True)
        lock = self.directory / ".lock"
        try:
            lock.mkdir()
        except FileExistsError as error:
            raise BudgetError("저장 폴더가 사용 중입니다.", "다른 실행을 종료하세요. 강제 종료였다면 실행 중인 프로세스가 없는지 확인 후 .lock 폴더를 지우세요.") from error
        try:
            for path in (self.transactions, self.categories, self.budgets):
                if not path.exists():
                    atomic_write(path, [])
            yield
        finally:
            lock.rmdir()

    def iter_transactions(self) -> Iterator[Transaction]:
        previous: tuple[str, str] | None = None
        for number, row in enumerate(read_rows(self.transactions), 1):
            try:
                item = Transaction(**row)
            except (TypeError, BudgetError) as error:
                raise BudgetError(f"transactions.jsonl {number}행 오류 — {error}", "원본을 백업하고 거래 필드를 확인하세요.") from error
            if previous is not None and item.sort_key >= previous:
                raise BudgetError("거래 파일의 정렬 순서 또는 ID가 손상됐습니다.", "직접 편집 전 백업을 복원하세요. CSV는 import로 가져오세요.")
            previous = item.sort_key
            yield item

    def find(self, identifier: str) -> Transaction:
        for item in self.iter_transactions():
            if item.id == identifier:
                return item
        raise BudgetError("없는 데이터입니다.", "list 또는 search로 거래 ID를 확인하세요.")

    def rewrite(self, additions: list[Transaction], remove_id: str | None = None) -> None:
        """새 거래만 정렬하고 기존 파일과 병합해 O(기존 거래 수)로 재작성한다."""
        ordered = iter(sorted(additions, key=lambda item: item.sort_key, reverse=True))

        def merged() -> Iterator[dict[str, Any]]:
            pending = next(ordered, None)
            for old in self.iter_transactions():
                if old.id == remove_id:
                    continue
                while pending is not None and pending.sort_key > old.sort_key:
                    yield pending.to_dict()
                    pending = next(ordered, None)
                yield old.to_dict()
            while pending is not None:
                yield pending.to_dict()
                pending = next(ordered, None)

        atomic_write(self.transactions, merged())

    def category_names(self) -> list[str]:
        names: list[str] = []
        for row in read_rows(self.categories):
            name = row.get("name")
            if not isinstance(name, str) or not name.strip() or name in names:
                raise BudgetError("카테고리 파일이 손상됐습니다.", "name 문자열과 중복 항목을 확인하세요.")
            names.append(name)
        return names

    def budget_values(self) -> dict[str, int]:
        values: dict[str, int] = {}
        for row in read_rows(self.budgets):
            month, amount = row.get("month"), row.get("amount")
            if not isinstance(month, str) or type(amount) is not int:
                raise BudgetError("예산 파일이 손상됐습니다.", "month 문자열과 amount 정수를 확인하세요.")
            valid_month(month)
            positive_int(str(amount))
            if month in values:
                raise BudgetError("예산 월이 중복됐습니다.")
            values[month] = amount
        return values
