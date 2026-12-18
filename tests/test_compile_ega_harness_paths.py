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

"""Paths written into generated verifier code must be valid Python literals."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "verify" / "scripts" / "compile_ega_harness.py"


def _load():
    spec = importlib.util.spec_from_file_location("compile_ega_harness", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("domain", ["web", "python", "node", "markdown", "general"])
@pytest.mark.parametrize(
    "target",
    [
        r"C:\Users\alice\harness\deliverable.md",  # host-path-ok
        'q"); import os; os.system("echo PWNED"); ("',
    ],
)
def test_generated_verifier_compiles_for_any_path(domain, target):
    mod = _load()
    script = mod.create_domain_static_verifier(domain, target, harness_dir=target)
    compile(script, "verify_static.py", "exec")


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX-only path characters; Windows rejects the directory name")
def test_generated_verifier_does_not_execute_path_injection(tmp_path):
    mod = _load()
    evil = tmp_path / 'q"); import os; os.system("echo PWNED"); ("'
    evil.mkdir()
    target = evil / "deliverable.md"
    target.write_text("This deliverable contains enough words to satisfy the verifier. " * 12, encoding="utf-8")
    script = mod.create_domain_static_verifier("python", target, harness_dir=str(evil))
    verifier = evil / "verify_static.py"
    verifier.write_text(script, encoding="utf-8")
    result = subprocess.run([sys.executable, str(verifier)], capture_output=True, text=True, timeout=30)
    assert "PWNED" not in result.stdout
    assert result.returncode == 0, result.stdout + result.stderr
    assert '"status": "PASS"' in result.stdout
