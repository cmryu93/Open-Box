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
def _rows(f):
    try:
        d = json.load(open(os.path.join(PB, "site", "data", f), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(d.get("rows"), list):
        return d["rows"]
    return [c for k in ("card", "capital", "securities") for c in (d.get(k) or [])]


def _stored_max():
    """저장 데이터의 최신 평정일 — 조회 기간 끝을 여기에 맞춰야 대조가 의미 있음(신용등급 수집이 멈춘 기간 대비)"""
    best = ""
    for f in ("contractors.json", "financials.json"):
        for r in _rows(f) or []:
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


EN = {"NH": "엔에이치", "KB": "케이비", "BNK": "비엔케이", "IBK": "아이비케이", "DB": "디비", "SK": "에스케이", "IM": "아이엠",
      "JB": "제이비", "OK": "오케이", "LS": "엘에스", "DGB": "디지비", "BC": "비씨", "DS": "디에스", "KDB": "케이디비", "BNP": "비엔피"}


def loose(s):
    s = norm(s).upper()
    for k, v in sorted(EN.items(), key=lambda x: -len(x[0])):
        s = s.replace(k, v)
    return s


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
    # 3차(2027-01-01): 채권 구분(schField) 1 회사채·2·4 단기물을 전체 기간 조회 → 저장 데이터 대조
    # (2차 결과: 1=bondGb1 회사채·전망 포함, 2·4=단기등급, 3=유동화·전단채(abs가 쓰는 목록))
    got = {}
    for fld in ("1", "2", "4"):
        rows, bad = [], 0
        if not kofia.STATS["blocked"]:
            kofia._state["fails"] = 0
        for a, b in chunks():
            try:
                rows += hot("1", a, b, field=fld)
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"  schField={fld} {a}~{b} 실패: {type(e).__name__}", flush=True)
        got[fld] = rows
        print(f"\n## schField={fld}: {len(rows)}건 (실패 구간 {bad})", flush=True)
        if not rows:
            continue
        print("신평사:", dict(collections.Counter(ag(r.get("koreanShotNm")) for r in rows)))
        print("bondGb:", dict(collections.Counter(r.get("bondGb", "") for r in rows)), "absGb:", dict(collections.Counter(r.get("absGb", "") for r in rows)))
        print("전망 값 있음:", sum(1 for r in rows if r.get("outlook")), "· 전망 분포:", dict(collections.Counter(r.get("outlook", "") for r in rows).most_common(8)))
        print("워치 값 있음:", sum(1 for r in rows if r.get("creditWatch")))
        print("회사 수:", len({norm(r.get("companyNm")) for r in rows}), "· 회사·신평사별 중복(같은 기간 여러 건):",
              sum(1 for v in collections.Counter((norm(r.get("companyNm")), ag(r.get("koreanShotNm"))) for r in rows).values() if v > 1))

    # 저장 데이터(회사별 비교공시 조회 결과) 중 기간 내 최신 평정이 Hot 목록에 있는지 — 집계만
    idx = collections.defaultdict(set)
    names = set()
    for sd, rows in got.items():
        for r in rows:
            names.add((norm(r.get("companyNm")), ag(r.get("koreanShotNm"))))
            idx[(norm(r.get("companyNm")), ag(r.get("koreanShotNm")), re.sub(r"\D", "", r.get("estimateDay") or "")[:8])].add(sd)
    print("\n## 저장 데이터 대조(기간 내 평정)")
    for f in ("contractors.json", "financials.json"):
        rows = _rows(f)
        if rows is None:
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
                        where["schField=" + ",".join(sorted(s))] += 1
                    else:
                        miss[t] += 1
                        if (nm, a) in names:
                            where["회사·신평사는 있고 평가일 다름"] += 1
        print(f"{f}: 기간 내 평정 {sum(tot.values())}건, Hot 목록 일치 {sum(hit.values())}건, 불일치 {sum(miss.values())}건")
        for t in sorted(tot):
            print(f"  {t}: {tot[t]}건 중 일치 {hit[t]}")
        print("  일치 건의 schField 분포:", dict(where))
    # 4차(2027-01-01): 불일치 원인 분류 — 회사명 출력 없이 건수만
    byag = collections.defaultdict(list)
    for fld, rows in got.items():
        for r in rows:
            byag[ag(r.get("koreanShotNm"))].append((loose(r.get("companyNm")), re.sub(r"\D", "", r.get("estimateDay") or "")[:8], fld))
    print("\n## 불일치 원인 분류")
    for f in ("contractors.json", "financials.json"):
        cls, gap = collections.Counter(), collections.Counter()
        for r in _rows(f) or []:
            nm, ln = norm(r.get("name") or r.get("corp_name")), loose(r.get("name") or r.get("corp_name"))
            for fl in ("ratings", "cp"):
                for a, v in (r.get(fl) or {}).items():
                    if not isinstance(v, dict) or not v.get("date"):
                        continue
                    d = re.sub(r"\D", "", v["date"])[:8]
                    if d < d0.strftime("%Y%m%d") or idx.get((nm, a, d)):
                        continue
                    same = [x for x in byag.get(a, []) if x[0] == ln or (len(ln) >= 3 and (ln in x[0] or x[0] in ln))]
                    if same:
                        if any(x[1] == d for x in same):
                            cls["이름 표기 차이(같은 날 평정 있음)"] += 1
                        else:
                            cls["평가일 다름"] += 1
                            dd = min(abs((dt.date(int(x[1][:4]), int(x[1][4:6]), int(x[1][6:])) - dt.date(int(d[:4]), int(d[4:6]), int(d[6:]))).days) for x in same if len(x[1]) == 8)
                            gap["3일 이내" if dd <= 3 else "30일 이내" if dd <= 30 else "30일 초과"] += 1
                    elif any(x[0] == ln or (len(ln) >= 3 and (ln in x[0] or x[0] in ln)) for o, L in byag.items() if o != a for x in L):
                        cls[f"{a}: 다른 신평사 평정만 목록에 있음"] += 1
                    else:
                        cls[f"{a}/{fl}/{v.get('kind', '')}: 목록에 회사 없음"] += 1
        print(f"{f}: {dict(cls)} · 평가일 차이: {dict(gap)}")
    vals = collections.Counter()
    for rows in got.values():
        for r in rows[:300]:
            for k in ("val1", "val2", "val3"):
                vals[(k, re.sub(r"[0-9]", "9", re.sub(r"[가-힣A-Za-z]", "가", r.get(k) or ""))[:14])] += 1
    print("val1~3 값 형식(코드 필드 여부 확인):", dict(vals.most_common(12)))
    print("\n" + kofia.summary())


if __name__ == "__main__":
    main()
