import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

_TESTS = Path(__file__).with_name("test_job_preparation.py")
_ROOT = Path(__file__).resolve().parents[3]
_BASH_FIXTURE_TESTS = {
    "test_reseed_preserves_generations_and_other_datasets",
    "test_unavailable_fixture_does_not_replace_cached_generation",
    "test_staging_prepares_only_job_selection_and_preserves_previous_environment",
}
# Reports win32 only while modules are collected, which is when skip conditions such as
# requires_bash are evaluated. Faking it for the whole session breaks on Python 3.14+, where
# asyncio picks its default event loop policy from sys.platform on first use and would import
# its Windows-only modules.
_WINDOWS_PLATFORM_PLUGIN = (
    "import sys\n\nimport pytest\n\n\n"
    "@pytest.hookimpl(wrapper=True)\n"
    "def pytest_collection(session):\n"
    "    platform = sys.platform\n"
    "    sys.platform = 'win32'\n"
    "    try:\n"
    "        return (yield)\n"
    "    finally:\n"
    "        sys.platform = platform\n"
)


@pytest.mark.skipif(sys.platform == "win32", reason="the fake launcher is a POSIX shell script")
def test_bash_fixture_tests_are_skipped_on_windows(tmp_path: Path) -> None:
    # On the Windows runners `bash` is the WSL launcher, which exits 1 when no Linux
    # distribution is installed. Run the real module in a child pytest where `bash` behaves
    # like that launcher and sys.platform reports win32 while the module is collected.
    launcher = tmp_path / "bin/bash"
    launcher.parent.mkdir()
    launcher.write_text(
        "#!/bin/sh\necho 'Windows Subsystem for Linux has no installed distributions.'\nexit 1\n"
    )
    launcher.chmod(0o755)
    (tmp_path / "windows_platform.py").write_text(_WINDOWS_PLATFORM_PLUGIN)
    report = tmp_path / "report.xml"
    child = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "windows_platform",
            "-p",
            "no:randomly",
            "-o",
            f"cache_dir={tmp_path / 'cache'}",
            f"--confcutdir={_TESTS.parent}",
            f"--junitxml={report}",
            str(_TESTS),
        ],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "PATH": os.pathsep.join([str(launcher.parent), os.environ["PATH"]]),
            "PYTHONPATH": os.pathsep.join(
                [str(tmp_path), *filter(None, [os.environ.get("PYTHONPATH")])]
            ),
        },
    )
    assert report.is_file(), child.stdout + child.stderr
    outcomes = {
        case.get("name", ""): next(
            (result.tag for result in case if result.tag in ("failure", "error", "skipped")),
            "passed",
        )
        for case in ET.parse(report).getroot().iter("testcase")
    }
    assert {name: outcomes.get(name) for name in _BASH_FIXTURE_TESTS} == dict.fromkeys(
        _BASH_FIXTURE_TESTS, "skipped"
    )
    assert {outcome for name, outcome in outcomes.items() if name not in _BASH_FIXTURE_TESTS} == {
        "passed"
    }


@pytest.mark.skipif(sys.platform == "win32", reason="the emulation is only needed off Windows")
def test_windows_platform_plugin_reports_win32_only_during_collection(tmp_path: Path) -> None:
    (tmp_path / "windows_platform.py").write_text(_WINDOWS_PLATFORM_PLUGIN)
    (tmp_path / "test_platform.py").write_text(
        "import asyncio\nimport sys\n\nCOLLECTED_PLATFORM = sys.platform\n\n\n"
        "def test_platform():\n"
        "    assert COLLECTED_PLATFORM == 'win32'\n"
        f"    assert sys.platform == {sys.platform!r}\n"
        "    asyncio.run(asyncio.sleep(0))\n"
    )
    child = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "windows_platform",
            "-p",
            "no:randomly",
            "-p",
            "no:cacheprovider",
            "-p",
            "no:phoenix",
            f"--rootdir={tmp_path}",
            f"--confcutdir={tmp_path}",
            str(tmp_path / "test_platform.py"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                [str(tmp_path), *filter(None, [os.environ.get("PYTHONPATH")])]
            ),
        },
    )
    assert child.returncode == 0, child.stdout + child.stderr
