"""오피스 탭 공공 API 연결 시험(2027-01-01): 응답 코드·건수·필드 이름·지번 가림 형태만 출력(거래 내용·키 미출력)
사용: DATA_GO_KR_KEY=... python office_probe.py
"""
import collections
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
B = "https://apis.data.go.kr/1613000"
NRG = f"{B}/RTMSDataSvcNrgTrade/getRTMSDataSvcNrgTrade"
TITLE = f"{B}/BldRgstHubService/getBrTitleInfo"
PERMIT = f"{B}/ArchPmsHubService/getApBasisOulnInfo"
M2 = 6611.57  # 2,000평


def call(url, **q):
    full = url + "?" + urllib.parse.urlencode({"serviceKey": KEY, **q})
    t = time.time()
    try:
        with urllib.request.urlopen(full, timeout=40) as r:
            raw = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return None, None, f"HTTP {e.code}", time.time() - t
    except Exception as e:  # noqa: BLE001
        return None, None, f"{type(e).__name__} {getattr(e, 'reason', '')}"[:80], time.time() - t
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return None, None, f"XML 아님({len(raw)}자)", time.time() - t
    code = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or "?"
    items = [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]
    return items, int(root.findtext(".//totalCount") or 0), f"코드 {code}", time.time() - t


def num(s):
    try:
        return float((s or "").replace(",", ""))
    except ValueError:
        return 0.0


def shape(s):
    return re.sub(r"\d", "9", s or "(빈 값)")


def main():
    if not KEY:
        print("::error::DATA_GO_KR_KEY 없음")
        return 1
    bad = 0
    print("== 연결(서버별 TCP 접속, 키 미사용)")
    alive = False
    for host in ("apis.data.go.kr", "www.data.go.kr", "opendart.fss.or.kr", "ecos.bok.or.kr"):
        for i in range(2):
            t = time.time()
            try:
                socket.create_connection((host, 443), timeout=12).close()
                print(f"{host}: 접속 {time.time() - t:.1f}초")
                alive = alive or host == "apis.data.go.kr"
                break
            except OSError as e:
                print(f"{host}: {type(e).__name__} {time.time() - t:.0f}초")
    if not alive:
        print("::error::apis.data.go.kr 접속 불가(이번 러너)")
        return 1
    print("== 상업업무용 매매 실거래가")
    allrows = []
    for lawd, ym in (("11680", "202611"), ("11140", "202609"), ("41135", "202606"), ("28185", "202603"), ("11680", "201603")):
        items, total, msg, sec = call(NRG, LAWD_CD=lawd, DEAL_YMD=ym, pageNo=1, numOfRows=1000)
        print(f"{lawd} {ym}: {msg}, 전체 {total}, 받은 {len(items or [])}건, {sec:.1f}초")
        bad += items is None
        allrows += items or []
    if allrows:
        print("필드:", ", ".join(sorted({k for x in allrows for k in x})))
        for f in ("buildingType", "buildingUse", "shareDealingType", "slerGbn", "buyerGbn", "dealingGbn", "cdealType"):
            print(f"  {f}:", dict(collections.Counter(x.get(f, "(없음)") for x in allrows).most_common(12)))
        for bt in {x.get("buildingType", "") for x in allrows}:
            print(f"  지번 형태[{bt}]:", dict(collections.Counter(shape(x.get("jibun")) if "*" not in x.get("jibun", "") else re.sub(r"\d", "9", x["jibun"]) for x in allrows if x.get("buildingType", "") == bt).most_common(6)))
        print("  연면적 2,000평 이상:", sum(num(x.get("buildingAr")) >= M2 for x in allrows), "건")
    print("== 건축물대장 표제부")
    for name, q in (("역삼동 전체, 100건", dict(sigunguCd="11680", bjdongCd="10100", numOfRows=100)),
                    ("역삼동 전체, 1000건", dict(sigunguCd="11680", bjdongCd="10100", numOfRows=1000)),
                    ("서현동 전체, 100건", dict(sigunguCd="41135", bjdongCd="10500", numOfRows=100))):
        items, total, msg, sec = call(TITLE, pageNo=1, **q)
        print(f"{name}: {msg}, 전체 {total}, 받은 {len(items or [])}건, {sec:.1f}초")
        bad += items is None
        if items and q["numOfRows"] == 100:
            print("필드:", ", ".join(items[0]))
            print("  주용도:", dict(collections.Counter(x.get("mainPurpsCdNm", "") for x in items).most_common(6)), "대장종류:", dict(collections.Counter(x.get("regstrKindCdNm", "") for x in items)))
    print("== 건축인허가 기본개요")
    items, total, msg, sec = call(PERMIT, sigunguCd="11680", bjdongCd="10100", numOfRows=10, pageNo=1)
    print(f"역삼동: {msg}, 전체 {total}, {sec:.1f}초")
    if items:
        print("필드:", ", ".join(items[0]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
