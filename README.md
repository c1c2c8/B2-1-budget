# B2-1 용돈 기입장

Python 표준 라이브러리로 만든 파일 기반 가계부 CLI다. 거래 추가·조회·검색·수정·삭제, 월별 결산, 예산, 카테고리 관리, CSV 가져오기·내보내기를 제공한다.

## 설치와 실행

Python 3.10 이상과 터미널이 필요하다. 추가 패키지 설치는 필요 없다. 아래 명령의 `python3`가 3.10 이상인지 먼저 확인한다. pyenv 사용자는 설치된 3.10 이상 버전을 선택한다.

```sh
git clone https://github.com/c1c2c8/B2-1-budget.git
cd B2-1-budget
python3 --version
python3 -m budget_app --help
python3 -m unittest discover -s tests -v
```

공개 저장소라서 읽기 권한이나 SSH 인증 없이 clone할 수 있다. ZIP으로 소스를 받았다면 압축을 푼 프로젝트 폴더에서 실행할 수 있다.

기본 저장 폴더는 현재 작업 폴더의 `./data`다. 모든 명령에서 **명령 앞에** `--data-dir`를 지정하면 저장 위치를 바꿀 수 있다.

```sh
python3 -m budget_app --data-dir ./demo-data category add
```

처음에는 빈 저장 파일 3개를 자동 생성한다. 카테고리는 `category add`의 대화형 입력으로 먼저 등록한다. 카테고리가 비어 있으면 `add`를 거부하고 등록 방법을 안내한다.

가상 거래로 주요 명령을 실행한 결과와 데이터 준비 방법은 [가상 데이터 실행 결과](docs/README.md)에 있다. 원본 데이터는 `test-data/`에 있다.

## 5분 실행 예시

아래 예시는 가상 데이터다. 비어 있는 `data` 폴더에서 시작한다. 카테고리 명령이 이름을 물으면 각 명령 다음에 표시한 이름을 입력한다.

```sh
python3 -m budget_app category add
# 입력 food
python3 -m budget_app category add
# 입력 salary
python3 -m budget_app category add
# 입력 rent
python3 -m budget_app category add
# 입력 transport
python3 -m budget_app import --from examples/transactions.csv
python3 -m budget_app list --limit 3
python3 -m budget_app budget set --month 2024-01 --amount 500000
python3 -m budget_app summary --month 2024-01 --top 3
python3 -m budget_app export --out january.csv --month 2024-01
```

예시 결과는 수입 3,000,000원, 지출 215,000원, 잔액 2,785,000원, 예산 사용률 43.0%다. 지출 순서는 rent 150,000원, food 45,000원, transport 20,000원이다. 같은 CSV를 다시 가져오면 새 ID로 거래가 추가되므로 합계가 증가한다.

## 명령

모든 명령과 하위 명령에서 `--help`를 사용할 수 있다. 정상 종료 코드는 0이며 입력·파일 오류는 2, 입력 중단은 130이다. 오류는 원인과 해결 힌트를 표준 오류로 출력한다.

| 상황 | 종료 코드 |
| --- | --- |
| 명령 또는 도움말 정상 완료 | 0 |
| 잘못된 옵션·입력, 저장소·파일 오류 | 2 |
| 대화형 입력 중 EOF 또는 Ctrl+C | 130 |

`__main__.py`는 `main()`의 반환값으로 종료한다. `handle_errors`가 오류를 잡아 위 코드로 변환한다.

실행 시간을 확인하려면 `BUDGET_SHOW_TIME=1 python3 -m budget_app list`를 실행한다. `measure_time` 데코레이터가 성공과 오류 시 표준 오류에 `[실행 시간]`을 출력한다. 기본값에서는 시간 출력을 생략한다. `handle_errors`는 별도 데코레이터로 오류 안내와 종료 코드를 처리한다.

`BUDGET_LOG=1 python3 -m budget_app list`는 `log_execution` 데코레이터로 실행 시작과 종료를 표준 오류에 기록한다. 입력 내용과 거래 데이터는 기록하지 않는다. 기본 실행은 로그를 출력하지 않는다. 세 데코레이터는 각각 로그, 시간 측정, 오류 처리 책임을 맡는다.

