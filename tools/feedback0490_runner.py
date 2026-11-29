"""DEV-115 / v0.51.0 review P1-3 infrastructure for the live acceptance driver.

Owns three things the driver used to do unsafely in-line:

* **Run-scoped evidence.** Every invocation gets a `run_id`; evidence lives in
  `<out>/runs/<run_id>/` and a `run.json` records the final statuses and exit
  code. Two consecutive runs therefore never overwrite each other, and
  `--resume-from <run_id>` points a continuation at exactly one earlier run.
* **Session isolation.** Only Creo processes that can be attributed to this run
  (marker in the command line or a PID registered by the run) are terminated.
  If ownership cannot be confirmed the run ends as `BLOCKED` instead of using
  a blanket `taskkill /IM`. `config.pro` is snapshotted (bytes + SHA256) before
  a callback bootstrap is written and restored afterwards, including on the
  exception path.
* **Stand-in fault injection.** `StandInClient` and `FakeProcessOps` let the
  driver reproduce PASS / assertion FAIL / exception / BLOCKED / foreign
  session in a temporary directory without a Creo session or Toolkit job.

The CLI of ``tools.test_feedback0490_live`` uses ``--stand-in`` to drive these
doubles; the real phases use the same `RunContext` and `run_phases()` aggregation.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

CREO_IMAGES = ("xtop.exe", "nmsd.exe")
# Non-zero for every terminal state that is not PASS. ERROR outranks BLOCKED
# outranks FAIL so "later success cannot mask an earlier failure" holds for
# --phase all without needing any priority bookkeeping between phases.
EXIT_CODES = {"PASS": 0, "FAIL": 1, "ERROR": 2, "BLOCKED": 3}


class SessionBlocked(RuntimeError):
    """Ownership of a Creo session or a shared file could not be confirmed."""


def new_run_id() -> str:
    return (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def exit_code_for(statuses: list[str]) -> int:
    """Return 0 only when every requested phase finished as PASS."""
    if not statuses:
        return EXIT_CODES["BLOCKED"]
    if all(status == "PASS" for status in statuses):
        return 0
    for label in ("ERROR", "BLOCKED", "FAIL"):
        if label in statuses:
            return EXIT_CODES[label]
    return EXIT_CODES["FAIL"]


class ProcessOps:
    """Real Windows process view. Nothing is killed unless ownership is proven."""

    def list(self) -> list[dict]:
        script = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.Name -in @('xtop.exe','nmsd.exe') } | "
            "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
        )
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if completed.returncode != 0:
            raise SessionBlocked(
                f"could not enumerate Creo processes: {(completed.stderr or '').strip()[:200]}"
            )
        raw = json.loads(completed.stdout or "[]")
        if isinstance(raw, dict):
            raw = [raw]
        return [
            {
                "pid": int(item["ProcessId"]),
                "image": str(item.get("Name") or ""),
                "command_line": str(item.get("CommandLine") or ""),
            }
            for item in raw
        ]

    def kill(self, pid: int) -> dict:
        completed = subprocess.run(
            ["taskkill", "/F", "/PID", str(pid)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        return {
            "pid": pid,
            "returncode": completed.returncode,
            "output": (completed.stdout or completed.stderr or "").strip()[:300],
        }


class FakeProcessOps:
    """Stand-in process table; records every list/kill instead of touching the host."""

    def __init__(self, entries: list[dict] | None = None) -> None:
        self.entries: list[dict] = list(entries or [])
        self.killed: list[int] = []
        self.list_calls = 0

    def list(self) -> list[dict]:
        self.list_calls += 1
        return [dict(entry) for entry in self.entries]

    def kill(self, pid: int) -> dict:
        self.killed.append(pid)
        return {"pid": pid, "returncode": 0, "output": "stand-in kill"}


class StandInClient:
    """Minimal async MCP client double; never opens a Creo session."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def call_tool(self, tool: str, inputs: dict):
        self.calls.append({"tool": tool, "input": inputs})
        return SimpleNamespace(
            is_error=False,
            structured_content={"ok": True, "tool": tool, "stand_in": True},
            content=[],
        )


