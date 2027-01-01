"""금리 8종 ECOS 매핑 검증(2027-01-01, Project-Box PR #59 병합 전 확인)
- ECOS 817Y002 통계항목 목록에서 config ecos_name 과 맞는 항목(코드·이름·주기·단위·기간) 출력(공개 메타데이터)
- 같은 기준일 ECOS 값과 Project-Box 에 쌓인 KOFIA 최종호가 오후 값(store/kofia_hist.json) 비교 — 집계만 출력
- ECOS 최신 기준일과 점검 시각(KST) 기록 → 여러 시각 실행으로 반영 시각 추정
사용: ECOS_API_KEY=... python ecos_check.py <Project-Box 경로> [비교일수=400]
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

PB = sys.argv[1]
DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 400
KEY = os.environ.get("ECOS_API_KEY", "").strip()
KST = dt.timezone(dt.timedelta(hours=9))
now = dt.datetime.now(KST)


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def nrm(s):
    return re.sub(r"[\s(),·]", "", s or "")


def main():
    if not KEY:
        print("::error::ECOS_API_KEY 없음")
        return 1
    cfg = json.load(open(os.path.join(PB, "config", "rates.json"), encoding="utf-8"))
    hist = json.load(open(os.path.join(PB, "store", "kofia_hist.json"), encoding="utf-8"))["rows"]
    try:
        items = get(f"https://ecos.bok.or.kr/api/StatisticItemList/{KEY}/json/kr/1/500/817Y002")["StatisticItemList"]["row"]
    except Exception as e:  # noqa: BLE001
        print("::error::ECOS 항목 목록 조회 실패", type(e).__name__)
        return 1
    daily = [r for r in items if r.get("CYCLE") == "D"]
    print(f"점검 시각 {now:%Y-%m-%d %H:%M} KST · 817Y002 일별 항목 {len(daily)}개")
    print("| 항목 | KOFIA 이름 | ECOS 이름(코드) | 일치 방식 | 단위 | ECOS 기간 | 비교일수 | 완전 일치 | 0.5bp 이내 | 최대 차이(bp) | 평균 차이(bp) | 한쪽만 있는 날(ECOS/KOFIA) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    end = now.date()
    start = end - dt.timedelta(days=DAYS)
    for s in cfg["series"]:
        if not s.get("kofia"):
            continue
        want = nrm(s.get("ecos_name"))
        exact = [r for r in daily if nrm(r.get("ITEM_NAME")) == want]
        part = [r for r in daily if want and want in nrm(r.get("ITEM_NAME"))]
        hit, how = (exact[0], "정확") if exact else ((part[0], "부분(유일)") if len(part) == 1 else (None, f"없음·후보 {len(part)}"))
        if not hit:
            print(f"| {s['key']} | {s['kofia']} | — | {how} | | | | | | | | |")
            continue
        code = hit["ITEM_CODE"]
        try:
            rows = get(f"https://ecos.bok.or.kr/api/StatisticSearch/{KEY}/json/kr/1/100000/817Y002/D/{start:%Y%m%d}/{end:%Y%m%d}/{code}")
            rows = rows.get("StatisticSearch", {}).get("row", [])
        except Exception as e:  # noqa: BLE001
            print(f"| {s['key']} | {s['kofia']} | {hit['ITEM_NAME']}({code}) | {how} | 조회 실패 {type(e).__name__} | | | | | | | |")
            continue
        e = {r["TIME"]: float(r["DATA_VALUE"]) for r in rows if r.get("DATA_VALUE") not in (None, "", "-")}
        k = {d: v for d, v in hist.get(re.sub(r"\s+", "", s["kofia"]), {}).items() if start.strftime("%Y%m%d") <= d <= end.strftime("%Y%m%d")}
        both = sorted(set(e) & set(k))
        diffs = [round((k[d] - e[d]) * 100, 3) for d in both]
        ex = sum(1 for x in diffs if abs(x) < 0.05)
        half = sum(1 for x in diffs if abs(x) < 0.5)
        mx = max((abs(x) for x in diffs), default=None)
        mean = round(sum(diffs) / len(diffs), 3) if diffs else None
        last = max(e) if e else "-"
        print(f"| {s['key']} | {s['kofia']} | {hit['ITEM_NAME']}({code}) | {how} | {hit.get('UNIT_NAME', '')} | "
              f"{hit.get('START_TIME', '')}~{hit.get('END_TIME', '')} (최신 {last}) | {len(both)} | {ex} | {half} | {mx} | {mean} | "
              f"{len(set(e) - set(k))}/{len(set(k) - set(e))} |")
    names = sorted({r.get("ITEM_NAME", "") for r in daily})
    print("\n817Y002 일별 항목 이름 전체:", " / ".join(names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
