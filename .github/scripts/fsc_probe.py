"""금융위원회 채권 API 점검(2026-12-31, 2027-01-01 발행정보·시세 주소 확정): 응답 코드·건수·필드 이름만 출력(값 미출력)
오퍼레이션 이름이 문서에 명확하지 않아 후보를 차례로 시도하고 성공한 이름을 알려줌
사용: DATA_GO_KR_KEY=... python fsc_probe.py
"""
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
DAYS = [d.strftime("%Y%m%d") for d in (dt.date.today() - dt.timedelta(days=i) for i in range(2, 12)) if d.weekday() < 5][:5]
D = DAYS[0]
B = "https://apis.data.go.kr/1160100"
APIS = [  # (이름, [서비스 주소 후보], [오퍼레이션 후보], 파라미터) — 금융위 V2 계열 예: /service/GetStocIssuInfoService_V2/getStocIssuInfo_V2
    ("채권기본정보", [f"{B}/service/GetBondIssuInfoService_V2", f"{B}/GetBondIssuInfoService_V2"],
     ["getBondBasiInfo_V2", "getBondBasiInfoV2", "getBondBasiInfo"], {"crno": "1146710001456"}),
    ("채권시세정보(참고)", [f"{B}/GetBondSecuritiesInfoService_V3"], ["getBondPriceInfo_V3"], {"basDt": "*"}),
    ("채권발행정보-발행자별(참고)", [f"{B}/GetBondTradInfoService_V2"], ["getIssuIssuItemStat_V2"], {"crno": "1146710001456"}),
    ("채권발행정보-종류별(참고)", [f"{B}/GetBondTradInfoService_V2"], ["getKindIssuMatuStat_V2"], {"basDt": "*"}),
    ("채권발행정보-원리금(참고)", [f"{B}/GetBondTradInfoService_V2"], ["getBondPrinAndInte_V2"], {"piamPayDt": "*"}),
    ("소매채권수익률(등급·만기별, 참고)", [f"{B}/service/GetBondInfoService", f"{B}/GetBondInfoService"], ["getBondSecurityBenefitRate"], {"basDt": D}),
]


def call(base, op, extra):
    if "*" in extra.values():
        js = err = None
        for d in DAYS:
            js, err = call(base, op, {k: (d if v == "*" else v) for k, v in extra.items()})
            if js and int((js.get("response", {}).get("body", {}) or {}).get("totalCount") or 0) > 0:
                print(f"  (조회일 {d})")
                break
        return js, err
    js, err = _call(base, op, extra)
    if err == "RemoteDisconnected":
        js, err = _call(base, op, extra)
    return js, err


def _call(base, op, extra):
    q = {"serviceKey": KEY, "pageNo": "1", "numOfRows": "1", "resultType": "json", **extra}
    url = f"{base}/{op}?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            raw = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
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
    for name, bases, ops, extra in APIS:
        done = False
        for base, op in [(b_, o) for b_ in bases for o in ops]:
            if done:
                break
            js, err = call(base, op, extra)
            short = base.replace(B, "") + "/" + op
            if err:
                print(f"{name} {short}: {err}")
                continue
            h = js.get("response", {}).get("header", {})
            b = js.get("response", {}).get("body", {})
            code = h.get("resultCode")
            if code != "00":
                print(f"{name} {short}: resultCode {code} {h.get('resultMsg', '')[:40]}")
                continue
            items = (b.get("items") or {}).get("item") or []
            first = items[0] if isinstance(items, list) and items else (items if isinstance(items, dict) else {})
            print(f"{name}: 정상 — 주소 {short}, 전체 {b.get('totalCount')}건, 필드 {', '.join(first.keys())}")
            done = True
        if not done and name.endswith("참고)"):
            print(f"{name}: 확인 안 됨(활용신청 안 한 API면 정상)")
        elif not done:
            print(f"::error::{name}: 호출 실패 — 키 승인 상태 또는 오퍼레이션 이름 확인 필요")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
