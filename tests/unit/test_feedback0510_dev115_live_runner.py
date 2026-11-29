"""DEV-115 / v0.51.0 review P1-3 regression for the live acceptance driver.

Baseline behaviour: `main_async()` always returned 0; an exception printed
`FAIL` and wrote a fixed `phase_x.json`; two runs overwrote each other;
`kill_creo()` killed every xtop.exe/nmsd.exe on the machine; and a pre-existing
`config.pro` was overwritten then deleted.

These tests drive the command-line entry point with stand-in doubles in a
temporary directory, capture the real exit code and read the final run JSON.
No Creo session, Toolkit job or network access is involved.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import feedback0490_runner as runner  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class StandInRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dev115_standin_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "creo_session" / "config.pro"
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text("# pre-existing user config.pro\n", encoding="utf-8")
        self.config_sha = sha256(self.config)
        self.run_ids: list[str] = []

    def run_cli(self, scenario: str, *, resume_from: str | None = None):
        args = [
            sys.executable,
            "-m",
            "tools.test_feedback0490_live",
            "--stand-in",
            scenario,
            "--evidence-dir",
            str(self.root),
        ]
        if resume_from:
            args += ["--resume-from", resume_from]
        completed = subprocess.run(
            args,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        lines = [line for line in completed.stdout.splitlines() if line.startswith("{")]
        final = json.loads(lines[-1]) if lines else {}
        run_id = final.get("run_id")
        if run_id and run_id not in self.run_ids:
            self.run_ids.append(run_id)
        run_json = (
            json.loads((self.root / "runs" / run_id / "run.json").read_text(encoding="utf-8"))
            if run_id
            else {}
        )
        return completed.returncode, final, run_json

    def phase(self, run_id: str, name: str) -> dict:
        return json.loads(
            (self.root / "runs" / run_id / f"{name}.json").read_text(encoding="utf-8")
        )

    def test_all_pass_exits_zero_and_writes_final_json(self):
        code, final, run_json = self.run_cli("pass")
        self.assertEqual(code, 0)
        self.assertEqual(final["statuses"], ["PASS"])
        self.assertEqual(run_json["exit_code"], 0)
        self.assertEqual(run_json["phases"], {"stand_in_pass": "PASS"})
        self.assertTrue((self.root / "runs" / final["run_id"] / "run.json").is_file())
        self.assertEqual(sha256(self.config), self.config_sha)

    def test_assertion_failure_exits_nonzero(self):
        code, final, run_json = self.run_cli("fail")
        self.assertNotEqual(code, 0)
        self.assertEqual(code, 1)
        self.assertEqual(final["statuses"], ["FAIL"])
        phase = self.phase(final["run_id"], "stand_in_fail")
        self.assertFalse(
            next(item["ok"] for item in phase["checks"] if item["check"] == "stand_in_assertion")
        )
        self.assertEqual(sha256(self.config), self.config_sha)

    def test_exception_is_nonzero_and_keeps_calls_jobs_checks_and_reason(self):
        code, final, run_json = self.run_cli("error")
        self.assertNotEqual(code, 0)
        self.assertEqual(code, 2)
        self.assertEqual(final["statuses"], ["ERROR"])
        phase = self.phase(final["run_id"], "stand_in_error")
        self.assertEqual(phase["status"], "ERROR")
        self.assertEqual(len(phase["calls"]), 1)
        self.assertEqual(len(phase["jobs"]), 1)
        self.assertEqual(phase["jobs"][0]["job_id"], "s" * 32)
        self.assertTrue(phase["checks"], "assertions collected before the fault must survive")
        self.assertIn("stand-in injected exception", phase["failure"])
        self.assertEqual(phase["failure_type"], "RuntimeError")
        # The exception path must also leave an existing config.pro untouched.
        self.assertEqual(sha256(self.config), self.config_sha)
        ops = [entry["op"] for entry in run_json["session_operations"]]
        self.assertIn("restore", ops)

    def test_blocked_exits_nonzero(self):
        code, final, _ = self.run_cli("blocked")
        self.assertNotEqual(code, 0)
        self.assertEqual(code, 3)
        self.assertEqual(final["statuses"], ["BLOCKED"])
        phase = self.phase(final["run_id"], "stand_in_blocked")
        self.assertEqual(phase["status"], "BLOCKED")
        self.assertEqual(phase["blocked_reason"], "stand-in forced BLOCKED")
        self.assertEqual(len(phase["calls"]), 1)
        self.assertEqual(len(phase["jobs"]), 1)

    def test_later_pass_cannot_mask_an_earlier_failure(self):
        code, final, run_json = self.run_cli("mixed")
        self.assertNotEqual(code, 0)
        self.assertEqual(code, 1)
        self.assertEqual(final["statuses"], ["FAIL", "PASS"])
        self.assertEqual(
            run_json["phases"], {"stand_in_first": "FAIL", "stand_in_second": "PASS"}
        )
        self.assertTrue((self.root / "runs" / final["run_id"] / "stand_in_first.json").is_file())
        self.assertTrue((self.root / "runs" / final["run_id"] / "stand_in_second.json").is_file())

    def test_foreign_creo_session_ends_blocked_without_killing_it(self):
        code, final, run_json = self.run_cli("foreign")
        self.assertNotEqual(code, 0)
        self.assertEqual(code, 3)
        self.assertEqual(final["statuses"], ["BLOCKED"])
        phase = self.phase(final["run_id"], "stand_in_foreign")
        self.assertIn("cannot be attributed", phase["blocked_reason"])
        ops = run_json["session_operations"]
        kills = [entry for entry in ops if entry["op"] == "kill"]
        guards = [entry for entry in ops if entry["op"] == "guard"]
        self.assertEqual(kills, [], "no process may be killed when ownership is unproven")
        self.assertEqual(guards[0]["foreign_pids"], [9101])
        self.assertEqual(guards[0]["owned_pids"], [9001])
        self.assertEqual(sha256(self.config), self.config_sha)

    def test_two_consecutive_runs_keep_both_evidence_sets(self):
        code1, first, _ = self.run_cli("pass")
        code2, second, _ = self.run_cli("pass")
        self.assertEqual((code1, code2), (0, 0))
        self.assertNotEqual(first["run_id"], second["run_id"])
        self.assertEqual(len(self.run_ids), 2)
        for run_id in self.run_ids:
            self.assertTrue((self.root / "runs" / run_id / "run.json").is_file())
            self.assertTrue((self.root / "runs" / run_id / "stand_in_pass.json").is_file())

    def test_resume_references_exactly_the_named_previous_run(self):
        _, first, _ = self.run_cli("pass")
        previous = first["run_id"]
        _, second, run_json = self.run_cli("pass", resume_from=previous)
        self.assertEqual(run_json["resume_from"], previous)
        self.assertEqual(run_json["previous_run"], previous)
        ctx = runner.RunContext(
            self.root,
            resume_from=previous,
            config_dir=self.root / "creo_session",
            process_ops=runner.FakeProcessOps(),
        )
        self.assertEqual(
            ctx.previous_path("stand_in_pass"),
            self.root / "runs" / previous / "stand_in_pass.json",
        )
        self.assertTrue(ctx.previous_path("stand_in_pass").is_file())

    def test_evidence_fingerprints_the_actually_tested_modules(self):
        _, final, _ = self.run_cli("pass")
        phase = self.phase(final["run_id"], "stand_in_pass")
        fingerprints = phase["source"]["fingerprints"]
        for relative in (
            "src/creo_mechdog/bridge.py",
            "src/creo_mechdog/model_queries.py",
            "src/creo_mechdog/capability_pages.py",
            "tools/feedback0490_runner.py",
            "tools/test_feedback0490_live.py",
        ):
            with self.subTest(module=relative):
                self.assertIn(relative, fingerprints)
                self.assertEqual(len(fingerprints[relative]), 64)


class ExitCodePolicyTests(unittest.TestCase):
    def test_only_all_pass_is_zero(self):
        self.assertEqual(runner.exit_code_for(["PASS", "PASS"]), 0)
        for statuses in (["PASS", "FAIL"], ["FAIL", "PASS"], ["ERROR"], ["BLOCKED"], []):
            with self.subTest(statuses=statuses):
                self.assertNotEqual(runner.exit_code_for(statuses), 0)

    def test_severity_priority(self):
        self.assertEqual(runner.exit_code_for(["FAIL", "BLOCKED"]), 3)
        self.assertEqual(runner.exit_code_for(["FAIL", "ERROR"]), 2)
        self.assertEqual(runner.exit_code_for(["FAIL", "PASS"]), 1)


if __name__ == "__main__":
    unittest.main()
