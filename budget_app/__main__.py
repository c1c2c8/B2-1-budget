import sys

if sys.version_info < (3, 10):
    print("[오류] Python 3.10 이상이 필요합니다.\n[힌트] python3 --version을 확인하고 Python 3.10 이상으로 실행하세요.", file=sys.stderr)
    raise SystemExit(2)

from .cli import main

raise SystemExit(main())
