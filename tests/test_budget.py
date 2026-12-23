"""실제 CLI 재실행, 파일 보존, CSV와 스트리밍 검증."""
import csv
from itertools import islice
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from budget_app.models import BudgetError
from budget_app.service import BudgetService
from budget_app.storage import Repository, atomic_write

ROOT = Path(__file__).resolve().parents[1]


class BudgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.data = self.folder / "data"
        self.repository = Repository(self.data)
        with self.repository.session():
            self.service = BudgetService(self.repository)
            for name in ("food", "salary", "rent", "transport"):
                self.service.category_change(name)

    def cli(self, *args: str, input_text: str = "", success: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run([sys.executable, "-m", "budget_app", "--data-dir", str(self.data), *args],
                                cwd=ROOT, input=input_text, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if not success:
            self.assertIn("[힌트]", result.stderr)
        return result

    def add(self, date: str = "2024-01-15", amount: str = "100", **extra: str):
        values = dict(date=date, amount=amount, type="expense", category="food", memo="점심", tags="meal,daily")
        values.update(extra)
        return self.service.add(values)

    def test_all_help(self) -> None:
        commands = [[], ["add"], ["list"], ["search"], ["update"], ["delete"], ["summary"],
                    ["budget"], ["budget", "set"], ["category"], ["category", "add"],
                    ["category", "list"], ["category", "remove"], ["import"], ["export"]]
        for command in commands:
            with self.subTest(command=command):
                self.assertIn("usage", self.cli(*command, "--help").stdout)

    def test_initialization_empty_category_and_directory(self) -> None:
        other = self.folder / "empty"
        result = self.cli("--data-dir", str(other), "add", success=False)
        self.assertIn("category add", result.stderr)
        self.assertEqual(len(list(other.glob("*.jsonl"))), 3)
        self.cli("category", "add", input_text="etc\n")
        self.assertIn("etc", self.cli("category", "list").stdout)

    def test_interactive_and_persistence(self) -> None:
        result = self.cli("add", input_text="2024-01-15\nexpense\nfood\n15000\n\n\n")
        identifier = result.stdout.split("id=")[1].strip()
        self.assertIn(identifier, self.cli("list").stdout)
        saved = self.repository.find(identifier)
        self.assertEqual((saved.memo, saved.tags), ("", []))
        self.assertNotEqual(identifier, self.add().id)

    def test_bad_transaction_input_is_not_saved(self) -> None:
        for changes in (dict(date="2024-13-40"), dict(date="2024-02-30"), dict(date="2024-1-01"),
                        dict(amount="0"), dict(amount="-1"), dict(amount="1.5"), dict(type="other"), dict(category="missing")):
            with self.subTest(changes=changes), self.assertRaises(BudgetError):
                self.add(**changes)
        self.assertEqual(self.data.joinpath("transactions.jsonl").read_text(), "")
        self.cli("add", input_text="2024-13-40\nexpense\nfood\n15000\n\n\n", success=False)

    def test_sorted_list_limit_and_streaming(self) -> None:
        for day in range(1, 16):
            self.add(date=f"2024-01-{day:02d}")
        lines = self.cli("list").stdout.splitlines()
        self.assertEqual(len(lines), 10)
        self.assertIn("2024-01-15", lines[0])
        self.assertEqual(len(self.cli("list", "--limit", "2").stdout.splitlines()), 2)
        self.cli("list", "--limit", "0", success=False)
        # 파일 뒷부분이 아직 해석되지 않았음을 확인한다.
        with self.repository.transactions.open("a") as stream:
            stream.write("broken\n")
        self.assertEqual(len(list(islice(self.repository.iter_transactions(), 2))), 2)
        self.assertEqual(len(list(islice(self.service.search(), 2))), 2)
        with self.assertRaises(BudgetError):
            list(self.service.search())

    def test_search_filters_and_boundaries(self) -> None:
        target = self.add(date="2024-01-15", memo="Lunch 점심")
        self.add(date="2024-01-14", category="transport", tags="commute")
        self.add(date="2024-02-01", type="income", category="salary", memo="월급", tags="")
        for args in [("--from", "2024-01-15", "--to", "2024-01-15"), ("--category", "food"),
                     ("--q", "lunch"), ("--tag", "meal")]:
            output = self.cli("search", *args).stdout
            self.assertEqual(len(output.splitlines()), 2)
            self.assertEqual(output.splitlines()[0], "거래 ID | 날짜 | 유형 | 카테고리 | 금액 | 메모 | 태그")
            self.assertIn(target.id, output)
        self.assertEqual(len(self.cli("search", "--type", "expense").stdout.splitlines()), 3)
        self.cli("search", "--from", "2024-02-01", "--to", "2024-01-01", success=False)
        self.cli("search", "--from", "bad", success=False)
        self.assertEqual(self.cli("search", "--tag", "none").stdout.strip(), "데이터 없음")

    def test_update_and_delete_preserve_others(self) -> None:
        original = self.add()
        other = self.add(date="2024-01-12")
        self.cli("update", "--id", original.id, "--memo", "수정")
        changed = self.repository.find(original.id)
        self.assertEqual(changed.amount, original.amount)
        self.assertEqual(changed.memo, "수정")
        self.assertEqual(self.repository.find(other.id), other)
        self.cli("update", "--id", original.id, "--date", "2023-01-01", "--tags", "", "--memo", "")
        self.assertEqual(list(self.repository.iter_transactions())[-1].id, original.id)
        self.assertEqual(self.repository.find(original.id).tags, [])
        self.cli("delete", "--id", original.id)
        self.assertEqual(list(self.repository.iter_transactions()), [other])
        self.cli("delete", "--id", original.id, success=False)
        self.cli("update", "--id", original.id, "--memo", "없음", success=False)
        self.cli("update", "--id", other.id, success=False)

    def test_summary_budget_examples_and_empty(self) -> None:
        self.cli("import", "--from", str(ROOT / "examples/transactions.csv"))
        self.cli("budget", "set", "--month", "2024-01", "--amount", "500000")
        output = self.cli("summary", "--month", "2024-01", "--top", "2").stdout
        for expected in ("3000000", "215000", "2785000", "43.0%", "1) rent", "2) food"):
            self.assertIn(expected, output)
        self.assertNotIn("3)", output)
        self.add(amount="285000")
        self.assertIn("예산 초과 없음", self.cli("summary", "--month", "2024-01").stdout)
        self.add(amount="1")
        self.assertIn("[경고]", self.cli("summary", "--month", "2024-01").stdout)
        self.assertIn("데이터 없음", self.cli("summary", "--month", "2024-02").stdout)
        self.cli("summary", "--month", "2024-13", success=False)
        self.cli("budget", "set", "--month", "2024-01", "--amount", "0", success=False)

    def test_categories(self) -> None:
        self.add()
        self.cli("category", "remove", input_text="food\n", success=False)
        self.cli("category", "remove", input_text="rent\n")
        self.assertNotIn("rent", self.cli("category", "list").stdout)
        self.cli("category", "add", input_text="food\n", success=False)
        self.cli("category", "remove", input_text="missing\n", success=False)

    def test_csv_roundtrip_and_conditions(self) -> None:
        item = self.add(memo='점심, "친구"\n함께')
        out = self.folder / "export.csv"
        self.cli("export", "--out", str(out), "--month", "2024-01")
        with out.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(rows[0]["memo"], item.memo)
        self.assertEqual(rows[0]["tags"], "meal,daily")
        self.cli("import", "--from", str(out))
        self.assertEqual(len(list(self.repository.iter_transactions())), 2)
        self.cli("export", "--out", str(out), "--month", "2024-01", success=False)
        self.cli("export", "--out", str(self.folder / "no.csv"), success=False)
        self.cli("export", "--out", str(self.folder / "half.csv"), "--from", "2024-01-01", success=False)
        self.cli("export", "--out", str(self.folder / "range.csv"), "--from", "2024-01-15", "--to", "2024-01-15")
        self.cli("export", "--out", str(self.folder / "empty.csv"), "--month", "2025-01")
        self.assertEqual(len((self.folder / "empty.csv").read_text().splitlines()), 1)

    def test_import_rolls_back_and_optional_columns(self) -> None:
        self.add()
        original = self.repository.transactions.read_bytes()
        path = self.folder / "import.csv"
        path.write_text("date,type,category,amount\n2024-01-01,expense,food,1\n2024-01-02,expense,food,-1\n", encoding="utf-8")
        result = self.cli("import", "--from", str(path), success=False)
        self.assertIn("전체 가져오기", result.stderr)
        self.assertEqual(self.repository.transactions.read_bytes(), original)
        path.write_text("date,type,category,amount\n2024-01-01,expense,food,1\n", encoding="utf-8")
        self.cli("import", "--from", str(path))
        path.write_text("wrong,header\n", encoding="utf-8")
        self.cli("import", "--from", str(path), success=False)

    def test_write_failure_preserves_original_and_cleans_temp(self) -> None:
        item = self.add()
        before = self.repository.transactions.read_bytes()
        with patch("budget_app.storage.os.replace", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                self.service.update(item.id, {"amount": "200"})
        self.assertEqual(self.repository.transactions.read_bytes(), before)
        self.assertEqual(list(self.data.glob(".budget-*.tmp")), [])
        with self.repository.transactions.open("a") as stream:
            stream.write("bad\n")
        damaged = self.repository.transactions.read_bytes()
        with self.assertRaises(BudgetError):
            self.service.delete(item.id)
        self.assertEqual(self.repository.transactions.read_bytes(), damaged)

    def test_lock_and_error_codes(self) -> None:
        with self.repository.session():
            self.cli("list", success=False)
        self.cli("unknown", success=False)
        self.cli("import", "--from", str(self.folder / "missing.csv"), success=False)
        self.cli("add", input_text="", success=False)
        self.cli("list")

    def test_optional_timing_on_success_and_error(self) -> None:
        env = os.environ.copy()
        env["BUDGET_SHOW_TIME"] = "1"
        for command, code in ((["list"], 0), (["unknown"], 2)):
            result = subprocess.run([sys.executable, "-m", "budget_app", "--data-dir", str(self.data), *command],
                                    cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, code)
            self.assertIn("[실행 시간]", result.stderr)
        self.assertNotIn("[실행 시간]", self.cli("list").stderr)

    def test_optional_execution_log(self) -> None:
        env = os.environ.copy()
        env["BUDGET_LOG"] = "1"
        for command, code in ((["list"], 0), (["unknown"], 2), (["--help"], 0)):
            result = subprocess.run([sys.executable, "-m", "budget_app", "--data-dir", str(self.data), *command],
                                    cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, code)
            self.assertIn("[로그] 명령 실행 시작", result.stderr)
            self.assertIn("[로그] 명령 실행 종료", result.stderr)
        self.assertNotIn("[로그]", self.cli("list").stderr)

    def test_large_streaming_file(self) -> None:
        import tracemalloc
        # 20,000행 약 3 MB. 조회 경로에 전체 로드가 있으면 메모리가 크게 증가한다.
        atomic_write(self.repository.transactions, (
            dict(id=f"TX-{number:08d}", date="2024-01-01", type="expense", amount=1,
                 category="food", memo="x" * 30, tags=[]) for number in range(20000, 0, -1)))
        tracemalloc.start()
        count = sum(1 for _ in self.service.search())
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        self.assertEqual(count, 20000)
        self.assertLess(peak, 1_000_000)


if __name__ == "__main__":
    unittest.main()
