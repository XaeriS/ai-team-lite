"""CR-10 part 2: an agent's own shell command that runs pytest/unittest is refused and points to run_tests.
Written BEFORE the code. Assumed: app/policy.py test_runner_in_shell(command) -> str ("" = fine, else the refusal text)."""
import pytest

from app import policy

REFUSED = [
    "python -m pytest",
    "python -m pytest -q tests",
    ".venv\\Scripts\\pytest -q",
    ".venv\\Scripts\\python -m pytest -q",
    "pytest tests",
    "python -m unittest",
    "python -m unittest discover -s tests",
    "py -m pytest",
]
ALLOWED = ["git status", "pip list", "python main.py", "dir", "python -m venv .venv", "git commit -m 'add pytest tests'"]


@pytest.mark.parametrize("cmd", REFUSED)
def test_shell_refuses_test_runs(cmd):
    msg = policy.test_runner_in_shell(cmd)
    assert msg and "run_tests" in msg


@pytest.mark.parametrize("cmd", ALLOWED)
def test_shell_allows_other_commands(cmd):
    assert policy.test_runner_in_shell(cmd) == ""
