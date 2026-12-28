"""주간 갱신 점검 결과를 이 저장소 Issue 1건으로 유지(2026-12-28)
- 지연 있음: 열린 점검 Issue 가 있으면 댓글로 새 결과, 없으면 새로 생성(→ GitHub 메일·앱 알림)
- 지연 없음: 열린 점검 Issue 가 있으면 '정상 복구' 댓글 후 닫음
사용: GITHUB_TOKEN·GITHUB_REPOSITORY 환경변수, python weekly_issue.py <late:0|1> <본문 파일>
"""
import json
import os
import sys
import urllib.request

TITLE = "[주간 점검] 데이터 갱신 지연"


def api(method, path, data=None):
    req = urllib.request.Request(
        "https://api.github.com/repos/" + os.environ["GITHUB_REPOSITORY"] + path,
        data=json.dumps(data).encode() if data is not None else None, method=method,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"null")


def decide(late, open_numbers):
    """순수 함수: ('create'|'comment'|'close'|None, 번호)"""
    if late:
        return ("comment", open_numbers[0]) if open_numbers else ("create", None)
    return ("close", open_numbers[0]) if open_numbers else (None, None)


def main():
    late, body = sys.argv[1] == "1", open(sys.argv[2], encoding="utf-8").read()
    nums = [i["number"] for i in api("GET", "/issues?state=open&per_page=100") or []
            if "pull_request" not in i and i["title"] == TITLE]
    act, num = decide(late, nums)
    if act == "create":
        api("POST", "/issues", {"title": TITLE, "body": body})
    elif act == "comment":
        api("POST", f"/issues/{num}/comments", {"body": body})
    elif act == "close":
        api("POST", f"/issues/{num}/comments", {"body": "모든 항목 정상 갱신 — 점검 Issue 를 닫습니다.\n\n" + body})
        api("PATCH", f"/issues/{num}", {"state": "closed"})
    print("점검 결과:", "지연 있음" if late else "정상", "/ Issue:", act or "변경 없음")


if __name__ == "__main__":
    main()
