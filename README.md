# Open-Box

개인 데이터 저장소의 정기 수집 작업을 실행하는 워크플로 전용 저장소입니다.
이 저장소에는 워크플로만 있고, 수집 코드·데이터·양식은 비공개 데이터 저장소에 있습니다.

## 워크플로
| 파일 | 실행 | 내용 |
|---|---|---|
| collect.yml | 예약·수동 | 데이터 저장소를 받아 그 안의 수집 코드를 실행하고 결과를 데이터 저장소에 커밋 |
| check-keys.yml | 수동 | 데이터 저장소 키·API 키 등록 점검(성공·실패만 출력) |
| cancel-check.yml | 수동 | 단계 시간 초과·실행 취소 시 동작 실측 |
| heartbeat.yml | 매월 | 예약 실행 자동 비활성화(60일 무활동) 방지 |
| weekly-check.yml | 매주 월 09:23 | 항목별 갱신 지연 점검 → 지연 시 Issue(메일 알림), 정상 시 닫음 |
| probe.yml | 수동 | 수집 대상 사이트 접속 진단(응답 코드·길이·시간만) |

## 설정
- Repository secrets: `DATA_READ_KEY`, `ECOS_API_KEY`, `DART_API_KEY`
- Environment `data-write`(main 한정): `DATA_WRITE_KEY`
- 공개 실행 로그에는 작업명·성공 여부만 남기고, 수집 스크립트 출력은 데이터 저장소에만 기록합니다
- 외부 기여(포크 PR)는 받지 않습니다

## 점검
`python -m pytest tests` — 워크플로 정적 점검(시간 제한, 노출 경로, 액션 커밋 고정)