| 명령 | 입력과 동작 |
| --- | --- |
| `add` | 날짜, 유형, 카테고리, 양의 정수 금액, 선택 메모·태그를 순서대로 대화형 입력한다. 성공 시 ID를 출력한다. |
| `list --limit 10` | 최신순 목록. 기본 10건, limit는 양의 정수다. |
| `search` | `--from`, `--to`, `--category`, `--type`, `--q`, `--tag`를 조합한다. 지정한 조건을 모두 만족하는 거래를 출력한다. |
| `update --id ID [변경 옵션]` | 아래에서 정한 옵션 입력 방식으로 일부 필드를 바꾼다. |
| `delete --id ID` | 거래 한 건 삭제. 없는 ID는 오류다. |
| `summary --month 2024-01 --top 3` | 월별 총수입·총지출·잔액, 지출 상위 카테고리. top 기본 3개. |
| `budget set --month 2024-01 --amount 500000` | 양의 정수 예산 저장. summary에서 사용률과 초과 여부를 표시한다. |
| `category add` / `list` / `remove` | 이름 추가·목록·삭제. 추가와 삭제는 대화형 입력이며 사용 중인 카테고리 삭제는 거부한다. |
| `import --from input.csv` | CSV를 검증해 일괄 등록하고 건수를 출력한다. 오류 행이 있으면 전체 취소한다. |
| `export --out result.csv --month 2024-01` | 조건에 맞는 CSV를 생성하고 건수를 출력한다. |

```sh
python3 -m budget_app add
# 2024-01-15 → expense → food → 15000 → 점심 → meal,daily
python3 -m budget_app search --from 2024-01-01 --to 2024-01-31 --category food --type expense --q 점심 --tag meal
python3 -m budget_app update --id TX_ID --amount 17000 --memo "점심 수정"
python3 -m budget_app update --id TX_ID --memo "" --tags ""
python3 -m budget_app delete --id TX_ID
python3 -m budget_app export --out period.csv --from 2024-01-01 --to 2024-01-31
```

`TX_ID`는 `add` 또는 목록에 나온 실제 ID로 바꾼다. `update`는 **옵션 방식**으로 고정했다. `--date`, `--type`, `--category`, `--amount`, `--memo`, `--tags` 중 지정한 필드만 변경한다. 메모·태그에 빈 문자열을 지정하면 해당 값을 지운다. 변경 옵션이 없거나 ID가 없으면 오류다.

예를 들어 `category add`에서 `food`를 입력하면 `[저장 완료] category=food`가 출력되고, `category list`는 `- food`를 출력한다. `import --from examples/transactions.csv`는 `[완료] imported=4`, 예제 거래를 등록한 뒤 `export --out january.csv --month 2024-01`은 `[완료] january.csv (4 records)`를 출력한다. 없는 파일은 파일 처리 실패와 경로·권한 확인 힌트를, 잘못된 CSV 행은 행 번호와 전체 취소 안내를 표준 오류에 출력한다.

날짜는 `YYYY-MM-DD`, 유형은 `income` 또는 `expense`다. 잘못된 입력은 저장하지 않고 오류로 종료한다. 검색 기간의 시작일과 종료일은 결과에 포함한다. 메모는 대소문자를 무시한 부분 문자열, 태그와 카테고리는 정확한 값으로 비교한다.

`search`는 결과가 있을 때 거래 ID·날짜·유형·카테고리·금액·메모·태그 순서로 항목명을 한 번 표시한다. 결과가 없으면 `데이터 없음`을 표시한다.

최신순은 **거래 날짜 내림차순**, 같은 날짜는 ID 문자열 내림차순이다. UUID 순서는 입력 시각을 뜻하지 않는다. 지출 합계가 같은 카테고리는 이름 오름차순으로 정렬한다. 예산과 지출이 같으면 사용률 100%이며 초과 경고는 없다. 거래 없는 달에는 `데이터 없음`과 0 합계를 표시하고, 설정된 예산도 표시한다.

## 저장 파일과 안정성

모든 저장 파일은 UTF-8 JSONL이며 한 줄에 JSON 객체 하나를 저장한다.

| 파일 | 필드 |
| --- | --- |
| `data/transactions.jsonl` | `id`, `type`, `date`, `amount`, `category`, `memo`, `tags` |
| `data/categories.jsonl` | `name` |
| `data/budgets.jsonl` | `month`, `amount` |

거래 ID는 UUID4를 사용하며 기존 거래와 중복 여부를 확인한다. 금액은 양의 정수, 태그는 문자열 배열이다. `memo`와 `tags`의 기본값은 각각 빈 문자열과 빈 배열이다.

저장할 때 정렬을 유지하므로 조회·검색은 `yield`로 한 줄씩 읽고 결과를 바로 출력한다. 거래 추가·수정·삭제는 기존 거래를 순차 읽어 임시 파일로 병합한 뒤 `flush`, `fsync`, `os.replace`로 교체한다. 교체 전 실패하면 원본을 보존하고 임시 파일을 정리한다. 파일을 직접 편집해 정렬이나 레코드를 손상시키면 안내와 함께 중단한다. `list --limit`에서 읽지 않은 뒷부분의 손상은 그 명령으로 감지하지 않는다.

