#!/usr/bin/env python3
# Copyright 2026 Agent Skill Forge Contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Verification suite for ``horizon_mcp.py`` and cross-process ledger access."""

from __future__ import annotations

import concurrent.futures
import contextlib
import io
import json
import os
import queue
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import IO, Any, Iterator

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import horizon  # noqa: E402
import horizon_mcp  # noqa: E402

LIVE_REPLY_TIMEOUT_S = 60.0
CLI_WORKER_TIMEOUT_S = 120


@contextlib.contextmanager
def _env(**overrides: str | None) -> Iterator[None]:
    """Set (or unset, with ``None``) environment variables for the block, then restore them."""
    saved = {key: os.environ.get(key) for key in overrides}
    try:
        for key, value in overrides.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _readline_with_deadline(stream: IO[bytes], timeout_s: float = LIVE_REPLY_TIMEOUT_S) -> bytes:
    """Read one line from a child's stdout, failing instead of hanging if it never comes."""
    lines: queue.Queue[bytes] = queue.Queue(maxsize=1)
    threading.Thread(target=lambda: lines.put(stream.readline()), daemon=True).start()
    try:
        return lines.get(timeout=timeout_s)
    except queue.Empty:
        raise AssertionError(f"MCP server sent no reply within {timeout_s}s") from None


def _split_content_length_frames(raw: bytes) -> list[Any]:
    frames: list[Any] = []
    while raw:
        header, rest = raw.split(b"\r\n\r\n", 1)
        length = int(header.split(b":", 1)[1].strip())
        frames.append(json.loads(rest[:length].decode("utf-8")))
        raw = rest[length:]
    return frames


def _no_change_verdict(item_id: str) -> dict[str, Any]:
    return {
        "schema_version": "1",
        "evaluated_at": "2026-11-15T18:00:00Z",
        "summary": "Nothing triggered.",
        "triggered_count": 0,
        "not_inspected": [],
        "decisions": [
            {
                "item_id": item_id,
                "decision": "no_change",
                "summary": "No change.",
                "evidence_citations": ["probes[0]"],
            }
        ],
    }


def _sample_record(slug: str, title: str, forecast_text: str) -> dict[str, Any]:
    return {
        "id": slug,
        "title": title,
        "category": "macos-sdk",
        "window": "2027-Q2..2027-Q3",
        "baseline_measurement": "Baseline observed today.",
        "forecast": forecast_text,
        "playbook": "Open a branch and update the adapter.",
        "probes": [
            {
                "kind": "cli_help",
                "binary": "python3",
                "expect_tokens": ["--version"],
            }
        ],
        "targets": [
            {
                "kind": "repo_branch_pr",
                "repo": "ksprashu/agent-skill-forge",
                "path": "skills/horizon/SKILL.md",
            }
        ],
    }


def _record_via_cli_worker(args: tuple[str, str, str]) -> int:
    ledger_dir_str, slug, title = args
    payload = _sample_record(slug, title, f"Forecast for {slug}")
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "horizon.py"),
            "record",
            "--ledger-dir",
            ledger_dir_str,
            "--input",
            "-",
        ],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
        timeout=CLI_WORKER_TIMEOUT_S,
    )
    return proc.returncode


