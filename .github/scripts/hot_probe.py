"""KOFIA 최근 신용평가 목록(BISCdtRnkHot) 데이터 범위 점검(2027-01-01, 신용등급 증분 수집 전 확인)
공개 로그에는 집계(건수·분류별 분포·필드 이름)만 출력 — 회사명·종목명·등급 개별 값은 출력하지 않음
사용: python hot_probe.py <Project-Box 경로> [기간일수=35]
"""
import collections
import datetime as dt
import json
import os
import re
import sys

PB = sys.argv[1]
DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 35
sys.path.insert(0, os.path.join(PB, "collect"))
import kofia  # noqa: E402

kofia.WAITS = (0, 10)  # 점검용: 호출당 최대 2회 시도(전체 시간 제한 안에서 끝내기)

SKIP_SHOW = {"companyNm", "itemNm", "fileNm", "val10", "issueTimeDiff", "estimateDay", "companyCd", "jurirNo", "rn", "val1", "val2", "val3"}
def _stored_max():
    """저장 데이터의 최신 평정일 — 조회 기간 끝을 여기에 맞춰야 대조가 의미 있음(신용등급 수집이 멈춘 기간 대비)"""
    best = ""
    for f in ("contractors.json", "financials.json"):
        try:
            rows = json.load(open(os.path.join(PB, "site", "data", f), encoding="utf-8")).get("rows") or []
        except (OSError, ValueError):
            continue
        for r in rows if isinstance(rows, list) else []:
            for fld in ("ratings", "cp"):
                for v in (r.get(fld) or {}).values():
                    if isinstance(v, dict) and (v.get("date") or "") > best:
                        best = v["date"]
    return dt.date.fromisoformat(best) if best else None


today = min(dt.date.today(), _stored_max() or dt.date.today())
d0 = today - dt.timedelta(days=DAYS)


def hot(sch_data, a, b, field="3"):
    root = kofia.call("BISCdtRnkHotSrchSO", "select", "BISCdtRnkHotDTO",
                      f"<schField>{field}</schField><creditEstCd></creditEstCd><companyNm></companyNm><schData>{sch_data}</schData>"
                      f"<standardDt1>{a:%Y%m%d}</standardDt1><standardDt2>{b:%Y%m%d}</standardDt2>", timeout=45)
    return kofia.rows(root, "BISCdtRnkHotDTO")


def norm(s):
    return re.sub(r"\(주\)|㈜|주식회사|\s|\(|\)", "", s or "")


def ag(s):
    s = s or ""
    return "KR" if "기업" in s else "KIS" if "한국신용" in s else "NICE" if ("NICE" in s.upper() or "나이스" in s) else (s or "?")


def chunks():
    s = d0
    while s <= today:
        e = min(today, s + dt.timedelta(days=6))
        yield s, e
        s = e + dt.timedelta(days=1)


