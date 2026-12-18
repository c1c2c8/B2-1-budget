"""거래·카테고리·예산·CSV의 업무 규칙."""
import csv
from dataclasses import replace
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator
from uuid import uuid4

from .models import BudgetError, Transaction, positive_int, split_tags, valid_date, valid_month
from .storage import Repository, atomic_write

CSV_FIELDS = ["date", "type", "category", "amount", "memo", "tags"]


class BudgetService:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository

    def check_category(self, name: str) -> None:
        if name not in self.repository.category_names():
            raise BudgetError("등록되지 않은 카테고리입니다.", "category list로 확인하거나 category add로 먼저 등록하세요.")

    def new_transaction(self, values: dict[str, str]) -> Transaction:
        self.check_category(values["category"])
        identifier = "TX-" + uuid4().hex
        # UUID 충돌도 기존 파일과 대조한다.
        while any(item.id == identifier for item in self.repository.iter_transactions()):
            identifier = "TX-" + uuid4().hex
        return Transaction(identifier, values["type"], values["date"], positive_int(values["amount"]),
                           values["category"], values.get("memo", ""), split_tags(values.get("tags", "")))

    def add(self, values: dict[str, str]) -> Transaction:
        item = self.new_transaction(values)
        self.repository.rewrite([item])
        return item

    def search(self, start: str | None = None, end: str | None = None,
               category: str | None = None, kind: str | None = None,
               query: str | None = None, tag: str | None = None) -> Iterator[Transaction]:
        if start:
            valid_date(start)
        if end:
            valid_date(end)
        if start and end and start > end:
            raise BudgetError("시작일이 종료일보다 늦습니다.", "--from과 --to의 순서를 확인하세요.")
        for item in self.repository.iter_transactions():
            if start and item.date < start or end and item.date > end:
                continue
            if category is not None and item.category != category or kind and item.type != kind:
                continue
            if query is not None and query.casefold() not in item.memo.casefold():
                continue
            if tag is not None and tag not in item.tags:
                continue
            yield item

    def update(self, identifier: str, changes: dict[str, Any]) -> Transaction:
        if not changes:
            raise BudgetError("변경할 필드가 없습니다.", "--memo 등 변경할 옵션을 하나 이상 지정하세요.")
        old = self.repository.find(identifier)
        if "amount" in changes:
            changes["amount"] = positive_int(changes["amount"])
        if "tags" in changes:
            changes["tags"] = split_tags(changes["tags"])
        item = replace(old, **changes)
        self.check_category(item.category)
        self.repository.rewrite([item], identifier)
        return item

    def delete(self, identifier: str) -> None:
        self.repository.find(identifier)
        self.repository.rewrite([], identifier)

    def category_change(self, name: str, remove: bool = False) -> None:
        name = name.strip()
        if not name or any(ord(char) < 32 for char in name):
            raise BudgetError("카테고리 이름이 잘못됐습니다.", "빈 문자열과 제어 문자를 제외한 이름을 입력하세요.")
        names = self.repository.category_names()
        if remove:
            if name not in names:
                raise BudgetError("등록되지 않은 카테고리입니다.", "category list를 확인하세요.")
            if any(item.category == name for item in self.repository.iter_transactions()):
                raise BudgetError("사용 중인 카테고리는 삭제할 수 없습니다.", "관련 거래를 수정하거나 삭제한 뒤 다시 시도하세요.")
            names.remove(name)
        else:
            if name in names:
                raise BudgetError("이미 등록된 카테고리입니다.", "다른 이름을 사용하세요.")
            names.append(name)
        atomic_write(self.repository.categories, ({"name": value} for value in names))

    def set_budget(self, month: str, amount: str) -> None:
        valid_month(month)
        number = positive_int(amount)
        values = self.repository.budget_values()
        values[month] = number
        atomic_write(self.repository.budgets, ({"month": key, "amount": value} for key, value in sorted(values.items())))

    def summary(self, month: str) -> dict[str, Any]:
        valid_month(month)
        income = expense = count = 0
        categories: dict[str, int] = {}
        for item in self.repository.iter_transactions():
            if item.date[:7] != month:
                continue
            count += 1
            if item.type == "income":
                income += item.amount
            else:
                expense += item.amount
                categories[item.category] = categories.get(item.category, 0) + item.amount
        return {"income": income, "expense": expense, "count": count, "categories": categories,
                "budget": self.repository.budget_values().get(month)}

    def import_csv(self, path: Path) -> int:
        additions: list[Transaction] = []
        identifiers: set[str] = set()
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames
            if not fields or len(set(fields)) != len(fields) or not set(CSV_FIELDS[:4]).issubset(fields) or not set(fields).issubset(CSV_FIELDS):
                raise BudgetError("CSV 헤더가 잘못됐습니다.", "date,type,category,amount와 선택 열 memo,tags를 사용하세요.")
            for row in reader:
                try:
                    if None in row or any(value is None for value in row.values()):
                        raise BudgetError("CSV 열 개수가 맞지 않습니다.")
                    item = self.new_transaction(row)
                    while item.id in identifiers:
                        item = self.new_transaction(row)
                    identifiers.add(item.id)
                    additions.append(item)
                except BudgetError as error:
                    raise BudgetError(f"CSV {reader.line_num}행 오류 — {error}. 전체 가져오기를 취소했습니다.", error.hint) from error
        if additions:
            self.repository.rewrite(additions)
        return len(additions)

    def export_csv(self, path: Path, month: str | None, start: str | None, end: str | None) -> int:
        if month:
            valid_month(month)
            if start or end:
                raise BudgetError("월과 기간 조건을 동시에 사용할 수 없습니다.", "--month 또는 --from과 --to 한 쌍을 선택하세요.")
        elif not (start and end):
            raise BudgetError("내보낼 조건이 필요합니다.", "--month 또는 --from과 --to를 함께 지정하세요.")
        target = path.resolve()
        if target in {p.resolve() for p in (self.repository.transactions, self.repository.categories, self.repository.budgets)}:
            raise BudgetError("저장 파일에 CSV를 덮어쓸 수 없습니다.", "다른 출력 파일을 지정하세요.")
        if path.exists():
            raise BudgetError("출력 파일이 이미 존재합니다.", "새 파일명을 지정하세요.")
        temporary: Path | None = None
        count = 0
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent,
                                             prefix=".export-", delete=False) as stream:
                temporary = Path(stream.name)
                writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
                writer.writeheader()
                for item in self.search(start=start, end=end):
                    if month and item.date[:7] != month:
                        continue
                    row = item.to_dict()
                    del row["id"]
                    row["tags"] = ",".join(item.tags)
                    writer.writerow(row)
                    count += 1
                stream.flush()
                os.fsync(stream.fileno())
            # 다른 프로세스가 같은 이름을 만들었어도 덮어쓰지 않는다.
            os.link(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return count
