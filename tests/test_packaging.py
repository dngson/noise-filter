"""The zip is handed to other people, so bundled libraries must travel with their licenses."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class _Fake:
    def __init__(self, *a, **kw):
        self.kw = kw
        self.pure = self.scripts = self.binaries = []
        self.datas = kw.get("datas", [])


def spec_datas(monkeypatch):
    monkeypatch.chdir(ROOT)
    ns = {name: _Fake for name in ("Analysis", "EXE", "PYZ", "COLLECT")}
    exec(compile((ROOT / "noise_filter.spec").read_text(encoding="utf-8"), "noise_filter.spec", "exec"), ns)
    return ns["app_a"].datas


def test_new_libraries_ship_their_licenses(monkeypatch):
    shipped = {(Path(dest).name, Path(src).name) for src, dest in spec_datas(monkeypatch)
               if Path(ROOT / src).is_file()}
    assert {("pywebrtc-audio", "LICENSE"), ("pywebrtc-audio", "NOTICE"),
            ("PyAudioWPatch", "LICENSE.txt"), ("PortAudio", "LICENSE.txt")} <= shipped