동시 CLI 실행은 저장 폴더의 `.lock` 디렉터리로 차단한다. 프로세스를 강제 종료하면 잠금이 남을 수 있다. 실행 중인 프로그램이 없는지 확인한 후 `.lock`을 삭제한다. 갑작스러운 전원 손실, 네트워크 파일 시스템과 외부 프로그램의 직접 수정에 대한 복구는 보장하지 않는다. 백업 명령은 구현하지 않았다.

수동 백업은 프로그램이 실행 중이지 않을 때 `data` 폴더의 세 JSONL 파일을 함께 별도 폴더에 복사한다. 복구할 때도 실행을 멈춘 후 현재 파일을 따로 보존하고 동일 시점의 백업 세 파일을 해당 저장 폴더에 복사한 뒤 `category list`와 `list`로 확인한다. 백업 파일이 없는 데이터는 복구할 수 없다.

## CSV 교환 형식

UTF-8, 헤더 필수다. 내부 저장 파일의 ID는 교환하지 않으며 가져올 때 새 ID를 생성한다. 입력 시 UTF-8 BOM도 허용한다.

| 열 | 필수 여부 | 형식 |
| --- | --- | --- |
| `date` | 필수 | `YYYY-MM-DD` |
| `type` | 필수 | `income` 또는 `expense` |
| `category` | 필수 | 사전 등록된 카테고리 |
| `amount` | 필수 | 양의 정수 |
| `memo` | 선택 | 문자열. 쉼표·따옴표·개행은 CSV 규칙으로 인용한다. |
| `tags` | 선택 | 쉼표로 구분한 태그 문자열. 여러 태그는 CSV 따옴표로 감싼다. |

```csv
date,type,category,amount,memo,tags
2024-01-15,expense,food,15000,"점심, 커피","meal,daily"
```

선택 열은 입력에서 생략 가능하다. 알 수 없는 열, 중복 헤더, 열 개수 불일치는 거부한다. `csv` 모듈이 인용과 개행을 처리한다. 태그의 공백·빈 항목·중복은 정리하며 태그 자체에는 쉼표를 넣을 수 없다.

가져오기는 모든 신규 행을 검증한 뒤 한 번에 저장한다. 기존 거래와 같은 CSV 행을 다시 입력해도 새 거래가 된다. 신규 행은 메모리에 모으므로 가져오는 파일 크기에 비례한 메모리가 필요하다. 기존 거래와 ID를 대조하므로 대량 가져오기 비용이 증가한다.

입력과 출력 모두 위 CSV 열 순서·형식을 사용한다. 입력 오류는 `[오류] CSV ...행 오류 ... 전체 가져오기를 취소했습니다.`와 힌트를 출력하며 부분 반영이나 별도 오류 보고서 파일은 제공하지 않는다.

내보내기는 `--month` 또는 `--from`과 `--to` 한 쌍을 필수로 받으며 두 방식을 동시에 지정할 수 없다. 결과가 없으면 헤더만 생성한다. 이미 존재하는 출력 파일과 내부 저장 파일에는 덮어쓰지 않는다. 출력 디렉터리는 미리 있어야 한다. 임시 파일의 완료 후 하드 링크로 결과를 만들므로 파일 시스템의 하드 링크 지원이 필요하다.

## 구조와 검증

### 클래스와 인스턴스의 책임

| 클래스 | 역할 | 인스턴스가 가진 데이터 |
| --- | --- | --- |
| `Transaction` | 거래 한 건의 유효성을 검사하고 저장할 딕셔너리로 변환한다. | ID, 유형, 날짜, 금액, 카테고리, 메모, 태그 |
| `Repository` | 세 JSONL 파일을 읽고 안전하게 교체하며 실행 잠금을 관리한다. | 저장 폴더와 거래·카테고리·예산 파일 경로 |
| `BudgetService` | 거래 검증, 검색, 예산 집계와 CSV 교환 규칙을 수행한다. | 사용할 `Repository` 참조 |
| `Parser` | 명령행 인자를 해석하고 입력 오류를 안내한다. | argparse가 관리하는 명령과 옵션 설정 |
| `BudgetError` | 오류 원인과 해결 힌트를 전달한다. | 오류 메시지와 `hint` |

거래 추가는 `cli.main`이 입력을 받아 `BudgetService.add`에 전달하고, 서비스가 `Transaction`을 검증한 뒤 `Repository.rewrite`로 파일을 갱신한다. 재실행 시 `Repository.session`이 파일이 없는 경우 생성하고 기존 파일은 그대로 읽는다.

호출 흐름은 `CLI → BudgetService → Transaction 검증 → Repository → JSONL`이다.

`Repository(Path("./data"))`가 저장 경로를 갖고 `BudgetService(repository)`가 이 객체를 사용한다. `service.add(...)`는 거래 값으로 `Transaction`을 만들고 저장소를 호출한다. `Transaction.amount`의 타입은 `int`이며 `BudgetService.search()`는 `Iterator[Transaction]`을 반환한다. 타입 힌트와 별도로 `Transaction.__post_init__`이 런타임 값을 검증한다.

