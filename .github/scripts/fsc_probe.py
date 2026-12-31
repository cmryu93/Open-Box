"""금융위원회 채권 API 점검(2026-12-31): 응답 코드·건수·필드 이름만 출력(값 미출력)
오퍼레이션 이름이 문서에 명확하지 않아 후보를 차례로 시도하고 성공한 이름을 알려줌
사용: DATA_GO_KR_KEY=... python fsc_probe.py
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
D = (dt.date.today() - dt.timedelta(days=7)).strftime("%Y%m%d")
APIS = [
    ("채권기본정보", "https://apis.data.go.kr/1160100/GetBondIssuInfoService_V2",
     ["getBondBasiInfoV2", "getBondBasiInfo", "getBondIssuInfo"], {"crno": "1146710001456"}),
    ("채권시세정보", "https://apis.data.go.kr/1160100/GetBondSecuritiesInfoService_V3",
     ["getBondPriceInfoV3", "getBondPriceInfo"], {"basDt": D}),
]


def call(base, op, extra):
    q = {"serviceKey": KEY, "pageNo": "1", "numOfRows": "1", "resultType": "json", **extra}
    url = f"{base}/{op}?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            raw = r.read().decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}"
    try:
        js = json.loads(raw)
    except ValueError:
        return None, "JSON 아님(" + ("인증키 오류 의심" if "SERVICE_KEY" in raw or "KEY" in raw.upper() else f"{len(raw)}자") + ")"
    return js, None


def main():
    if not KEY:
        print("DATA_GO_KR_KEY: 미등록(선택 항목 — 금융위 채권 API 사용 시 등록)")
        return 0
    bad = 0
    for name, base, ops, extra in APIS:
        done = False
        for op in ops:
            js, err = call(base, op, extra)
            if err:
                print(f"{name} {op}: {err}")
                continue
            h = js.get("response", {}).get("header", {})
            b = js.get("response", {}).get("body", {})
            code = h.get("resultCode")
            if code != "00":
                print(f"{name} {op}: resultCode {code} {h.get('resultMsg', '')[:40]}")
                continue
            items = (b.get("items") or {}).get("item") or []
            first = items[0] if isinstance(items, list) and items else (items if isinstance(items, dict) else {})
            print(f"{name}: 정상 — 오퍼레이션 {op}, 전체 {b.get('totalCount')}건, 필드 {', '.join(first.keys())}")
            done = True
            break
        if not done:
            print(f"::error::{name}: 호출 실패 — 키 승인 상태 또는 오퍼레이션 이름 확인 필요")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
