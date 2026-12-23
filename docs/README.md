# 가상 데이터 실행 결과

B2-1 폴더에서 Python 3.10.4로 실행한 실제 결과다. 모든 이름과 거래는 가상 데이터다. 명령은 위에서 아래 순서로 실행했다. add와 import가 생성하는 ID와 임시 내보내기 경로는 실행마다 달라진다.

## 초기 데이터 준비

기존 data를 보존한 뒤 다음 명령으로 가상 JSONL 파일을 복사해 시작했다. 대상 data에 기존 파일이 있으면 덮어쓰므로 먼저 백업한다.

```sh
mkdir -p data
cp test-data/*.jsonl data/
```

`test-data/import.csv`는 별도 가져오기 입력이다. 아래 실행 후 data는 초기 가상 JSONL 파일로 다시 복사해 두었다.

## 초기 거래 목록

```text
$ python3 -m budget_app list --limit 10
TX-MOCK-005 | 2024-01-20 | expense | 'food' | 40000 | '저녁 식사' | 'meal'
TX-MOCK-004 | 2024-01-15 | expense | 'food' | 45000 | '점심, 저녁' | 'meal,daily'
TX-MOCK-003 | 2024-01-14 | income | 'salary' | 3000000 | '월급' | ''
TX-MOCK-002 | 2024-01-12 | expense | 'transport' | 20000 | '교통카드' | 'commute'
TX-MOCK-001 | 2024-01-01 | expense | 'rent' | 150000 | '월세' | 'fixed'
종료 코드: 0
```

## 조건 검색

```text
$ python3 -m budget_app search --category food --tag meal
거래 ID | 날짜 | 유형 | 카테고리 | 금액 | 메모 | 태그
TX-MOCK-005 | 2024-01-20 | expense | 'food' | 40000 | '저녁 식사' | 'meal'
TX-MOCK-004 | 2024-01-15 | expense | 'food' | 45000 | '점심, 저녁' | 'meal,daily'
종료 코드: 0
```

## 검색 결과 없음

```text
$ python3 -m budget_app search --tag missing
데이터 없음
종료 코드: 0
```

## 카테고리 목록

```text
$ python3 -m budget_app category list
- food
- salary
- transport
- rent
종료 코드: 0
```

## 카테고리 추가

```text
$ python3 -m budget_app category add
입력 순서: hobby
카테고리 이름 > [저장 완료] category=hobby
종료 코드: 0
```

## 카테고리 삭제

```text
$ python3 -m budget_app category remove
입력 순서: hobby
카테고리 이름 > [삭제 완료] category=hobby
종료 코드: 0
```

## 사용 중 카테고리 삭제 오류

```text
$ python3 -m budget_app category remove
입력 순서: food
카테고리 이름 > [오류] 사용 중인 카테고리는 삭제할 수 없습니다.
[힌트] 관련 거래를 수정하거나 삭제한 뒤 다시 시도하세요.
종료 코드: 2
```

## 예산 설정

```text
$ python3 -m budget_app budget set --month 2024-01 --amount 500000
[저장 완료] 2024-01 예산 500000원
종료 코드: 0
```

## 월별 결산

```text
$ python3 -m budget_app summary --month 2024-01 --top 3
총 수입 3000000원
총 지출 255000원
잔액 2745000원
예산 500000원 (사용률 51.0%)
예산 초과 없음
지출 TOP 3
1) rent 150000원
2) food 85000원
3) transport 20000원
종료 코드: 0
```

## 거래 추가

```text
$ python3 -m budget_app add
입력 순서: 2024-01-23 → expense → food → 15000 → 점심 → meal
날짜(YYYY-MM-DD) > 유형(income/expense) > 카테고리 > 금액(양의 정수) > 메모(선택) > 태그(쉼표 구분, 선택) > [저장 완료] id=TX-c71e6d7b3ad5458cac0057ac738a3e1d
종료 코드: 0
```

## 거래 수정

```text
$ python3 -m budget_app update --id TX-MOCK-005 --amount 42000 --memo '저녁 수정'
[수정 완료] id=TX-MOCK-005
종료 코드: 0
```

## 수정 결과 검색

```text
$ python3 -m budget_app search --q '저녁 수정'
거래 ID | 날짜 | 유형 | 카테고리 | 금액 | 메모 | 태그
TX-MOCK-005 | 2024-01-20 | expense | 'food' | 42000 | '저녁 수정' | 'meal'
종료 코드: 0
```

## 거래 삭제

```text
$ python3 -m budget_app delete --id TX-MOCK-002
[삭제 완료] id=TX-MOCK-002
종료 코드: 0
```

## 없는 거래 삭제 오류

```text
$ python3 -m budget_app delete --id TX-MOCK-002
[오류] 없는 데이터입니다.
[힌트] list 또는 search로 거래 ID를 확인하세요.
종료 코드: 2
```

## CSV 가져오기

```text
$ python3 -m budget_app import --from test-data/import.csv
[완료] imported=2
종료 코드: 0
```

## CSV 내보내기

```text
$ python3 -m budget_app export --out /var/folders/vm/slr74d5160d7wcf4gnvp97780000gn/T/codyssey-b21-export-lg84ywo6/january.csv --month 2024-01
[완료] /var/folders/vm/slr74d5160d7wcf4gnvp97780000gn/T/codyssey-b21-export-lg84ywo6/january.csv (7 records)
종료 코드: 0
```

생성된 CSV 내용

```csv
date,type,category,amount,memo,tags
2024-01-23,expense,food,15000,점심,meal
2024-01-22,income,salary,100000,상여금,
2024-01-21,expense,food,12000,간식,snack
2024-01-20,expense,food,42000,저녁 수정,meal
2024-01-15,expense,food,45000,"점심, 저녁","meal,daily"
2024-01-14,income,salary,3000000,월급,
2024-01-01,expense,rent,150000,월세,fixed
```

## 최종 결산

```text
$ python3 -m budget_app summary --month 2024-01 --top 3
총 수입 3100000원
총 지출 264000원
잔액 2836000원
예산 500000원 (사용률 52.8%)
예산 초과 없음
지출 TOP 3
1) rent 150000원
2) food 114000원
종료 코드: 0
```

## 빈 달 결산

```text
$ python3 -m budget_app summary --month 2024-02
데이터 없음
총 수입 0원
총 지출 0원
잔액 0원
지출 TOP 3
종료 코드: 0
```
