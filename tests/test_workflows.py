"""워크플로 정적 점검(네트워크·데이터 저장소 불필요): 시간 제한, 공개 저장소 노출 경로, 액션 고정"""
import glob
import sys
import os
import re
import unittest

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WF = sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")))


def load(name):
    return yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", name), encoding="utf-8"))


def on(wf):
    return wf.get("on", wf.get(True))


class Collect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wf = load("collect.yml")
        cls.job = cls.wf["jobs"]["collect"]
        cls.steps = cls.job["steps"]

    def step(self, prefix):
        return next(s for s in self.steps if (s.get("name") or "").startswith(prefix))

    def test_every_step_has_timeout(self):
        for s in self.steps:
            self.assertIn("timeout-minutes", s, s.get("name") or s.get("uses"))

    def test_total_covers_step_sum_plus_margin(self):
        regular = sum(s["timeout-minutes"] for s in self.steps if s.get("id") != "abs_full")
        total = self.job["timeout-minutes"]
        sched = int(re.search(r"\|\|\s*(\d+)", total).group(1))
        self.assertIn("175", total)
        self.assertGreaterEqual(sched, regular + 10)

    def test_always_steps_fit_cancel_window(self):
        al = [s for s in self.steps if s.get("if") == "always()"]
        self.assertEqual([s["name"] for s in al], ["결과 기록·데이터 저장소 커밋", "실패 알림"])
        self.assertLessEqual(sum(s["timeout-minutes"] for s in al), 5)
        self.assertIn("--record", al[0]["run"])

    def test_collect_steps_continue_on_error_and_log_to_file(self):
        for sid in ("rates", "markets", "mp", "dart", "co_disclosures", "co_deposits", "cost", "news", "abs", "abs_full", "office", "office_deals"):
            s = next(s for s in self.steps if s.get("id") == sid)
            self.assertTrue(s.get("continue-on-error"), sid)
            for line in s["run"].splitlines():
                if line.strip().startswith("python"):
                    self.assertRegex(line, r'> "\$LOG/[a-z_]+\.log" 2>&1$', sid)  # 스크립트 출력은 비공개 저장소로

    def test_write_key_only_in_environment(self):
        self.assertEqual(self.job["environment"], "data-write")
        self.assertEqual(self.wf["concurrency"], {"group": "collect", "cancel-in-progress": False})
        self.assertEqual(self.wf["permissions"], {"contents": "read", "issues": "write"})

    def test_cron_matches_plan_table(self):
        crons = [c["cron"] for c in on(self.wf)["schedule"]]
        self.assertEqual(crons, ["10 23 * * 0-4", "30 22 * * 5,6", "50 2 * * 1-5", "20 3 * * 1-5",
                                 "20 7 * * 1-5", "35 9 * * 1-5", "0 1 1,16 * *"])


class AllWorkflows(unittest.TestCase):
    def test_no_exposure_paths(self):
        for p in WF:
            text = open(p, encoding="utf-8").read()
            wf = yaml.safe_load(text)
            name = os.path.basename(p)
            self.assertIn("permissions", wf, name)
            self.assertNotIn("pull_request_target", on(wf) or {}, name)
            self.assertNotIn("upload-artifact", text, name)
            self.assertNotIn("actions/cache", text, name)
            if name not in ("cancel-check.yml", "probe.yml"):  # 실행 요약은 공개 — 실측 표(데이터 값 없음)만 허용
                self.assertNotIn("GITHUB_STEP_SUMMARY", text, name)

    def test_actions_pinned_by_sha(self):
        for p in WF:
            for m in re.finditer(r"uses:\s*(\S+)", open(p, encoding="utf-8").read()):
                self.assertRegex(m.group(1), r"@[0-9a-f]{40}$", os.path.basename(p))

    def test_write_key_never_outside_environment(self):
        for p in WF:
            wf = yaml.safe_load(open(p, encoding="utf-8"))
            for jn, job in wf["jobs"].items():
                if "DATA_WRITE_KEY" in yaml.safe_dump(job):
                    self.assertEqual(job.get("environment"), "data-write", f"{os.path.basename(p)}:{jn}")


if __name__ == "__main__":
    unittest.main()


class Split(unittest.TestCase):
    def test_dd_modes_separate_and_recorded(self):
        wf = load("collect.yml")
        steps = wf["jobs"]["collect"]["steps"]
        plan = next(s for s in steps if s.get("id") == "plan")["run"]
        self.assertIn("for m in fin ratings sec;", plan)
        self.assertIn("for m in deposits disclosures;", plan)
        rec = next(s for s in steps if (s.get("name") or "").startswith("결과 기록"))["run"]
        self.assertIn("co_disclosures=${{ steps.co_disclosures.outcome }}", rec)
        self.assertIn("co_deposits=${{ steps.co_deposits.outcome }}", rec)


class Weekly(unittest.TestCase):
    def test_weekly_uses_read_key_only(self):
        text = open(os.path.join(ROOT, ".github", "workflows", "weekly-check.yml"), encoding="utf-8").read()
        self.assertIn("DATA_READ_KEY", text)
        self.assertNotIn("DATA_WRITE_KEY", text)
        wf = yaml.safe_load(text)
        self.assertEqual(wf["permissions"], {"contents": "read", "issues": "write"})

    def test_issue_decision(self):
        sys.path.insert(0, os.path.join(ROOT, ".github", "scripts"))
        import weekly_issue as W
        self.assertEqual(W.decide(True, []), ("create", None))
        self.assertEqual(W.decide(True, [5]), ("comment", 5))
        self.assertEqual(W.decide(False, [5]), ("close", 5))
        self.assertEqual(W.decide(False, []), (None, None))