class SessionIsolation:
    """Ownership-checked Creo process handling and reversible config bootstrap."""

    def __init__(
        self,
        run_id: str,
        config_dir: Path,
        *,
        process_ops=None,
    ) -> None:
        self.run_id = run_id
        self.marker = f"MECHDOG_RUN_{run_id}"
        self.config_dir = Path(config_dir)
        self.config_path = self.config_dir / "config.pro"
        self._protk_path = self.config_dir / "blend_callback_test_protk.dat"
        self.process_ops = process_ops or ProcessOps()
        self.operations: list[dict] = []
        self.registered_pids: set[int] = set()
        self._config_before: bytes | None = None
        self._config_sha256_before: str | None = None
        self._protk_before: bytes | None = None
        self._active = False
        self.last_restore: dict | None = None

    # -- config.pro -------------------------------------------------------
    def _snapshot_files(self) -> None:
        self._config_before = (
            self.config_path.read_bytes() if self.config_path.is_file() else None
        )
        self._config_sha256_before = (
            sha256_bytes(self._config_before) if self._config_before is not None else None
        )
        self._protk_before = (
            self._protk_path.read_bytes() if self._protk_path.is_file() else None
        )
        self.operations.append(
            {
                "op": "snapshot_files",
                "config_pro": str(self.config_path),
                "config_existed": self._config_before is not None,
                "config_sha256_before": self._config_sha256_before,
            }
        )

    def write_bootstrap(self, protk_text: str) -> dict:
        if not self._active:
            self._snapshot_files()
            self._active = True
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self._protk_path.write_text(protk_text, encoding="utf-8")
        self.config_path.write_text(
            f"! {self.marker}\nprotkdat {self._protk_path}\n", encoding="utf-8"
        )
        config_sha = sha256_bytes(self.config_path.read_bytes())
        protk_sha = sha256_bytes(self._protk_path.read_bytes())
        self.operations.append(
            {
                "op": "write_bootstrap",
                "config_sha256": config_sha,
                "protk_sha256": protk_sha,
                "marker": self.marker,
            }
        )
        return {
            "config_pro": str(self.config_path),
            "protk_dat": str(self._protk_path),
            "config_sha256": config_sha,
            "protk_sha256": protk_sha,
            "marker": self.marker,
        }

    def restore(self) -> dict:
        """Restore the shared session files to their exact pre-run bytes.

        Idempotent: a run that never wrote a bootstrap leaves the host alone.
        """
        if not self._active:
            # A phase may already have restored in its own `finally`. Report
            # that verified restore instead of a bare "skipped" marker.
            if self.last_restore is not None:
                return {**self.last_restore, "skipped": True}
            return {"skipped": True, "config_sha256_unchanged": True}
        for path, before in (
            (self.config_path, self._config_before),
            (self._protk_path, self._protk_before),
        ):
            if before is None:
                if path.is_file():
                    path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(before)
        after = (
            sha256_bytes(self.config_path.read_bytes())
            if self.config_path.is_file()
            else None
        )
        unchanged = after == self._config_sha256_before
        entry = {
            "op": "restore",
            "config_sha256_before": self._config_sha256_before,
            "config_sha256_after": after,
            "config_sha256_unchanged": unchanged,
        }
        self.operations.append(entry)
        self.last_restore = entry
        self._active = False
        if not unchanged:
            raise SessionBlocked(
                "config.pro could not be restored to its pre-run bytes; "
                "refusing to continue with a modified shared session file"
            )
        return entry

    # -- processes --------------------------------------------------------
    def guard_and_kill(self) -> dict:
        try:
            processes = self.process_ops.list()
        except SessionBlocked:
            raise
        except Exception as exc:  # enumeration failure => cannot confirm ownership
            raise SessionBlocked(f"could not enumerate Creo processes: {exc}") from exc
        creo = [
            item
            for item in processes
            if str(item.get("image", "")).lower() in CREO_IMAGES
        ]
        owned = {
            int(item["pid"])
            for item in creo
            if self.marker in str(item.get("command_line", ""))
            or int(item["pid"]) in self.registered_pids
        }
        foreign = [
            int(item["pid"]) for item in creo if int(item["pid"]) not in owned
        ]
        self.operations.append(
            {
                "op": "guard",
                "creo_processes": len(creo),
                "owned_pids": sorted(owned),
                "foreign_pids": foreign,
            }
        )
        if foreign:
            raise SessionBlocked(
                f"{len(foreign)} Creo process(es) cannot be attributed to run "
                f"{self.run_id}: {foreign}; ending as BLOCKED without killing anything"
            )
        for pid in sorted(owned):
            self.operations.append({"op": "kill", **self.process_ops.kill(pid)})
        return {
            "owned_pids": sorted(owned),
            "foreign_pids": [],
            "operations": list(self.operations),
        }


class RunContext:
    """Run-scoped evidence directory, resume pointer and session isolation."""

    def __init__(
        self,
        out_dir: Path,
        *,
        run_id: str | None = None,
        resume_from: str | None = None,
        config_dir: Path | None = None,
        process_ops=None,
        stand_in: bool = False,
    ) -> None:
        self.out_dir = Path(out_dir)
        self.run_id = run_id or new_run_id()
        self.resume_from = resume_from
        self.stand_in = stand_in
        self.dir = self.out_dir / "runs" / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.statuses: dict[str, str] = {}
        self.session = SessionIsolation(
            self.run_id,
            config_dir or (self.out_dir / "creo_session"),
            process_ops=process_ops,
        )
        self.restore_result: dict | None = None

    def path(self, phase: str) -> Path:
        return self.dir / f"{phase}.json"

    def _latest_run_id(self) -> str | None:
        pointer = self.out_dir / "runs" / "latest.json"
        if not pointer.is_file():
            return None
        try:
            return json.loads(pointer.read_text(encoding="utf-8")).get("run_id")
        except (OSError, ValueError):
            return None

    def previous_path(self, phase: str) -> Path:
        source = self.resume_from or self._latest_run_id()
        if source:
            return self.out_dir / "runs" / source / f"{phase}.json"
        # Legacy evidence written before DEV-115 stays readable.
        return self.out_dir / f"{phase}.json"

    def write_summary(self, exit_code: int) -> dict:
        payload = {
            "run_id": self.run_id,
            "resume_from": self.resume_from,
            "previous_run": self.resume_from or self._latest_run_id(),
            "phases": dict(self.statuses),
            "statuses": list(self.statuses.values()),
            "exit_code": exit_code,
            "evidence_dir": str(self.dir),
            "stand_in": self.stand_in,
            "restore": self.restore_result,
            "session_operations": list(self.session.operations),
            "finished_at": utc_now(),
        }
        (self.dir / "run.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (self.out_dir / "runs").mkdir(parents=True, exist_ok=True)
        (self.out_dir / "runs" / "latest.json").write_text(
            json.dumps(
                {"run_id": self.run_id, "run": str(self.dir), "exit_code": exit_code},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return payload