저장 시 기존 파일의 정렬 순서를 유지해 병합한다. 검색은 저장된 최신순으로 한 행씩 읽어 조건을 검사하고 일치하는 항목을 내보낸다. 검색 결과를 메모리에서 다시 정렬하지 않는다. 예산 경고는 지출이 예산보다 클 때 출력한다.

파일 교체는 임시 파일 작성, flush와 fsync, `os.replace` 순서다. 교체 전에 실패하면 원본을 유지하고 임시 파일을 정리한다. CSV import는 모든 행을 검증한 후 저장하며 오류가 있으면 전체를 취소한다. 부분 반영은 지원하지 않는다. export는 선택 기간을 CSV로 쓰며 기존 출력 파일은 덮어쓰지 않는다.

### JSONL과 CSV 선택

| 형식 | 장점 | 비용과 사용처 |
| --- | --- | --- |
| JSONL | 한 줄씩 JSON 객체를 읽을 수 있고 태그 배열과 필드 이름을 그대로 보존한다. | 필드명이 매 행 반복돼 파일이 커질 수 있다. 내부 거래·카테고리·예산 저장에 사용한다. |
| CSV | 표 형식이라 스프레드시트와 다른 도구 간 교환이 쉽다. | 배열은 문자열로 변환해야 하고 쉼표·따옴표·개행을 CSV 규칙으로 처리해야 한다. 가져오기와 내보내기에 사용한다. |

JSONL은 타입이 다른 필드와 태그 배열을 유지하면서 거래를 한 줄씩 읽기 위해 선택했다. CSV는 지정된 교환 스키마를 따르며 `csv` 모듈이 인용을 처리한다.

### 대용량 처리와 개선 방향

10만 건 가상 거래, 15,000,000바이트 JSONL을 macOS와 Python 3.10.4에서 `BudgetService.search()`로 전부 순회한 결과 0.79초, `tracemalloc` 기준 Python 할당 최고 37,437바이트였다. 출력과 파일 생성은 측정에 포함하지 않았다. 이 값은 해당 실행의 결과이며 전체 프로세스 메모리나 다른 환경의 성능을 뜻하지 않는다.

10만 건에서 검색은 파일을 순차적으로 읽으므로 조건에 맞는 건을 찾으려면 최대 10만 행을 검사한다. 추가·수정·삭제는 정렬을 유지하려고 전체 파일을 다시 쓴다. CSV 가져오기는 신규 행을 메모리에 모으고, 각 행의 ID를 기존 파일 전체와 대조하므로 기존 N건과 신규 M건에 대해 최대 N×M 수준의 읽기가 발생한다. 개선 우선순위는 ① 기존 ID를 한 번 읽어 집합으로 대조하고 ② 신규 행을 임시 파일에 검증·정렬해 메모리 사용량을 제한하며 ③ 데이터 규모가 더 커지면 인덱스가 있는 저장소를 검토하는 것이다. 이는 현재 구현의 개선안이다.

①은 반복 파일 읽기를 한 번으로 줄이는 대신 ID 집합에 메모리를 사용한다. ②는 신규 거래 전체를 메모리에 보관하는 부담을 줄이는 대신 임시 디스크 공간이 필요하다. ③은 ID나 기간 조회의 전체 스캔을 줄일 수 있지만 인덱스 유지 비용과 저장 구조 변경이 필요하다. 예상 효과이며 측정하지 않았다.

| 모듈 | 책임 |
| --- | --- |
| `models.py` | Transaction dataclass, 날짜·금액 검증, 도메인 오류 |
| `storage.py` | JSONL, 제너레이터, 정렬 병합, 임시 파일 교체, 실행 잠금 |
| `service.py` | 거래·검색·결산·카테고리·예산·CSV 규칙 |
| `cli.py` | argparse, 대화형 입력, 출력, `handle_errors` 데코레이터 |
| `__main__.py` | Python 버전 확인과 진입점 |

macOS / Python 3.10.4에서 `python3 -m unittest discover -s tests -v`의 16개 테스트가 통과했다. 실제 CLI subprocess 재실행, 모든 도움말, 정상·빈 값·오류·경계, CSV 왕복, 쓰기 실패 주입, 원본 보존, 선택적 시간 측정과 로그, 20,000행 조회를 포함한다. 대용량 테스트는 조회 중 Python 할당 메모리의 최대값이 1 MB 미만인지 확인한다. 전체 프로세스 메모리 측정과 다중 운영체제 검증은 수행하지 않았다.

필수 요건 대응과 확인 근거는 [REQUIREMENTS.md](REQUIREMENTS.md)에 정리했다. 보너스 중 수정·삭제의 원자적 교체를 적용했다. 백업·반복 거래·열 너비를 맞춘 표 출력은 구현하지 않았다.
