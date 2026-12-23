"""명령 해석, 대화형 입력, 출력과 공통 오류 처리."""
import argparse
import csv
from functools import wraps
from itertools import islice
import os
from pathlib import Path
import sys
from time import perf_counter
from typing import Callable, ParamSpec

from .models import BudgetError, Transaction, positive_int
from .service import BudgetService
from .storage import Repository

P = ParamSpec("P")


def log_execution(function: Callable[P, int]) -> Callable[P, int]:
    """요청한 경우 실행 시작과 종료를 표준 오류에 기록한다."""
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        if os.environ.get("BUDGET_LOG") != "1":
            return function(*args, **kwargs)
        print("[로그] 명령 실행 시작", file=sys.stderr)
        try:
            return function(*args, **kwargs)
        finally:
            print("[로그] 명령 실행 종료", file=sys.stderr)
    return wrapped


def measure_time(function: Callable[P, int]) -> Callable[P, int]:
    """요청한 경우 실행 시간을 표준 오류로 출력한다."""
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        if os.environ.get("BUDGET_SHOW_TIME") != "1":
            return function(*args, **kwargs)
        started = perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            print(f"[실행 시간] {perf_counter() - started:.3f}초", file=sys.stderr)
    return wrapped


def handle_errors(function: Callable[P, int]) -> Callable[P, int]:
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return function(*args, **kwargs)
        except BudgetError as error:
            print(f"[오류] {error}\n[힌트] {error.hint}", file=sys.stderr)
            return 2
        except (OSError, UnicodeError, csv.Error) as error:
            print(f"[오류] 파일 처리 실패 — {error}\n[힌트] 파일 경로·권한·UTF-8 인코딩·CSV 따옴표 형식을 확인하세요.", file=sys.stderr)
            return 2
        except (EOFError, KeyboardInterrupt):
            print("[오류] 입력이 중단됐습니다.\n[힌트] 명령을 다시 실행하고 입력을 완료하세요.", file=sys.stderr)
            return 130
    return wrapped


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise BudgetError(message, f"{self.prog} --help로 필수 옵션과 입력 형식을 확인하세요.")


def build_parser() -> Parser:
    parser = Parser(prog="python -m budget_app", description="파일 기반 용돈 기입장")
    parser.add_argument("--data-dir", type=Path, default=Path("./data"), help="저장 폴더 (기본 ./data, 명령 앞에 지정)")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    commands.add_parser("add", help="거래를 대화형으로 추가")
    listing = commands.add_parser("list", help="최신 거래 조회")
    listing.add_argument("--limit", type=positive_int, default=10, help="출력 건수 (기본 10)")
    search = commands.add_parser("search", help="조건별 거래 검색")
    search.add_argument("--from", dest="start")
    search.add_argument("--to", dest="end")
    search.add_argument("--category")
    search.add_argument("--type", choices=["income", "expense"], dest="kind")
    search.add_argument("--q", dest="query")
    search.add_argument("--tag")
    update = commands.add_parser("update", help="옵션으로 지정한 필드만 수정")
    update.add_argument("--id", required=True)
    for name in ("date", "type", "category", "amount", "memo", "tags"):
        update.add_argument("--" + name)
    delete = commands.add_parser("delete", help="ID로 거래 삭제")
    delete.add_argument("--id", required=True)
    summary = commands.add_parser("summary", help="월별 결산과 예산 사용률")
    summary.add_argument("--month", required=True)
    summary.add_argument("--top", type=positive_int, default=3, help="지출 상위 카테고리 수 (기본 3)")
    budget = commands.add_parser("budget", help="월 예산 관리")
    budget_commands = budget.add_subparsers(dest="action", required=True, parser_class=Parser)
    setting = budget_commands.add_parser("set", help="월 예산 설정")
    setting.add_argument("--month", required=True)
    setting.add_argument("--amount", required=True)
    category = commands.add_parser("category", help="카테고리 관리")
    category_commands = category.add_subparsers(dest="action", required=True, parser_class=Parser)
    for name in ("add", "list", "remove"):
        category_commands.add_parser(name, help={"add": "이름을 대화형으로 등록", "list": "등록 목록", "remove": "이름을 대화형으로 삭제"}[name])
    importer = commands.add_parser("import", help="CSV 거래 일괄 등록")
    importer.add_argument("--from", dest="source", type=Path, required=True)
    exporter = commands.add_parser("export", help="월 또는 기간의 거래를 CSV로 저장")
    exporter.add_argument("--out", type=Path, required=True)
    exporter.add_argument("--month")
    exporter.add_argument("--from", dest="start")
    exporter.add_argument("--to", dest="end")
    return parser