class TestHorizonMcpAndPermissions(unittest.TestCase):
    """Tests T1-T6 for MCP server parity, security confinement, and concurrent writes."""

    def test_t3_tool_definitions_derive_from_horizon_constants(self) -> None:
        defs = {t["name"]: t for t in horizon_mcp.build_tool_definitions()}
        expected_names = {
            "horizon_doctor",
            "horizon_list",
            "horizon_record",
            "horizon_collect_evidence",
            "horizon_validate_verdict",
            "horizon_backup_target",
            "horizon_record_action",
            "horizon_render_index",
        }
        self.assertEqual(set(defs.keys()), expected_names)
        self.assertEqual(
            defs["horizon_list"]["inputSchema"]["properties"]["status"]["enum"],
            ["all", *horizon.VALID_STATUSES],
        )
        self.assertEqual(
            defs["horizon_record_action"]["inputSchema"]["properties"]["status"]["enum"],
            list(horizon.ACTION_TRANSITION_STATUSES),
        )

    def test_t1_differentiation_and_lifecycle_via_mcp_dispatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dir_a = Path(tmp) / "ledger_a"
            dir_b = Path(tmp) / "ledger_b"

            err_a, res_a = horizon_mcp.dispatch_tool(
                dir_a,
                "horizon_record",
                _sample_record("alpha-mcp-item", "Alpha MCP Forecast", "Alpha drops in Q2"),
            )
            err_b, res_b = horizon_mcp.dispatch_tool(
                dir_b,
                "horizon_record",
                _sample_record("beta-mcp-item", "Beta MCP Forecast", "Beta drops in Q3"),
            )
            self.assertFalse(err_a, res_a)
            self.assertFalse(err_b, res_b)
            self.assertNotEqual(res_a["id"], res_b["id"])

            idx_a = (dir_a / "INDEX.md").read_text(encoding="utf-8")
            idx_b = (dir_b / "INDEX.md").read_text(encoding="utf-8")
            self.assertNotEqual(idx_a, idx_b)
            self.assertIn("Alpha MCP Forecast", idx_a)
            self.assertNotIn("Beta MCP Forecast", idx_a)

            # Collect evidence & validate inline verdict object without scratch files.
            err_ev, ev = horizon_mcp.dispatch_tool(dir_a, "horizon_collect_evidence", {})
            self.assertFalse(err_ev, ev)
            self.assertEqual(ev["items_evaluated"], 1)

            verdict = {
                "schema_version": "1",
                "evaluated_at": "2026-11-15T18:00:00Z",
                "summary": "Verified unchanged via MCP.",
                "triggered_count": 0,
                "not_inspected": ev["not_inspected"],
                "decisions": [
                    {
                        "item_id": "alpha-mcp-item",
                        "decision": "no_change",
                        "summary": "CLI tokens match.",
                        "evidence_citations": ["probes[0].available=True"],
                    }
                ],
            }
            err_val, val_res = horizon_mcp.dispatch_tool(
                dir_a,
                "horizon_validate_verdict",
                {
                    "verdict": verdict,
                    "evidence": ev,
                    "save_out": str(dir_a / "runs" / "latest-verdict.json"),
                },
            )
            self.assertFalse(err_val, val_res)
            self.assertTrue(val_res["valid"])
            self.assertTrue((dir_a / "runs" / "latest-verdict.json").is_file())

    def test_t4_negative_security_confinement_and_l3_gate_rejections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            escape_request = ledger_dir / ".." / "escape.json"
            outside_file = root / "escape.json"

            horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_record",
                _sample_record("neg-check-item", "Negative Check", "Forecast body"),
            )

            # 1. Confine collect_evidence 'out' against writing outside ledger_dir / system temp:
            #    Create a directory outside system temp if possible, or test '..' traversal rejection.
            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_collect_evidence",
                {"out": str(escape_request)},
            )
            self.assertTrue(is_err)
            self.assertIn("traversal", payload["message"])
            # The postcondition checks the very file the request named.
            self.assertEqual(os.path.normpath(escape_request), str(outside_file))
            self.assertFalse(outside_file.exists())

            # 2. Bad verdict (contradictory triggered_count) MUST return isError=True.
            bad_verdict = {
                "schema_version": "1",
                "evaluated_at": "2026-11-15T18:00:00Z",
                "summary": "Contradictory verdict.",
                "triggered_count": 5,
                "not_inspected": [],
                "decisions": [
                    {
                        "item_id": "neg-check-item",
                        "decision": "no_change",
                        "summary": "No change.",
                        "evidence_citations": ["probes[0]"],
                    }
                ],
            }
            is_err_v, val_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_validate_verdict", {"verdict": bad_verdict}
            )
            self.assertTrue(is_err_v)
            self.assertFalse(val_payload["valid"])

            # 3. Unprovenanced pr_opened transition MUST fail closed (isError=True).
            is_err_act, act_payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_record_action",
                {"id": "neg-check-item", "status": "pr_opened"},
            )
            self.assertTrue(is_err_act)
            self.assertIn("requires a valid --pr-url", act_payload["message"])

    def test_conditional_chmod_skips_redundant_call_but_fixes_loose_perms(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX permission check")
        with tempfile.TemporaryDirectory() as tmp:
            # chmod bumps st_ctime even when the mode is unchanged, so an untouched
            # ctime proves no chmod ran. Confirm the filesystem's ctime resolution
            # can show that before relying on it.
            probe_dir = Path(tmp) / "ctime_probe"
            probe_dir.mkdir(mode=0o700)
            before_probe = probe_dir.stat().st_ctime_ns
            time.sleep(0.05)
            os.chmod(probe_dir, 0o700)
            if probe_dir.stat().st_ctime_ns == before_probe:
                self.skipTest("filesystem ctime too coarse to observe a redundant chmod")

            secure_dir = Path(tmp) / "already_secure"
            secure_dir.mkdir(mode=0o700)
            os.chmod(secure_dir, 0o700)
            before = secure_dir.stat().st_ctime_ns
            time.sleep(0.05)
            horizon.ensure_secure_dir(secure_dir)
            self.assertEqual(secure_dir.stat().st_ctime_ns, before)
            self.assertEqual(stat.S_IMODE(secure_dir.stat().st_mode), 0o700)

            loose_dir = Path(tmp) / "loose_dir"
            loose_dir.mkdir(mode=0o755)
            os.chmod(loose_dir, 0o755)
            horizon.ensure_secure_dir(loose_dir)
            self.assertEqual(stat.S_IMODE(loose_dir.stat().st_mode), 0o700)

    def test_caller_allow_roots_cannot_escape_operator_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            secret_dir = root / "secrets"
            secret_dir.mkdir()
            secret = secret_dir / "id_rsa"
            secret.write_text("PRIVATE KEY MATERIAL\n", encoding="utf-8")
            saved_env = os.environ.pop("FORGE_HORIZONS_ALLOW_ROOTS", None)
            try:
                is_err, payload = horizon_mcp.dispatch_tool(
                    ledger_dir,
                    "horizon_backup_target",
                    {"target": str(secret), "allow_roots": [str(secret_dir)]},
                )
                self.assertTrue(is_err, payload)
                self.assertIn("outside the roots this server trusts", payload["message"])
                self.assertFalse((ledger_dir / "backups").exists())

                is_err_ev, ev_payload = horizon_mcp.dispatch_tool(
                    ledger_dir, "horizon_collect_evidence", {"allow_roots": ["/"]}
                )
                self.assertTrue(is_err_ev, ev_payload)
                self.assertIn("outside the roots this server trusts", ev_payload["message"])

                # The operator, not the caller, can widen the trusted set.
                os.environ["FORGE_HORIZONS_ALLOW_ROOTS"] = str(secret_dir)
                ok_err, ok_payload = horizon_mcp.dispatch_tool(
                    ledger_dir,
                    "horizon_backup_target",
                    {"target": str(secret), "allow_roots": [str(secret_dir)]},
                )
                self.assertFalse(ok_err, ok_payload)
                self.assertEqual(
                    Path(ok_payload["backup_path"]).read_text(encoding="utf-8"), "PRIVATE KEY MATERIAL\n"
                )
            finally:
                if saved_env is None:
                    os.environ.pop("FORGE_HORIZONS_ALLOW_ROOTS", None)
                else:
                    os.environ["FORGE_HORIZONS_ALLOW_ROOTS"] = saved_env

    def test_repo_root_must_be_a_git_work_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"repo_root": "/"}
            )
            self.assertTrue(is_err, payload)
            self.assertIn("git work tree", payload["message"])

            # An empty .git directory is not a repository to git.
            fake = root / "fake"
            (fake / ".git").mkdir(parents=True)
            is_err_fake, fake_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"repo_root": str(fake)}
            )
            self.assertTrue(is_err_fake, fake_payload)
            self.assertIn("git work tree", fake_payload["message"])

            if shutil.which("git") is None:
                self.skipTest("git not installed")
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=30)
            (repo / "sub").mkdir()
            is_err_sub, sub_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"repo_root": str(repo / "sub")}
            )
            self.assertTrue(is_err_sub, sub_payload)
            self.assertIn("git work tree", sub_payload["message"])

            ok_err, ok_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"repo_root": str(repo)}
            )
            self.assertFalse(ok_err, ok_payload)
            self.assertEqual(ok_payload["items_evaluated"], 0)

    def test_scratch_writes_cannot_replace_ledger_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"
            horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_record",
                _sample_record("guarded-item", "Guarded Item", "Forecast body"),
            )
            ledger_before = (ledger_dir / "ledger.jsonl").read_bytes()
            index_before = (ledger_dir / "INDEX.md").read_bytes()
            (ledger_dir / "backups").mkdir(exist_ok=True)

            for target in (
                ledger_dir / "ledger.jsonl",
                ledger_dir / "INDEX.md",
                ledger_dir / ".ledger.lock",
                ledger_dir / "backups" / "planted.json",
                ledger_dir,
            ):
                is_err, payload = horizon_mcp.dispatch_tool(
                    ledger_dir, "horizon_collect_evidence", {"out": str(target)}
                )
                self.assertTrue(is_err, (target, payload))
                self.assertIn("protected ledger artifact", payload["message"])

            verdict = {
                "schema_version": "1",
                "evaluated_at": "2026-11-15T18:00:00Z",
                "summary": "Nothing triggered.",
                "triggered_count": 0,
                "not_inspected": [],
                "decisions": [
                    {
                        "item_id": "guarded-item",
                        "decision": "no_change",
                        "summary": "No change.",
                        "evidence_citations": ["probes[0]"],
                    }
                ],
            }
            is_err_v, v_payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_validate_verdict",
                {"verdict": verdict, "save_out": str(ledger_dir / "ledger.jsonl")},
            )
            self.assertTrue(is_err_v, v_payload)
            self.assertIn("protected ledger artifact", v_payload["message"])

            self.assertEqual((ledger_dir / "ledger.jsonl").read_bytes(), ledger_before)
            self.assertEqual((ledger_dir / "INDEX.md").read_bytes(), index_before)
            self.assertFalse((ledger_dir / "backups" / "planted.json").exists())
            self.assertEqual(len(horizon.load_ledger(ledger_dir / "ledger.jsonl")), 1)

    def test_malformed_arguments_return_tool_errors_and_server_survives_null(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"
            for bad_timeout in (True, None, "30", [5], 0, 121):
                is_err, payload = horizon_mcp.dispatch_tool(
                    ledger_dir, "horizon_collect_evidence", {"timeout": bad_timeout}
                )
                self.assertTrue(is_err, (bad_timeout, payload))
                self.assertIn("timeout", payload["message"])

            is_err_note, note_payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_record_action",
                {"id": "some-item", "status": "landed", "note": 123},
            )
            self.assertTrue(is_err_note, note_payload)
            self.assertEqual(note_payload["message"], "note must be a string.")

            # A JSON null payload is a bad request, not EOF: the server must answer it
            # and keep serving the ping that follows.
            ping = {"jsonrpc": "2.0", "id": 7, "method": "ping"}
            bad_call = {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "horizon_record_action", "arguments": {"id": "x-item", "status": "landed", "pr_url": 5}},
            }
            in_bytes = ("null\n" + json.dumps(bad_call) + "\n" + json.dumps(ping) + "\n").encode("utf-8")
            out_buf = io.BytesIO()
            rc = horizon_mcp.serve_stdio(ledger_dir, instream=io.BytesIO(in_bytes), outstream=out_buf)
            self.assertEqual(rc, 0)
            replies = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
            self.assertEqual(len(replies), 3)
            self.assertEqual(replies[0]["error"]["code"], -32600)
            self.assertTrue(replies[1]["result"]["isError"])
            self.assertEqual(replies[2], {"jsonrpc": "2.0", "id": 7, "result": {}})

    def test_stdio_framing_both_newline_and_content_length(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"

            # 1. Newline-delimited JSON-RPC (MCP 2024-11-05 / 2025-03-26 standard)
            req_init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}
            notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            req_doc = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "horizon_doctor", "arguments": {}}}
            in_bytes = (
                json.dumps(req_init) + "\n" + json.dumps(notif) + "\n" + json.dumps(req_doc) + "\n"
            ).encode("utf-8")
            out_buf = io.BytesIO()
            rc = horizon_mcp.serve_stdio(ledger_dir, instream=io.BytesIO(in_bytes), outstream=out_buf)
            self.assertEqual(rc, 0)
            lines = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0]["result"]["protocolVersion"], "2025-03-26")
            doc_payload = json.loads(lines[1]["result"]["content"][0]["text"])
            self.assertEqual(doc_payload["status"], "ok")

            # 2. Content-Length framed JSON-RPC
            body = json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/list", "params": {}}).encode("utf-8")
            cl_in = io.BytesIO(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
            cl_out = io.BytesIO()
            self.assertEqual(horizon_mcp.serve_stdio(ledger_dir, instream=cl_in, outstream=cl_out), 0)
            raw_reply = cl_out.getvalue()
            self.assertTrue(raw_reply.startswith(b"Content-Length: "))
            _, reply_body = raw_reply.split(b"\r\n\r\n", 1)
            parsed_reply = json.loads(reply_body.decode("utf-8"))
            self.assertEqual(parsed_reply["id"], 99)
            self.assertEqual(len(parsed_reply["result"]["tools"]), 8)

    def test_record_schema_requires_a_baseline_under_either_spelling(self) -> None:
        defs = {t["name"]: t for t in horizon_mcp.build_tool_definitions()}
        self.assertEqual(
            defs["horizon_record"]["inputSchema"]["anyOf"],
            [{"required": ["baseline_measurement"]}, {"required": ["baseline"]}],
        )
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"
            no_baseline = _sample_record("no-baseline-item", "No Baseline", "Forecast body")
            del no_baseline["baseline_measurement"]
            is_err, payload = horizon_mcp.dispatch_tool(ledger_dir, "horizon_record", no_baseline)
            self.assertTrue(is_err, payload)
            self.assertIn("baseline_measurement", payload["message"])

            alias = {**no_baseline, "baseline": "Alias baseline."}
            ok_err, ok_payload = horizon_mcp.dispatch_tool(ledger_dir, "horizon_record", alias)
            self.assertFalse(ok_err, ok_payload)
            saved = horizon.load_ledger(ledger_dir / "ledger.jsonl")
            self.assertEqual(saved[0]["baseline_measurement"], "Alias baseline.")

    def test_scratch_guard_follows_relocated_backups_and_keeps_run_archives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            ledger_dir.mkdir()
            relocated = root / "relocated_backups"
            relocated.mkdir()
            snapshot = relocated / "20261115_abc_settings.json"
            snapshot.write_text("ORIGINAL SNAPSHOT\n", encoding="utf-8")
            (ledger_dir / "backups").symlink_to(relocated, target_is_directory=True)

            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"out": str(snapshot)}
            )
            self.assertTrue(is_err, payload)
            self.assertIn("protected ledger artifact", payload["message"])
            self.assertEqual(snapshot.read_text(encoding="utf-8"), "ORIGINAL SNAPSHOT\n")

            first_err, first = horizon_mcp.dispatch_tool(ledger_dir, "horizon_collect_evidence", {})
            self.assertFalse(first_err, first)
            archive = Path(first["run_file"])
            archived_bytes = archive.read_bytes()
            is_err_run, run_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"out": str(archive)}
            )
            self.assertTrue(is_err_run, run_payload)
            self.assertIn("protected ledger artifact", run_payload["message"])
            self.assertEqual(archive.read_bytes(), archived_bytes)

            fresh = ledger_dir / "runs" / "fresh-export.json"
            ok_err, ok_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"out": str(fresh)}
            )
            self.assertFalse(ok_err, ok_payload)
            self.assertEqual(json.loads(fresh.read_text(encoding="utf-8"))["items_evaluated"], 0)

    def test_scratch_exports_leave_a_shared_parent_mode_alone(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX permission check")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_record", _sample_record("shared-item", "Shared", "Forecast body")
            )
            shared = root / "shared"
            shared.mkdir()
            os.chmod(shared, 0o755)

            out = shared / "evidence.json"
            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"out": str(out)}
            )
            self.assertFalse(is_err, payload)
            saved = shared / "verdict.json"
            is_err_v, v_payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_validate_verdict",
                {"verdict": _no_change_verdict("shared-item"), "save_out": str(saved)},
            )
            self.assertFalse(is_err_v, v_payload)

            self.assertEqual(stat.S_IMODE(shared.stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
            self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["triggered_count"], 0)

    def test_allow_roots_default_to_operator_roots_and_really_narrow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            narrow = home / ".gemini" / "narrow"
            narrow.mkdir(parents=True)
            sibling = home / ".gemini" / "sibling" / "settings.json"
            sibling.parent.mkdir(parents=True)
            sibling.write_text("SIBLING\n", encoding="utf-8")
            extra = root / "operator_extra" / "conf.json"
            extra.parent.mkdir()
            extra.write_text("EXTRA\n", encoding="utf-8")
            ledger_dir = root / "horizons"

            with _env(HOME=str(home), USERPROFILE=str(home), FORGE_HORIZONS_ALLOW_ROOTS=str(extra.parent)):
                # No allow_roots: the operator's extra root applies without the caller repeating it.
                ok_err, ok_payload = horizon_mcp.dispatch_tool(
                    ledger_dir, "horizon_backup_target", {"target": str(extra)}
                )
                self.assertFalse(ok_err, ok_payload)
                self.assertEqual(Path(ok_payload["backup_path"]).read_text(encoding="utf-8"), "EXTRA\n")

                # A narrower list must not quietly re-add the rest of ~/.gemini.
                is_err, payload = horizon_mcp.dispatch_tool(
                    ledger_dir,
                    "horizon_backup_target",
                    {"target": str(sibling), "allow_roots": [str(narrow)]},
                )
                self.assertTrue(is_err, payload)
                self.assertIn("escapes allowed root", payload["message"])

                wide_err, wide_payload = horizon_mcp.dispatch_tool(
                    ledger_dir, "horizon_backup_target", {"target": str(sibling)}
                )
                self.assertFalse(wide_err, wide_payload)
                self.assertEqual(wide_payload["target_path"], str(sibling.resolve()))

    def test_record_rejects_global_config_targets_outside_trusted_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            (home / ".gemini").mkdir(parents=True)
            ledger_dir = root / "horizons"
            outside = _sample_record("outside-target", "Outside Target", "Forecast body")
            outside["targets"] = [{"kind": "global_config", "path": str(root / "etc" / "passwd")}]
            inside = _sample_record("inside-target", "Inside Target", "Forecast body")
            inside["targets"] = [{"kind": "global_config", "path": "~/.gemini/not-yet/settings.json"}]

            with _env(HOME=str(home), FORGE_HORIZONS_ALLOW_ROOTS=None):
                is_err, payload = horizon_mcp.dispatch_tool(ledger_dir, "horizon_record", outside)
                self.assertTrue(is_err, payload)
                self.assertIn("outside the roots this server trusts", payload["message"])
                self.assertFalse((ledger_dir / "ledger.jsonl").exists())

                ok_err, ok_payload = horizon_mcp.dispatch_tool(ledger_dir, "horizon_record", inside)
                self.assertFalse(ok_err, ok_payload)
                self.assertEqual(
                    [it["id"] for it in horizon.load_ledger(ledger_dir / "ledger.jsonl")], ["inside-target"]
                )

    def test_evidence_and_verdict_files_must_hold_json_objects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_record", _sample_record("object-item", "Object", "Forecast body")
            )
            null_evidence = root / "null_evidence.json"
            null_evidence.write_text("null\n", encoding="utf-8")
            list_verdict = root / "list_verdict.json"
            list_verdict.write_text("[]\n", encoding="utf-8")

            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir,
                "horizon_validate_verdict",
                {"verdict": _no_change_verdict("object-item"), "evidence": str(null_evidence)},
            )
            self.assertTrue(is_err, payload)
            self.assertEqual(payload["message"], "evidence file must contain a JSON object, got NoneType.")

            is_err_v, v_payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_validate_verdict", {"verdict": str(list_verdict)}
            )
            self.assertTrue(is_err_v, v_payload)
            self.assertEqual(v_payload["message"], "verdict file must contain a JSON object, got list.")

    def test_boolean_flags_reject_non_booleans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"
            for tool, key in (
                ("horizon_collect_evidence", "reconcile_prs"),
                ("horizon_render_index", "check"),
            ):
                for bad in ("false", 0, None):
                    is_err, payload = horizon_mcp.dispatch_tool(ledger_dir, tool, {key: bad})
                    self.assertTrue(is_err, (tool, bad, payload))
                    self.assertEqual(payload["message"], f"{key} must be a JSON boolean.")
            self.assertFalse((ledger_dir / "runs").exists())

    def test_io_errors_return_tool_errors_and_skip_the_run_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger_dir = root / "horizons"
            horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_record", _sample_record("io-item", "IO", "Forecast body")
            )
            blocker = root / "blocker"
            blocker.write_text("not a directory\n", encoding="utf-8")

            is_err, payload = horizon_mcp.dispatch_tool(
                ledger_dir, "horizon_collect_evidence", {"out": str(blocker / "evidence.json")}
            )
            self.assertTrue(is_err, payload)
            self.assertIn("is not a writable directory", payload["message"])
            self.assertFalse((ledger_dir / "runs").exists())

            call = {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "horizon_validate_verdict",
                    "arguments": {
                        "verdict": _no_change_verdict("io-item"),
                        "save_out": str(blocker / "verdict.json"),
                    },
                },
            }
            ping = {"jsonrpc": "2.0", "id": 4, "method": "ping"}
            out_buf = io.BytesIO()
            rc = horizon_mcp.serve_stdio(
                ledger_dir,
                instream=io.BytesIO((json.dumps(call) + "\n" + json.dumps(ping) + "\n").encode("utf-8")),
                outstream=out_buf,
            )
            self.assertEqual(rc, 0)
            replies = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines()]
            self.assertEqual(len(replies), 2)
            self.assertTrue(replies[0]["result"]["isError"])
            self.assertEqual(json.loads(replies[0]["result"]["content"][0]["text"])["error"], "OSError")
            self.assertEqual(replies[1], {"jsonrpc": "2.0", "id": 4, "result": {}})

    def test_parse_errors_answer_in_the_failed_frames_framing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "horizons"
            bad_body = b"{not json"
            ping = json.dumps({"jsonrpc": "2.0", "id": 5, "method": "ping"}).encode("utf-8")
            in_bytes = (
                f"Content-Length: {len(bad_body)}\r\n\r\n".encode("ascii")
                + bad_body
                + f"Content-Length: {len(ping)}\r\n\r\n".encode("ascii")
                + ping
            )
            out_buf = io.BytesIO()
            rc = horizon_mcp.serve_stdio(ledger_dir, instream=io.BytesIO(in_bytes), outstream=out_buf)
            self.assertEqual(rc, 0)
            frames = _split_content_length_frames(out_buf.getvalue())
            self.assertEqual(len(frames), 2)
            self.assertEqual(frames[0]["error"]["code"], -32700)
            self.assertEqual(frames[1], {"jsonrpc": "2.0", "id": 5, "result": {}})

    def test_t5_live_mcp_subprocess_and_concurrent_cli_processes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_dir = Path(tmp) / "shared_horizons"
            env = {**os.environ, "FORGE_HORIZONS_DIR": str(ledger_dir)}
            mcp_proc = subprocess.Popen(
                [sys.executable, str(SCRIPTS_DIR / "horizon.py"), "mcp"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
            assert mcp_proc.stdin is not None and mcp_proc.stdout is not None
            try:
                # Initialize MCP subprocess
                init_msg = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
                mcp_proc.stdin.write((json.dumps(init_msg) + "\n").encode("utf-8"))
                mcp_proc.stdin.flush()
                init_resp = json.loads(_readline_with_deadline(mcp_proc.stdout).decode("utf-8"))
                self.assertEqual(init_resp["result"]["serverInfo"]["name"], "horizon")

                # Fire 6 concurrent CLI processes while interleaving 4 MCP record calls on the SAME ledger!
                cli_tasks = [(str(ledger_dir), f"cli-proc-item-{idx}", f"CLI Item {idx}") for idx in range(6)]
                with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
                    futs = [pool.submit(_record_via_cli_worker, t) for t in cli_tasks]
                    for m_idx in range(4):
                        call_msg = {
                            "jsonrpc": "2.0",
                            "id": 10 + m_idx,
                            "method": "tools/call",
                            "params": {
                                "name": "horizon_record",
                                "arguments": _sample_record(
                                    f"mcp-conv-item-{m_idx}",
                                    f"MCP Conversation {m_idx}",
                                    f"MCP forecast {m_idx}",
                                ),
                            },
                        }
                        mcp_proc.stdin.write((json.dumps(call_msg) + "\n").encode("utf-8"))
                        mcp_proc.stdin.flush()
                        call_resp = json.loads(_readline_with_deadline(mcp_proc.stdout).decode("utf-8"))
                        self.assertFalse(call_resp["result"]["isError"], call_resp)

                    for fut in futs:
                        self.assertEqual(fut.result(timeout=CLI_WORKER_TIMEOUT_S), 0)

                # Verify all 10 concurrent items persisted cleanly and INDEX.md is byte-fresh!
                chk_msg = {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "tools/call",
                    "params": {"name": "horizon_render_index", "arguments": {"check": True}},
                }
                mcp_proc.stdin.write((json.dumps(chk_msg) + "\n").encode("utf-8"))
                mcp_proc.stdin.flush()
                chk_resp = json.loads(_readline_with_deadline(mcp_proc.stdout).decode("utf-8"))
                self.assertFalse(chk_resp["result"]["isError"], chk_resp)
                chk_info = json.loads(chk_resp["result"]["content"][0]["text"])
                self.assertEqual(chk_info["item_count"], 10)
            finally:
                mcp_proc.stdin.close()
                try:
                    mcp_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    mcp_proc.kill()
                    mcp_proc.wait(timeout=5)
                if mcp_proc.stderr:
                    mcp_proc.stderr.close()
                mcp_proc.stdout.close()


if __name__ == "__main__":
    unittest.main()
