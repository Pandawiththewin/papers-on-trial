"""Run the tests that live in a case's folder, such as test_signal.py and test_breaker.py, in a Python process of their own."""

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEST_FILES = "test_*.py"
NOT_PASSED_ON = ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")  # settings of a pytest that may be running this very function


@dataclass(frozen=True)
class CaseTestsReport:
    passed: bool
    reason: str  # names of files and tests, and counts


def _run(files: list[Path], record: Path) -> int:
    """Run pytest with this repository's settings and engine. It writes what happened to record."""
    command = [sys.executable, "-m", "pytest", "-c", str(ROOT / "pyproject.toml"), "-p", "no:cacheprovider"]
    command += ["-o", "junit_family=xunit1", f"--junitxml={record}", *map(str, files)]
    surroundings = {name: value for name, value in os.environ.items() if name not in NOT_PASSED_ON}
    surroundings["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(command, cwd=ROOT, env=surroundings, stdin=subprocess.DEVNULL, capture_output=True).returncode


def _describe_failure(test: ElementTree.Element, files: list[Path], failed: int, total: int) -> str:
    error = test.find("error")
    if error is not None and error.get("message") == "collection failure":
        named = [file.name for file in files if file.name in (error.text or "")]
        return f"pytest could not load {named[0] if named else 'a test file'}"
    return f"{failed} of {total} failed, the first is {Path(test.get('file', '')).name}: {test.get('name')}"


def run_case_tests(case_dir) -> CaseTestsReport | None:
    """How the case's own tests went; None when it has no test files."""
    files = sorted(Path(case_dir).resolve().glob(TEST_FILES))
    if not files:
        return None
    with tempfile.TemporaryDirectory() as folder:
        record = Path(folder) / "tests.xml"
        code = _run(files, record)
        tests = list(ElementTree.parse(record).iter("testcase")) if record.is_file() else []
    failed = [test for test in tests if test.find("failure") is not None or test.find("error") is not None]
    skipped = sum(test.find("skipped") is not None for test in tests)
    passed = len(tests) - len(failed) - skipped
    if failed:
        return CaseTestsReport(False, _describe_failure(failed[0], files, len(failed), len(tests)))
    if code not in (0, 5):  # 5: pytest found no tests
        return CaseTestsReport(False, f"pytest stopped with exit code {code}")
    if not passed:
        return CaseTestsReport(False, "there are test files, but no test ran")
    return CaseTestsReport(True, f"{passed} passed" + (f", {skipped} skipped" if skipped else ""))