def display_transaction(item: Transaction) -> None:
    # repr로 메모의 개행·터미널 제어 문자를 표시용 문자열로 변환한다.
    print(f"{item.id} | {item.date} | {item.type} | {item.category!r} | {item.amount} | {item.memo!r} | {','.join(item.tags)!r}")


@log_execution
@measure_time
@handle_errors
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repository = Repository(args.data_dir)
    with repository.session():
        service = BudgetService(repository)
        if args.command == "add":
            if not repository.category_names():
                raise BudgetError("등록된 카테고리가 없습니다.", "category add로 카테고리를 먼저 등록하세요.")
            labels = {"date": "날짜(YYYY-MM-DD)", "type": "유형(income/expense)", "category": "카테고리",
                      "amount": "금액(양의 정수)", "memo": "메모(선택)", "tags": "태그(쉼표 구분, 선택)"}
            values = {name: input(label + " > ").strip() for name, label in labels.items()}
            item = service.add(values)
            print(f"[저장 완료] id={item.id}")
        elif args.command in ("list", "search"):
            items = islice(repository.iter_transactions(), args.limit) if args.command == "list" else service.search(
                args.start, args.end, args.category, args.kind, args.query, args.tag)
            count = 0
            for item in items:
                if args.command == "search" and count == 0:
                    print("거래 ID | 날짜 | 유형 | 카테고리 | 금액 | 메모 | 태그")
                display_transaction(item)
                count += 1
            if count == 0:
                print("데이터 없음")
        elif args.command == "update":
            changes = {name: getattr(args, name) for name in ("date", "type", "category", "amount", "memo", "tags") if getattr(args, name) is not None}
            item = service.update(args.id, changes)
            print(f"[수정 완료] id={item.id}")
        elif args.command == "delete":
            service.delete(args.id)
            print(f"[삭제 완료] id={args.id}")
        elif args.command == "category":
            if args.action == "list":
                names = repository.category_names()
                print("\n".join("- " + name for name in names) if names else "카테고리 없음 — category add로 등록하세요.")
            else:
                name = input("카테고리 이름 > ").strip()
                service.category_change(name, remove=args.action == "remove")
                print(f"[{'삭제' if args.action == 'remove' else '저장'} 완료] category={name}")
        elif args.command == "budget":
            service.set_budget(args.month, args.amount)
            print(f"[저장 완료] {args.month} 예산 {int(args.amount)}원")
        elif args.command == "summary":
            result = service.summary(args.month)
            if not result["count"]:
                print("데이터 없음")
            print(f"총 수입 {result['income']}원\n총 지출 {result['expense']}원\n잔액 {result['income'] - result['expense']}원")
            if result["budget"] is not None:
                usage = result["expense"] / result["budget"] * 100
                print(f"예산 {result['budget']}원 (사용률 {usage:.1f}%)")
                print("[경고] 예산 초과" if result["expense"] > result["budget"] else "예산 초과 없음")
            print(f"지출 TOP {args.top}")
            for number, (name, amount) in enumerate(sorted(result["categories"].items(), key=lambda pair: (-pair[1], pair[0]))[:args.top], 1):
                print(f"{number}) {name} {amount}원")
        elif args.command == "import":
            print(f"[완료] imported={service.import_csv(args.source)}")
        elif args.command == "export":
            count = service.export_csv(args.out, args.month, args.start, args.end)
            print(f"[완료] {args.out} ({count} records)")
    return 0
