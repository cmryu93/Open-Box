"""키 줄바꿈 정리: 정상·CRLF·한 줄 붙여 넣기 모두 같은 키로 복원"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github", "scripts"))
import fix_key as F  # noqa: E402

# 시험용 가짜 본문(실제 키 아님)
BODY = "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZWQyNTUxOQAAACBBQUFBQUFBQUFBQUFBQUFBQUFB"
KEY = "-----BEGIN OPENSSH PRIVATE KEY-----\n" + "\n".join(BODY[i:i + 70] for i in range(0, len(BODY), 70)) + "\n-----END OPENSSH PRIVATE KEY-----\n"


class FixKey(unittest.TestCase):
    def test_variants_restore_same_key(self):
        for raw in (KEY, KEY.replace("\n", "\r\n"), KEY.replace("\n", " "), "  " + KEY.strip() + "  ", KEY.rstrip("\n")):
            self.assertEqual(F.normalize(raw)[0], KEY)

    def test_missing_header_rejected(self):
        self.assertIsNone(F.normalize(BODY))
        self.assertIsNone(F.normalize(""))


class Diagnose(unittest.TestCase):
    def test_messages(self):
        self.assertIn("비어", F.diagnose(""))
        self.assertIn("공개키", F.diagnose("ssh-ed25519 AAAAC3Nz open-box-data-read"))
        self.assertIn("BEGIN/END 줄 없음", F.diagnose(BODY))
        self.assertNotIn(BODY[:20], F.diagnose(BODY))  # 값 미노출
