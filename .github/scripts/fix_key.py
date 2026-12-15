"""SSH 개인키 Secret 줄바꿈 정리 → GITHUB_ENV 의 DATA_KEY 로 전달(값은 출력하지 않음)

Secret 붙여 넣기 과정에서 Windows 줄바꿈(CRLF)이 섞이거나 줄이 한 줄로 합쳐지면 OpenSSH 가
'error in libcrypto' 로 키를 읽지 못함 → 머리·꼬리 줄을 찾아 본문을 다시 70자 단위로 줄바꿈
사용: K="<개인키>" python .github/scripts/fix_key.py
"""
import os
import re
import sys

PAT = re.compile(r"(-----BEGIN [A-Z ]+-----)\s*(.*?)\s*(-----END [A-Z ]+-----)", re.S)


def normalize(raw):
    m = PAT.search((raw or "").replace("\r", ""))
    if not m:
        return None
    body = "".join(m.group(2).split())
    lines = [body[i:i + 70] for i in range(0, len(body), 70)]
    return "\n".join([m.group(1), *lines, m.group(3)]) + "\n", lines


def diagnose(raw):
    """값을 드러내지 않는 형식 진단(공개 로그용)"""
    t = (raw or "").strip()
    if not t:
        return "Secret 이 비어 있음"
    if t.startswith(("ssh-ed25519", "ssh-rsa", "ecdsa-")):
        return "공개키(ssh-ed25519 …)가 들어 있음 — Deploy key 에 등록한 공개키가 아니라 .key 파일(개인키) 내용을 넣어야 함"
    if "BEGIN" in t or "END" in t:
        return "BEGIN/END 줄 모양이 다름(대시 개수·문구 변형) — .key 파일 내용을 그대로 복사"
    return f"BEGIN/END 줄 없음(길이 {len(t)}자) — 첫 줄 -----BEGIN … 부터 마지막 줄 … KEY----- 까지 전체를 넣어야 함"


def main():
    raw = os.environ.get("K", "")
    r = normalize(raw)
    if r is None:
        print("::error::키 형식 오류 — " + diagnose(raw))
        return 1
    key, lines = r
    for line in lines:
        print(f"::add-mask::{line}")
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as f:
        f.write(f"DATA_KEY<<KEY_EOF\n{key}KEY_EOF\n")
    print("키 정리: 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
