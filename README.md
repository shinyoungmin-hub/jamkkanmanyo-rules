# 잠깐만요 — 매일 사기 수법 업데이트 저장소

이 저장소에 새 규칙 파일을 올리면, 서버(api.jamkkanmanyo.com)가 2분마다 확인해 **안전 기준을 통과할 때만** 자동 배포합니다. PC가 꺼져 있어도 동작합니다.

- `rules/FORMAT.md` — **파일 형식·누적 규칙·안전 기준 (매일 작업 전에 반드시 읽기)**
- `rules/pending/rules-YYYYMMDDNN.json` — 배포할 규칙 (version 이 가장 큰 파일이 현재 배포본보다 크면 배포 시도)
- `rules/*_samples.txt` — 오탐·탐지율 검사용 예문 (서버가 함께 가져감)
- `rules/base_lexicon.reference.json` — 참고용 (서버는 이 파일을 쓰지 않음. 종류·가중치는 앱/서버 코드로만 바뀜)
- `rules/reports/` — 날짜별 보고서

배포 결과 확인: https://api.jamkkanmanyo.com/v1/rules/status

되돌리기: 이전 배포본 내용을 version 을 더 크게 바꿔 새 파일로 올리면 됩니다.
