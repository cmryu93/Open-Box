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
        with urllib.request.urlopen(full, timeout=12) as r:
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


def retry(url, **q):
    for i in range(2):
        r = call(url, **q)
        if r[0] is not None:
            return r
        time.sleep(3 * (i + 1))
    return r


def codes():
    """행정구역 개편(2026 인천·화성) 지역코드 확인: 지역 이름·건수만"""
    from concurrent.futures import ThreadPoolExecutor
    try:
        socket.create_connection(("apis.data.go.kr", 443), timeout=12).close()
    except OSError as e:
        sys.exit(f"apis.data.go.kr 접속 불가(이번 러너): {type(e).__name__}")
    T0 = time.time()
    cand = [str(c) for c in list(range(28100, 28330)) + list(range(41190, 41200)) + list(range(41590, 41600))]
    found = {}
    with ThreadPoolExecutor(5) as ex:
        for ym in ("202609", "202603"):
            for c, r in zip(cand, ex.map(lambda c: retry(NRG, LAWD_CD=c, DEAL_YMD=ym, pageNo=1, numOfRows=1), cand)):
                if r[0] is None:
                    print("실패", c, ym, r[2])
                elif r[1]:
                    found.setdefault(c, {})[ym] = (r[1], r[0][0].get("sggNm"), r[0][0].get("sggCd"))
        for c, v in sorted(found.items()):
            print(c, v)
        print(f"{time.time() - T0:.0f}초")
        print("== 대장: 지역코드별 법정동(끝자리 100 단위)")
        for c in sorted(set(found) | {"28110", "28140", "28260", "41590"}):
            sub = [f"{n}00" for n in range(101, 151)]
            out = []
            for b, r in zip(sub, ex.map(lambda b: retry(TITLE, sigunguCd=c, bjdongCd=b, pageNo=1, numOfRows=1), sub)):
                if r[0]:
                    out.append(f"{b}:{(r[0][0].get('platPlc') or '').split(' ')[2:4]}:{r[1]}")
            print(f'{time.time() - T0:.0f}초', c, len(out), " ".join(out).replace("'", ""))


if __name__ == "__main__":
    if not KEY:
        sys.exit("DATA_GO_KR_KEY 없음")
    codes()