def main():
    print(f"기간 {d0} ~ {today} ({DAYS}일), 7일 단위 조회")
    got = {}
    # 0단계(2027-01-01 2차): schField(채권 구분 추정) 1~4별 최근 7일 — bondGb·등급 분포만
    for fld in ("1", "2", "4"):
        if not kofia.STATS["blocked"]:
            kofia._state["fails"] = 0
        try:
            rows = hot("1", today - dt.timedelta(days=6), today, field=fld)
        except Exception as e:  # noqa: BLE001
            print(f"schField={fld}: 조회 실패 {type(e).__name__}", flush=True)
            continue
        print(f"schField={fld}: 최근 7일 {len(rows)}건, bondGb {dict(collections.Counter(r.get('bondGb', '') for r in rows))}, "
              f"absGb {dict(collections.Counter(r.get('absGb', '') for r in rows))}, "
              f"신평사 {dict(collections.Counter(ag(r.get('koreanShotNm')) for r in rows))}", flush=True)
        if rows:
            print("  등급 분포:", dict(collections.Counter(r.get("creditEstRnkNm", "") for r in rows).most_common()))
            print("  전망 값 있음:", sum(1 for r in rows if r.get("outlook")), "· 평가일 형식:",
                  dict(collections.Counter(re.sub(r"\d", "9", r.get("estimateDay") or "") for r in rows)))
    # 1단계: 조회 구분별 최근 7일만 조회해 범위 확인 → 2단계: 행이 나온 구분만 전체 기간 조회
    first = {}
    for sd in ("1", "2", "3", "4", "5"):
        if not kofia.STATS["blocked"]:
            kofia._state["fails"] = 0
        try:
            first[sd] = hot(sd, today - dt.timedelta(days=6), today)
            print(f"schData={sd}: 최근 7일 {len(first[sd])}건", flush=True)
        except Exception as e:  # noqa: BLE001
            first[sd] = None
            print(f"schData={sd}: 최근 7일 조회 실패 {type(e).__name__}", flush=True)
    for sd in [k for k, v in first.items() if v]:
        rows, bad = [], 0
        if not kofia.STATS["blocked"]:  # 연속 실패 차단은 조회 구분마다 초기화(403·429 접근 제한이면 그대로 중단)
            kofia._state["fails"] = 0
        for a, b in chunks():
            try:
                rows += hot(sd, a, b)
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"  schData={sd} {a}~{b} 실패: {type(e).__name__}")
        got[sd] = rows
        print(f"\n## schData={sd}: {len(rows)}건 (실패 구간 {bad})")
        if not rows:
            continue
        keys = collections.Counter(k for r in rows for k in r)
        print("필드:", ", ".join(f"{k}({v})" for k, v in keys.most_common()))
        print("신평사:", dict(collections.Counter(ag(r.get("koreanShotNm")) for r in rows)))
        for k in keys:
            if k in SKIP_SHOW:
                continue
            c = collections.Counter(r.get(k, "") for r in rows)
            if len(c) <= 15:
                print(f"  {k}: {dict(c.most_common())}")
            else:
                print(f"  {k}: 값 {len(c)}종(생략), 빈 값 {c.get('', 0)}건")
        print("  등급 분포(schField=3):", dict(collections.Counter(r.get("creditEstRnkNm", "") for r in rows).most_common()))
        print("  평가일 형식:", dict(collections.Counter(re.sub(r"\d", "9", r.get("estimateDay") or "") for r in rows)))
        by = collections.Counter((ag(r.get("koreanShotNm")), r.get("absGb", ""), r.get("estimateGbNm", "")) for r in rows)
        print("신평사×absGb×평가구분:", {"/".join(k): v for k, v in by.most_common(30)})

    # 저장 데이터(회사별 비교공시 조회 결과) 중 기간 내 최신 평정이 Hot 목록에 있는지 — 집계만
    idx = collections.defaultdict(set)
    for sd, rows in got.items():
        for r in rows:
            idx[(norm(r.get("companyNm")), ag(r.get("koreanShotNm")), re.sub(r"\D", "", r.get("estimateDay") or "")[:8])].add(sd)
    print("\n## 저장 데이터 대조(기간 내 평정)")
    for f in ("contractors.json", "financials.json"):
        p = os.path.join(PB, "site", "data", f)
        try:
            rows = json.load(open(p, encoding="utf-8")).get("rows") or []
        except (OSError, ValueError):
            print(f, "읽기 실패")
            continue
        tot, hit, miss, where = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
        for r in rows if isinstance(rows, list) else []:
            nm = norm(r.get("name") or r.get("corp_name"))
            for fld in ("ratings", "cp"):
                for a, v in (r.get(fld) or {}).items():
                    if not isinstance(v, dict) or not v.get("date"):
                        continue
                    d = re.sub(r"\D", "", v["date"])[:8]
                    if d < d0.strftime("%Y%m%d"):
                        continue
                    t = f"{a}/{v.get('type') or fld}/{v.get('kind', '')}"
                    tot[t] += 1
                    s = idx.get((nm, a, d))
                    if s:
                        hit[t] += 1
                        where["schData=" + ",".join(sorted(s))] += 1
                    else:
                        miss[t] += 1
        print(f"{f}: 기간 내 평정 {sum(tot.values())}건, Hot 목록 일치 {sum(hit.values())}건, 불일치 {sum(miss.values())}건")
        for t in sorted(tot):
            print(f"  {t}: {tot[t]}건 중 일치 {hit[t]}")
        print("  일치 건의 schData 분포:", dict(where))
    print("\n" + kofia.summary())


if __name__ == "__main__":
    main()
