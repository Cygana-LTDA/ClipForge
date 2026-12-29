"""The hook that refuses a long sleep: what it refuses, what it lets through, and that the project has it on."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import no_long_sleep  # noqa: E402

REFUSED = [
    ("Bash", "sleep 176"),
    ("Bash", 'd="C:/x/tasks"; sleep 175; cat "$d/b.output"'),
    ("Bash", 'for i in $(seq 1 17); do grep -q "^fim" $S/f.log && break; sleep 10; done'),
    ("Bash", "timeout 178 bash -c 'until grep -q \"FIM\" \"$0\"; do sleep 10; done' \"$OUT\""),
    ("Bash", "cd /x\nsleep 1m\ntail -1 a.log"),
    ("Bash", "timeout 60 sleep 30"),
    ("Bash", 'case "$s" in *queued*) sleep 5;; *) break;; esac'),
    ("Bash", "cat > a.txt <<'E'\nit's text\nE\nsleep 5"),
    ("PowerShell", "Start-Sleep -Seconds 60; Get-Content a.log"),
    ("PowerShell", "while (-not (Test-Path a)) { Start-Sleep 5 }"),
    ("PowerShell", "Start-Sleep -Milliseconds 9000"),
]
ALLOWED = [
    ("Bash", "until curl -s http://127.0.0.1:5341/ >/dev/null; do sleep 1; done"),
    ("Bash", "sleep 0.5; ls"),
    ("Bash", 'git commit -m "docs: nunca espere; sleep 60 na frente"'),
    ("Bash", "grep -n 'sleep 60' a.md"),
    ("Bash", "python -c 'import time; time.sleep(8)'"),
    ("Bash", "cat > a.sh <<'E'\nsleep 60\nE\nls"),
    ("Bash", "sleep 60 & echo $!"),
    ("PowerShell", "Start-Sleep -Milliseconds 500"),
    ("PowerShell", "Write-Output 'Start-Sleep 60'"),
]


@pytest.mark.parametrize(("tool", "command"), REFUSED)
def test_a_long_wait_in_front_is_refused_and_allowed_in_the_background(tool: str, command: str) -> None:
    call = {"tool_name": tool, "tool_input": {"command": command}}
    assert "run_in_background" in (no_long_sleep.refusal(call) or "")
    call["tool_input"]["run_in_background"] = True
    assert no_long_sleep.refusal(call) is None


@pytest.mark.parametrize(("tool", "command"), ALLOWED)
def test_a_short_step_and_a_sleep_that_is_only_text_pass(tool: str, command: str) -> None:
    assert no_long_sleep.refusal({"tool_name": tool, "tool_input": {"command": command}}) is None


def test_the_project_runs_the_hook_for_both_shells() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    groups = settings["hooks"]["PreToolUse"]
    tools = {tool for group in groups if "no_long_sleep.py" in json.dumps(group) for tool in group["matcher"].split("|")}
    assert tools == {"Bash", "PowerShell"}
    # without it, a checkout that lacks the program would refuse every command (Python leaves with 2)
    assert all(hook["command"].endswith("|| true") for group in groups for hook in group["hooks"])


def test_the_program_answers_what_claude_code_reads_and_ignores_what_it_does_not_know() -> None:
    def answer(sent: bytes) -> bytes:
        done = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "no_long_sleep.py")],
                              input=sent, capture_output=True, check=True)
        return done.stdout

    call = {"tool_name": "Bash", "tool_input": {"command": "echo «ação»; sleep 60"}}
    said = json.loads(answer(json.dumps(call, ensure_ascii=False).encode("utf-8")))["hookSpecificOutput"]
    assert (said["hookEventName"], said["permissionDecision"]) == ("PreToolUse", "deny")
    assert "60 s" in said["permissionDecisionReason"]
    assert answer(b"not json") == b""
