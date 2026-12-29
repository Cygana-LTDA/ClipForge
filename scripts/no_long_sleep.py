"""Refuses a Claude Code command that waits with a long sleep (a PreToolUse hook, on in .claude/settings.json).

A sleep hides the moment when the awaited command ends: the agent stays stopped until the sleep is over. In the background
the agent is told at once. Short steps pass: they are how one waits for a server that is opening. What cannot be read
(a time in a variable, input that is not of a tool) passes too: the hook must never stop honest work.
For the same reason the command in the settings ends in `|| true`: Python leaves with 2 when this file is missing, and
Claude Code reads 2 as a refusal of every command. The refusal goes in the answer, never in the exit code.
"""
from __future__ import annotations

import json
import re
import sys

LIMIT_SECONDS = 5
UNITS = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
REASON = (
    "Espera com sleep de {seconds:g} s recusada: o limite é menos de {limit} s. Rode o comando demorado com "
    "run_in_background e encerre a vez: você é avisado na hora em que ele acaba. Se ele já está em segundo plano, só "
    "encerre a vez. A fila não pede espera: o run_tests.py aguarda sozinho. Servidor abrindo: laço de 1 em 1 segundo."
)

HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.S | re.M)
HERE_STRING = re.compile(r"@(['\"])[ \t]*\n.*?^\1@", re.S | re.M)
QUOTED = re.compile(r"\\.|'[^']*'|\"(?:\\.|[^\"\\])*\"", re.S)
# `bash -c "…"` is a command inside quotes; every other quoted text is only text.
RUNS_ITS_TEXT = re.compile(r"(?:^|\s)-\w*c(?:ommand)?\s+$", re.I)
STARTS = r"(?:^|[;&|(){\n`]|\b(?:do|then|else|time|exec|command)\s|\btimeout\s+(?:-\S+\s+)*\S+\s)\s*"
BASH_SLEEP = re.compile(STARTS + r"sleep((?:\s+\d*\.?\d+[smhd]?\b)+)(?!\s*&(?!&))")
POWERSHELL_SLEEP = re.compile(
    STARTS + r"(?:start-sleep|sleep)\s+(?:-(?P<unit>[a-z]+)[\s:]+)?(?P<time>\d*\.?\d+)", re.I)


def _commands_only(text: str) -> str:
    """The text without what is not a command: files written in place and quoted words."""
    text = HEREDOC.sub(r"\3\n", text)
    text = HERE_STRING.sub("''", text)

    def quoted(match: re.Match[str]) -> str:
        word = match.group()
        runs = word[0] in "'\"" and RUNS_ITS_TEXT.search(text[:match.start()])
        return "\n" + _commands_only(word[1:-1]) + "\n" if runs else "''"

    return QUOTED.sub(quoted, text)


def longest_sleep(tool: str, command: str) -> float:
    """The longest wait, in seconds, that the command asks for in one sleep."""
    commands = _commands_only(command)
    waits = [0.0]
    if tool == "PowerShell":
        for match in POWERSHELL_SLEEP.finditer(commands):
            in_milliseconds = (match["unit"] or "").lower().startswith("m")
            waits.append(float(match["time"]) / (1000 if in_milliseconds else 1))
    else:
        for match in BASH_SLEEP.finditer(commands):
            times = re.findall(r"(\d*\.?\d+)([smhd]?)", match.group(1))
            waits.append(sum(float(number) * UNITS[unit] for number, unit in times))
    return max(waits)


def refusal(call: dict) -> str | None:
    """Why this tool call is refused, or None when it may run."""
    asked = call.get("tool_input") or {}
    if call.get("tool_name") not in ("Bash", "PowerShell") or asked.get("run_in_background"):
        return None
    seconds = longest_sleep(call["tool_name"], str(asked.get("command", "")))
    return REASON.format(seconds=seconds, limit=LIMIT_SECONDS) if seconds >= LIMIT_SECONDS else None


def main() -> int:
    try:
        reason = refusal(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except (ValueError, AttributeError):
        return 0
    if reason:
        # ASCII on purpose: the console of Windows is not in UTF-8.
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
