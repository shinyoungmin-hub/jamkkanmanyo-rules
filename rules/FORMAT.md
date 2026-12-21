# 규칙 파일 형식 (매일 업데이트 작업용)

## 가장 중요한 규칙 — 누적 방식
배포본은 **통째로 교체**돼요. 새 파일은 반드시 `rules/pending/` 에서 version 이 가장 큰 파일을 복사해서 시작하고,
기존 `addTerms`·`removeTerms`·`directory`·`home`·`sources` 를 **그대로 유지한 채** 새 내용만 더해요.
(빼먹으면 앱에서 그 단어·번호·첫 화면 정보가 사라져요.)

- `version`: YYYYMMDDNN (오늘 날짜 + 그날 순번 01, 02…). 지금 가장 큰 version 보다 커야 해요.
- `notice`: **새 수법을 반영한 날에만** 넣고, `id` 는 version 과 같은 문자열. 새 수법이 없는 날은 notice 를 빼요(같은 공지가 다시 뜨지 않게).
- `home.recentCase`: 더 최근의 큰 사례가 나오면 교체. `home.stats`: 새 연간 통계가 공식 발표되면 교체.
- `addTerms` 종류(키): INSTITUTION_IMPERSONATION, REMOTE_CONTROL, MONEY_REQUEST, URGENCY, AUTH_CODE, DEVICE_BROKEN, NEW_NUMBER_CLAIM, MESSENGER_CONTEXT, LURE_TOPIC
  - 국가기관·병의원·택배·배달·과태료·청첩장·부고 등 **링크로 유인하는 주제**는 LURE_TOPIC 에 넣어요.
    → 모르는 번호 + 링크 + 이 주제 + 공식 도메인(.go.kr / gov.kr) 아님 = 앱이 '위험'으로 분류.
  - 단어 길이 2~30자, 종류당 150개 이하, 하루 새 단어 100개 이하.
- `callTerms` 종류(통화 녹음 분석용, 띄어쓰기 없이 2~30자, 종류당 60개 이하): INSTITUTION, CRIME_INVOLVEMENT, SAFE_ACCOUNT, CASH_HANDOFF, LOAN_BAIT, ADVANCE_FEE, FAMILY_IMPERSONATION, REMOTE_APP, CREDENTIALS, SECRECY, FAMILY_THREAT, URGENCY
- 흔한 말(확인, 안내, 고객님, 엄마 등)은 넣지 않아요 — 정상 문자 오탐이 생기면 서버가 배포를 막아요.
- `directory`: 공식 대표번호만(010·070 금지, 숫자 3~12자리). 하루 새 번호 50개 이하.
- 예문: 새 수법 사기 문자 예시를 `rules/scam_samples.txt` 에 한 줄씩 추가하면 탐지 검사가 강해져요.
  사기 통화 대화 예시는 `rules/call_scam_samples.txt`, 헷갈릴 정상 통화는 `rules/call_benign_samples.txt`. 비슷한 정상 문자도 `rules/benign_samples.txt` 에 추가하면 오탐 검사가 강해져요. **실제 개인 번호·이름·링크는 넣지 않아요.**

## 필드 설명 (서버 코드 주석 그대로)
```
매일 사기 문구 업데이트 — 검증 · 오탐 검사 · 배포 · 앱 공지.

앱(remote/PhishingRuleUpdates.kt)과 같은 규칙으로 검사한다. 서버가 배포하는 건 "문구 목록"뿐이고,
점수 가중치·위험 기준은 앱 코드에만 있다.

파일 형식 (rules/pending/rules-YYYYMMDDNN.json):
{
  "version": 2026122001,             # YYYYMMDDNN(날짜+그날 순번), 이전 배포보다 커야 함
  "notice": {                        # 새 수법이 있을 때만. 앱이 팝업·알림으로 한 번 보여 준다
    "id": "2026122001", "title": "...(40자 이내)", "body": "주의사항(400자 이내)",
    "changes": ["새로 적용된 내용(80자 이내)", ...]   # 최대 8개
  },
  "directory": [                     # 기관·기업 공식 대표번호 — 이 번호에서 온 문자·전화는 '확인된 기관'으로 본다
    {"number": "15771000", "name": "국민건강보험공단"}, ...   # 숫자 3~12자리, 이름 30자 이내
  ],
  "home": {                          # 앱 첫 화면(영상 아래) — 연간 피해 통계 + 최근 사례 1건
    "stats": {"year": 2025, "cases": 23360, "lossWon": 1257800000000, "source": "경찰청"},
    "recentCase": {"date": "2026-10-26", "title": "(40자 이내)", "body": "(200자 이내)", "source": "(40자 이내)"}
  },
  "publishedAt": "2026-12-17",
  "addTerms":    {"INSTITUTION_IMPERSONATION": ["..."], ...},
  "removeTerms": {"URGENCY": ["..."]},
  "callTerms":   {"SAFE_ACCOUNT": ["..."]},  # 통화 녹음 분석용 추가 단어(서버 전용, 앱으로는 안 내려감)
  "sources": [{"title": "...", "url": "..."}],   # 앱은 무시, 기록용
  "notes": "..."
}
```

## 서버 안전 기준
```
자동 배포(autopublish) 안전 기준 — 하나라도 어기면 배포하지 않는다
  · 형식 오류 없음, 버전이 현재 배포본보다 큼
  · 정상 문자 새 오탐 0건, 정상 문자 경고 수가 늘지 않음
  · 사기 문자 경고 수가 줄지 않음
  · 이번 달 새로 더한 문구 ≤ 100개, 뺀 문구 ≤ 30개 (한 번에 크게 바뀌지 않게)
  · 통화 단어: 정상 통화 예문이 '위험'으로 새로 바뀌지 않음, 사기 통화 예문 탐지가 줄지 않음
배포 직전 파일은 published.prev.json 으로 남겨 rollback 으로 즉시 되돌릴 수 있다.
```

## 결과 확인
푸시 후 2~4분 뒤 https://api.jamkkanmanyo.com/v1/rules/status
- `liveVersion` = 새 version, `sync.result` = `published` → 성공
- `sync.result` = `blocked` → 안전 기준 미달 (`sync.log` 에 이유). 같은 파일은 다시 시도하지 않으니 고쳐서 version 을 올린 새 파일로 올려요.
- `sync.result` = `error` → 서버가 저장소를 못 읽음
