"""Windows must not save a crash report, with a piece of memory in it, outside the vault. No test crashes anything."""

import sys

import pytest

from pot.vault import child, crash, run


class FakeKernel:
    def __init__(self, mode=0):
        self.mode = mode

    def GetErrorMode(self):
        return self.mode

    def SetErrorMode(self, mode):
        self.mode = mode


class Stop(BaseException):
    pass


@pytest.mark.parametrize("before", [0, 0x8000])
def test_the_flags_are_added_to_what_is_already_set(monkeypatch, before):
    kernel = FakeKernel(before)
    monkeypatch.setattr(crash.sys, "platform", "win32")
    monkeypatch.setattr(crash, "_kernel", lambda: kernel)
    crash.no_crash_reports()
    assert kernel.mode == before | 0x0001 | 0x0002


def test_other_systems_are_left_alone(monkeypatch):
    monkeypatch.setattr(crash.sys, "platform", "linux")
    monkeypatch.setattr(crash, "_kernel", lambda: pytest.fail("called"))
    crash.no_crash_reports()


def stop():
    raise Stop


def test_the_release_program_asks_first(monkeypatch, tmp_path):
    monkeypatch.setattr(crash, "no_crash_reports", stop)
    config = run.RunConfig(tmp_path / "v", tmp_path / "s", "demo", "check", "r-1", "", "")
    with pytest.raises(Stop):
        run.run_vault(config)
    assert list(tmp_path.iterdir()) == []


def test_the_program_that_sends_the_reports_asks_first(monkeypatch, tmp_path):
    monkeypatch.setattr(crash, "no_crash_reports", stop)
    with pytest.raises(Stop):
        run.send(tmp_path / "v", tmp_path / "o", tmp_path / "r", 0.0, 1.0, ["r-1"])
    assert list(tmp_path.iterdir()) == []


def test_the_papers_process_asks_first(monkeypatch, tmp_path):
    monkeypatch.setattr(crash, "no_crash_reports", stop)
    monkeypatch.setattr(sys, "path", list(sys.path))
    with pytest.raises(Stop):  # and not an error about the panel, which does not exist
        child.main(str(tmp_path), "demo", str(tmp_path / "no-panel.npz"), str(tmp_path))
