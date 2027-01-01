"""오피스 매각 기사 검색어 시험(1회용): 검색어별 최근 30일 구글 뉴스 결과를 데이터 저장소(비공개)에 기록. 화면에는 건수만"""
import json, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
Q = [f"{a} {b}" for a in ("오피스", "빌딩", "타워", "센터", "사옥") for b in ("매각", "매도", "매수", "인수", "우선협상대상자", "MOU", "매각주관사", "입찰")]
Q += ["오피스 매각 자문사", "프라임오피스 매각", "오피스 거래 평당", "빌딩 평당 매각", "세일앤리스백", "매각 후 재임차 사옥", "자산운용 오피스 매각", "리츠 오피스 매각", "오피스 매물", "오피스 새 주인",
      "(오피스 OR 빌딩 OR 타워 OR 센터 OR 사옥) (매각 OR 우선협상대상자 OR 매각주관사 OR 입찰)"]
G = ["센터플레이스", "콘코디언", "휴젤빌딩", "남경센타", "남경센터", "이레빌딩", "타임스퀘어 오피스", "대동 서울사무소", "센터필드 매각", "D타워 효제", "디큐브시티 매각", "위워크타워", "퍼시픽타워 매각", "하나증권빌딩 매각"]
out = {}
for kind, qs in (("q", Q), ("gold", G)):
    for q in qs:
        u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:30d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
        for i in range(3):
            try:
                root = ET.fromstring(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()); break
            except Exception as e:  # noqa: BLE001
                root = None; time.sleep(3)
        it = [] if root is None else [[x.findtext("title"), x.findtext("source"), x.findtext("pubDate"), (x.findtext("description") or "")[:0]] for x in root.iter("item")]
        out.setdefault(kind, {})[q] = it
        time.sleep(1)
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print({k: (len(v), sum(map(len, v.values()))) for k, v in out.items()}, "실패", sum(not x for x in out["q"].values()))
