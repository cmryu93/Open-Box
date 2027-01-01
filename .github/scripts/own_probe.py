"""소유 대장 자료 시험(1회용): 리츠 투자대상·DART 부동산 양수도 공시 형식 → 데이터 저장소(비공개)에 기록, 화면에는 건수만"""
import io, json, os, re, sys, time, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
K, D = os.environ["DATA_GO_KR_KEY"].strip(), os.environ["DART_API_KEY"].strip()
R = "https://apis.data.go.kr/1613000/ReitsService/ReitsInfo"
def get(u, **q):
    for i in range(5):
        try: return urllib.request.urlopen(u + "?" + urllib.parse.urlencode(q), timeout=15).read()
        except Exception as e: err = type(e).__name__; time.sleep(1 + i)  # noqa
    return b""
def js(b):
    try: return json.loads(b.decode("utf-8", "ignore"))
    except ValueError: return {"_raw": b[:300].decode("utf-8", "ignore")}
out = {}
a = js(get(R + "/getReitsCmpnyList", serviceKey=K, pageNo=1, numOfRows=1000))
it = (((a.get("body") or a.get("response", {}).get("body") or {}).get("items") or {}).get("item")) or []
out["list_head"] = {k: v for k, v in a.items() if k != "body"}; out["list"] = it
print("리츠", len(it))
def tg(x): return x["reitsNo"], js(get(R + "/getReitsInvtTrgtList", serviceKey=K, pageNo=1, numOfRows=100, reitsNo=x["reitsNo"]))
T0 = time.time()
if it:
    with ThreadPoolExecutor(5) as ex: out["target"] = {str(n): v for n, v in ex.map(tg, it[:int(sys.argv[2])])}
print("투자대상 조회", len(out.get("target", {})), round(time.time() - T0))
L = []
for ty in ("B", "I", "J"):
    for p in range(1, 60):
        d = js(get("https://opendart.fss.or.kr/api/list.json", crtfc_key=D, bgn_de="20261001", end_de="20261231", pblntf_ty=ty, page_no=p, page_count=100))
        L += [dict(x, _ty=ty) for x in d.get("list", []) if re.search("유형자산|부동산", x["report_nm"])]
        if p >= int(d.get("total_page") or 1): break
out["dart"] = L; print("DART 부동산 공시", len(L))
docs = {}
seen = {}
for x in L:
    n = re.sub(r"\[.*?\]|\s", "", x["report_nm"])
    if seen.get(n, 0) < 2:
        seen[n] = seen.get(n, 0) + 1
        try:
            z = zipfile.ZipFile(io.BytesIO(get("https://opendart.fss.or.kr/api/document.xml", crtfc_key=D, rcept_no=x["rcept_no"])))
            b = z.read(z.namelist()[0])
            try: t = b.decode("utf-8")
            except UnicodeDecodeError: t = b.decode("cp949", "ignore")
            docs[x["rcept_no"]] = [x["report_nm"], t[:60000]]
        except Exception as e: docs[x["rcept_no"]] = [x["report_nm"], type(e).__name__]  # noqa
out["docs"] = docs; print("문서", len(docs))
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
