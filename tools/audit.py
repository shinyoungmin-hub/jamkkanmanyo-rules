#!/usr/bin/env python3
"""잠깐만요 규칙 점검 도구 — 매일 작업 전·후에 돌린다.

사용법 (저장소 루트에서):
  python3 tools/audit.py                 # 최신 pending 파일 점검 보고서 출력
  python3 tools/audit.py --file rules/pending/rules-2026122401.json
  python3 tools/audit.py --update-ledger # 최신 파일의 새 문구를 meta/term_ledger.json 에 기록
  python3 tools/audit.py --json          # 기계가 읽을 요약(JSON)

서버 검사(오탐·탐지율 점수)를 그대로 흉내 내지는 않는다. 점수 계산은 앱/서버 코드에만 있다.
여기서는 서버가 막기 전에 알 수 있는 것과, 서버가 알려 주지 않는 것을 본다.
  1) 예산: 서버 로그의 '추가 문구 N개'는 파일 전체 addTerms 수와 같다(2026-12-23 확인).
     파일이 누적 방식이라 이 수는 저절로 줄지 않는다 → 한도(100)에 가까우면 잉여 문구부터 정리.
  2) 잉여 문구: 같은 종류에 더 짧은 문구(기본 사전 또는 추가 문구)가 이미 들어 있어 점수에 보탬이 없는 문구.
     앱은 띄어쓰기를 뺀 문장에 문구가 '들어 있는지'로 찾고, 같은 종류는 한 번만 점수가 오른다.
  3) 오탐 위험: 정상 예문에 들어 있는 문구.
  4) 예문 공백: 어떤 사기 예문에도 걸리지 않는 문구(서버의 '탐지 감소 없음' 검사가 지켜 주지 못함).
  5) 형식: 길이·띄어쓰기·종류별 개수·대표번호·공지 길이.
  6) 앱 기본 사전 편입 후보: 30일 넘게 문제없이 쓰인 문구 — 앱 업데이트 때 기본 사전으로 옮기고 addTerms 에서 뺀다.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
LEDGER = ROOT / "meta" / "term_ledger.json"

ADD_LIMIT_TOTAL = 100      # 서버: 새로 더한 문구 ≤ 100 (150 상향 요청됨 — 서버 코드가 바뀐 뒤에만 150으로)
REMOVE_LIMIT = 30          # 서버: 뺀 문구 ≤ 30
ADD_KIND_LIMIT = 150
CALL_KIND_LIMIT = 60
DAILY_NEW_LIMIT = 100
ADD_KINDS = ["INSTITUTION_IMPERSONATION", "REMOTE_CONTROL", "MONEY_REQUEST", "URGENCY", "AUTH_CODE",
             "DEVICE_BROKEN", "NEW_NUMBER_CLAIM", "MESSENGER_CONTEXT", "LURE_TOPIC"]
CALL_KINDS = ["INSTITUTION", "CRIME_INVOLVEMENT", "SAFE_ACCOUNT", "CASH_HANDOFF", "LOAN_BAIT", "ADVANCE_FEE",
              "FAMILY_IMPERSONATION", "REMOTE_APP", "CREDENTIALS", "SECRECY", "FAMILY_THREAT", "URGENCY"]
GRADUATE_DAYS = 30


def norm(s):
    return "".join(s.split()).lower()


def pending_files():
    return sorted(RULES.glob("pending/rules-*.json"), key=lambda p: int(json.loads(p.read_text())["version"]))


def load_samples(name):
    p = RULES / name
    if not p.exists():
        return []
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def version_date(v):
    s = str(v)
    return dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def prev_file(files, cur):
    older = [f for f in files if int(json.loads(f.read_text())["version"]) < int(cur["version"])]
    return json.loads(older[-1].read_text()) if older else None


def month_start_file(files, cur):
    """이번 달 1일 이전의 마지막 파일(없으면 None) — 서버가 월 단위로 센다면 이 파일과의 차이가 '이번 달 추가'."""
    first = version_date(cur["version"]).replace(day=1)
    older = [json.loads(f.read_text()) for f in files]
    older = [d for d in older if version_date(d["version"]) < first]
    return older[-1] if older else None


def term_set(d, key):
    return {(k, t) for k, v in (d or {}).get(key, {}).items() for t in v}


def audit(path):
    files = pending_files()
    d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    base = {g["kind"]: g["terms"] for g in json.loads((RULES / "base_lexicon.reference.json").read_text())["groups"]}
    scam, benign = load_samples("scam_samples.txt"), load_samples("benign_samples.txt")
    cscam, cbenign = load_samples("call_scam_samples.txt"), load_samples("call_benign_samples.txt")
    nscam, nbenign = [norm(x) for x in scam], [norm(x) for x in benign]
    ncscam, ncbenign = [norm(x) for x in cscam], [norm(x) for x in cbenign]
    errors, warns = [], []
    r = {"file": str(pathlib.Path(path).name), "version": d.get("version")}

    # 1) 예산
    add_total = sum(len(v) for v in d.get("addTerms", {}).values())
    rem_total = sum(len(v) for v in d.get("removeTerms", {}).values())
    prev = prev_file(files, d)
    ms = month_start_file(files, d)
    new_today = term_set(d, "addTerms") - term_set(prev, "addTerms")
    dropped_today = term_set(prev, "addTerms") - term_set(d, "addTerms")
    month_new = term_set(d, "addTerms") - term_set(ms, "addTerms")
    r["budget"] = {
        "addTermsTotal": add_total, "limit": ADD_LIMIT_TOTAL, "left": ADD_LIMIT_TOTAL - add_total,
        "addedVsMonthStart": len(month_new), "removeTermsTotal": rem_total,
        "newVsPrevious": len(new_today), "droppedVsPrevious": len(dropped_today),
        "callTermsTotal": sum(len(v) for v in d.get("callTerms", {}).values()),
    }
    if add_total > ADD_LIMIT_TOTAL:
        errors.append(f"addTerms 합계 {add_total}개 > {ADD_LIMIT_TOTAL} — 서버가 막는다. 잉여 문구부터 빼라.")
    elif add_total > ADD_LIMIT_TOTAL - 15:
        warns.append(f"addTerms 합계 {add_total}개 — 남은 예산 {ADD_LIMIT_TOTAL - add_total}개. 잉여 문구 정리를 먼저.")
    if rem_total > REMOVE_LIMIT:
        errors.append(f"removeTerms {rem_total}개 > {REMOVE_LIMIT}")
    if len(new_today) > DAILY_NEW_LIMIT:
        errors.append(f"하루 새 문구 {len(new_today)}개 > {DAILY_NEW_LIMIT}")

    # 2) 잉여 문구
    redundant = []
    for k, v in d.get("addTerms", {}).items():
        pool = [(u, "기본") for u in base.get(k, [])] + [(u, "추가") for u in v]
        for t in v:
            cover = [f"{u}({s})" for u, s in pool if norm(u) != norm(t) and norm(u) in norm(t)]
            if cover:
                redundant.append({"kind": k, "term": t, "coveredBy": cover})
    dup_in_kind = [(k, t) for k, v in d.get("addTerms", {}).items() for t in set(v) if v.count(t) > 1]
    for k, t in dup_in_kind:
        errors.append(f"같은 종류 안 중복: {k} '{t}'")
    r["redundant"] = redundant

    # 3) 오탐 위험 / 4) 예문 공백
    benign_hits, no_cover = [], []
    for k, v in d.get("addTerms", {}).items():
        for t in v:
            hb = [benign[i] for i, s in enumerate(nbenign) if norm(t) in s]
            if hb:
                benign_hits.append({"kind": k, "term": t, "samples": hb[:2]})
            if not any(norm(t) in s for s in nscam):
                no_cover.append({"kind": k, "term": t})
    call_benign_hits, call_no_cover = [], []
    for k, v in d.get("callTerms", {}).items():
        for t in v:
            hb = [cbenign[i] for i, s in enumerate(ncbenign) if norm(t) in s]
            if hb:
                call_benign_hits.append({"kind": k, "term": t, "samples": hb[:2]})
            if not any(norm(t) in s for s in ncscam):
                call_no_cover.append({"kind": k, "term": t})
    r["benignHits"], r["noScamSample"] = benign_hits, no_cover
    r["callBenignHits"], r["callNoScamSample"] = call_benign_hits, call_no_cover

    # 5) 형식
    for k, v in d.get("addTerms", {}).items():
        if k not in ADD_KINDS:
            errors.append(f"모르는 addTerms 종류: {k}")
        if len(v) > ADD_KIND_LIMIT:
            errors.append(f"{k} {len(v)}개 > {ADD_KIND_LIMIT}")
        for t in v:
            if not (2 <= len(t) <= 30) or any(c.isspace() for c in t):
                errors.append(f"문구 형식(2~30자, 띄어쓰기 없음) 위반: {k} '{t}'")
    for k, v in d.get("callTerms", {}).items():
        if k not in CALL_KINDS:
            errors.append(f"모르는 callTerms 종류: {k}")
        if len(v) > CALL_KIND_LIMIT:
            errors.append(f"통화 {k} {len(v)}개 > {CALL_KIND_LIMIT}")
        for t in v:
            if not (2 <= len(t) <= 30):
                errors.append(f"통화 문구 길이 위반: {k} '{t}'")
    for e in d.get("directory", []):
        num = e.get("number", "")
        if not num.isdigit() or not (3 <= len(num) <= 12) or num.startswith(("010", "070")):
            errors.append(f"대표번호 위반: {num} {e.get('name')}")
        if len(e.get("name", "")) > 30:
            errors.append(f"대표번호 이름 30자 초과: {e.get('name')}")
    nums = [e.get("number") for e in d.get("directory", [])]
    for x in set(nums):
        if nums.count(x) > 1:
            warns.append(f"대표번호 중복: {x}")
    n = d.get("notice")
    if n:
        if n.get("id") != str(d["version"]):
            errors.append("notice.id 가 version 과 다르다")
        if len(n.get("title", "")) > 40 or len(n.get("body", "")) > 400:
            errors.append("notice 제목 40자/본문 400자 초과")
        ch = n.get("changes", [])
        if len(ch) > 8 or any(len(c) > 80 for c in ch):
            errors.append("notice.changes 8개/80자 초과")
    rc = d.get("home", {}).get("recentCase", {})
    if len(rc.get("title", "")) > 40 or len(rc.get("body", "")) > 200 or len(rc.get("source", "")) > 40:
        errors.append("home.recentCase 길이 초과")
    if rc.get("date"):
        age = (version_date(d["version"]) - dt.date.fromisoformat(rc["date"])).days
        r["recentCaseAgeDays"] = age
        if age > 14:
            warns.append(f"최근 사례가 {age}일 지남 — 더 최근 실제 사례가 있으면 교체")
    if prev:
        for key in ("directory", "sources"):
            old = {json.dumps(x, ensure_ascii=False, sort_keys=True) for x in prev.get(key, [])}
            cur = {json.dumps(x, ensure_ascii=False, sort_keys=True) for x in d.get(key, [])}
            if old - cur:
                warns.append(f"이전 파일의 {key} {len(old - cur)}개가 빠졌다 — 누적 방식 확인")
        lost_call = term_set(prev, "callTerms") - term_set(d, "callTerms")
        if lost_call:
            warns.append(f"이전 파일의 callTerms {len(lost_call)}개가 빠졌다")
        if dropped_today:
            warns.append(f"이전 파일의 addTerms {len(dropped_today)}개가 빠졌다(의도한 정리인지 확인): "
                         + ", ".join(t for _, t in sorted(dropped_today)))

    # 예문 위생
    hygiene = {}
    for name, rows in [("scam_samples.txt", scam), ("benign_samples.txt", benign),
                       ("call_scam_samples.txt", cscam), ("call_benign_samples.txt", cbenign)]:
        dups = sorted({x for x in rows if rows.count(x) > 1})
        hygiene[name] = {"lines": len(rows), "duplicates": dups}
        if dups:
            warns.append(f"{name} 중복 예문 {len(dups)}개")
        overlap = set(map(norm, rows))
        if name == "scam_samples.txt":
            both = overlap & set(nbenign)
            if both:
                errors.append(f"같은 문장이 사기·정상 예문에 모두 있음: {len(both)}개")
    r["samples"] = hygiene

    # 6) 편입 후보
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
    today = version_date(d["version"])
    bad = {(x["kind"], x["term"]) for x in benign_hits} | {(x["kind"], x["term"]) for x in redundant}
    covered = {(k, t) for k, v in d.get("addTerms", {}).items() for t in v} - {(x["kind"], x["term"]) for x in no_cover}
    grads = []
    for k, terms in ledger.get("addTerms", {}).items():
        for t, info in terms.items():
            if (k, t) in covered and (k, t) not in bad and info.get("removedVersion") is None:
                if (today - dt.date.fromisoformat(info["addedAt"])).days >= GRADUATE_DAYS:
                    grads.append({"kind": k, "term": t, "addedAt": info["addedAt"]})
    r["graduateCandidates"] = grads
    r["errors"], r["warnings"] = errors, warns
    return r, d


def update_ledger(d, files):
    led = json.loads(LEDGER.read_text()) if LEDGER.exists() else {"_comment": "", "addTerms": {}, "callTerms": {}}
    v = str(d["version"])
    at = version_date(d["version"]).isoformat()
    srcs = [s.get("url") for s in d.get("sources", [])]
    prev = prev_file(files, d)
    new_src = [s.get("url") for s in d.get("sources", []) if s not in (prev or {}).get("sources", [])]
    changed = 0
    for key in ("addTerms", "callTerms"):
        cur = term_set(d, key)
        book = led.setdefault(key, {})
        for k, t in sorted(cur):
            e = book.setdefault(k, {}).get(t)
            if e is None or e.get("removedVersion"):
                book[k][t] = {"addedVersion": v, "addedAt": at, "sources": new_src[:3] or srcs[-1:], "removedVersion": None}
                changed += 1
        for k, terms in book.items():
            for t, e in terms.items():
                if (k, t) not in cur and e.get("removedVersion") is None:
                    e["removedVersion"] = v
                    changed += 1
    LEDGER.parent.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return changed


def print_report(r):
    b = r["budget"]
    print(f"# 규칙 점검 — {r['file']} (v{r['version']})\n")
    print("## 예산")
    print(f"- addTerms 합계 {b['addTermsTotal']} / {b['limit']} (남은 {b['left']}) — 서버 로그 '추가 문구 N개'와 같은 수")
    print(f"- 이번 달 1일 이후 늘어난 문구 {b['addedVsMonthStart']} · 직전 파일 대비 새 문구 {b['newVsPrevious']}, 빠진 문구 {b['droppedVsPrevious']}")
    print(f"- removeTerms {b['removeTermsTotal']} / {REMOVE_LIMIT} · callTerms 합계 {b['callTermsTotal']}")
    if "recentCaseAgeDays" in r:
        print(f"- 첫 화면 최근 사례: {r['recentCaseAgeDays']}일 전")
    print(f"\n## 잉여 문구 {len(r['redundant'])}개 (빼도 점수 그대로 — 예산 회수 1순위)")
    for x in r["redundant"]:
        print(f"- {x['kind']} '{x['term']}' ← {', '.join(x['coveredBy'])}")
    print(f"\n## 정상 예문에 걸리는 문구 {len(r['benignHits'])}개 (오탐 위험 — 구체화하거나 빼기 검토)")
    for x in r["benignHits"]:
        print(f"- {x['kind']} '{x['term']}' : {x['samples'][0]}")
    for x in r["callBenignHits"]:
        print(f"- 통화 {x['kind']} '{x['term']}' : {x['samples'][0]}")
    print(f"\n## 사기 예문이 없는 문구 {len(r['noScamSample'])}개 · 통화 {len(r['callNoScamSample'])}개 (예문을 더해 서버 검사가 지키게)")
    print("- " + ", ".join(f"{x['term']}" for x in r["noScamSample"]) if r["noScamSample"] else "- 없음")
    if r["callNoScamSample"]:
        print("- 통화: " + ", ".join(x["term"] for x in r["callNoScamSample"]))
    print("\n## 예문")
    for k, v in r["samples"].items():
        print(f"- {k}: {v['lines']}줄" + (f", 중복 {len(v['duplicates'])}" if v["duplicates"] else ""))
    print(f"\n## 앱 기본 사전 편입 후보 {len(r['graduateCandidates'])}개 ({GRADUATE_DAYS}일 이상, 오탐·잉여 없음, 사기 예문 있음)")
    for x in r["graduateCandidates"]:
        print(f"- {x['kind']} '{x['term']}' ({x['addedAt']}~)")
    print(f"\n## 오류 {len(r['errors'])} · 경고 {len(r['warnings'])}")
    for e in r["errors"]:
        print(f"- ❌ {e}")
    for w in r["warnings"]:
        print(f"- ⚠ {w}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update-ledger", action="store_true")
    a = ap.parse_args()
    files = pending_files()
    path = a.file or files[-1]
    r, d = audit(path)
    if a.update_ledger:
        print(f"장부 갱신: {update_ledger(d, files)}건", file=sys.stderr)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print_report(r)
    sys.exit(1 if r["errors"] else 0)


if __name__ == "__main__":
    main()
