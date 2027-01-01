"""공장·창고 실거래가 API 점검: 응답 코드·건수·필드명·용도 종류만 출력(거래 내용 출력 없음)"""
import collections, os, re, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
U = "https://apis.data.go.kr/1613000/RTMSDataSvcInduTrade/getRTMSDataSvcInduTrade"
for code, ym in (("41273", "202611"), ("41273", "202106"), ("41271", "202106")):
    for i in range(6):
        t = time.time()
        try:
            q = urllib.parse.urlencode({"serviceKey": os.environ["DATA_GO_KR_KEY"].strip(), "LAWD_CD": code, "DEAL_YMD": ym, "pageNo": 1, "numOfRows": 1000})
            r = ET.fromstring(urllib.request.urlopen(U + "?" + q, timeout=10).read().decode("utf-8", "ignore"))
            it = list(r.iter("item"))
            print(code, ym, "코드", r.findtext(".//resultCode") or r.findtext(".//returnReasonCode"), "건수", r.findtext(".//totalCount"), f"{time.time()-t:.1f}초", "용도", dict(collections.Counter(x.findtext("buildingUse") for x in it)), "지번 형태", dict(collections.Counter(re.sub(r"\d", "9", x.findtext("jibun") or "") for x in it).most_common(4)))
            if it and ym == "202611": print("필드", [c.tag for c in it[0]])
            break
        except urllib.error.HTTPError as e:
            print(code, ym, "HTTP", e.code); break
        except Exception as e:
            print(code, ym, type(e).__name__); time.sleep(2)
