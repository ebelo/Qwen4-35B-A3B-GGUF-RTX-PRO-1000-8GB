import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from local_agent_bench.react import run_task
from local_agent_bench.types import Task


class Backend:
    runtime = "stub-react"

    def chat(self, model, messages):
        return "The benchmark codename is alpine-signal."


task = Task(
    id="before-tool", category="filesystem", prompt="Read the fixture",
    required_tools=["read_file"], allowed_tools=["read_file"],
    assertions=[{"type": "answer_contains_all", "values": ["alpine-signal"]}],
)
result = run_task(Backend(), "stub", task)
assert result.failure_reason == "INVALID_TOOL_SYNTAX", result.failure_reason
print(result.failure_reason)
