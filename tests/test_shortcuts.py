import subprocess

from noise_filter.ui.shortcuts import LINK_NAME, ensure_shortcuts, make_link

EXE = r"C:\Apps\NoiseFilter\NoiseFilter.exe"


class Recorder:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, link, target):
        self.calls.append((link, target))
        if self.fail:
            raise OSError("boom")


def test_first_run_creates_link_in_every_folder(tmp_path):
    a, b = tmp_path / "desk", tmp_path / "start"
    rec = Recorder()
    assert ensure_shortcuts(EXE, "", [a, b], make=rec) == EXE
    assert rec.calls == [(a / LINK_NAME, EXE), (b / LINK_NAME, EXE)]


def test_same_exe_does_nothing_even_if_user_deleted_link(tmp_path):
    rec = Recorder()
    assert ensure_shortcuts(EXE, EXE, [tmp_path], make=rec) == EXE
    assert rec.calls == []


def test_moved_exe_recreates_links(tmp_path):
    rec = Recorder()
    old = r"D:\Downloads\NoiseFilter\NoiseFilter.exe"
    assert ensure_shortcuts(EXE, old, [tmp_path], make=rec) == EXE
    assert rec.calls == [(tmp_path / LINK_NAME, EXE)]


def test_failure_keeps_old_record_so_next_run_retries(tmp_path):
    assert ensure_shortcuts(EXE, "", [tmp_path], make=Recorder(fail=True)) == ""


def test_make_link_writes_real_shortcut(tmp_path):
    link = tmp_path / "sub dir" / LINK_NAME
    target = r"C:\Windows\System32\notepad.exe"
    make_link(link, target)
    assert link.is_file()
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:NF_LINK);"
          "Write-Output $s.TargetPath")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                         text=True, env={**__import__("os").environ, "NF_LINK": str(link)})
    assert out.stdout.strip().lower() == target.lower()


def test_powershell_is_called_by_absolute_system_path():
    import os
    from noise_filter.ui.shortcuts import _powershell
    p = _powershell()
    assert os.path.isabs(p) and os.path.isfile(p)
    assert p.lower().startswith(os.environ["SystemRoot"].lower())
