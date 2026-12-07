# PyInstaller spec: one folder, two exes (windowed app + console bench) sharing the same runtime.
# Build with ./build.ps1
datas = [
    ("models/DeepFilterNet3_onnx.tar.gz", "models"),
    ("models/df.dll", "models"),
    ("models/LICENSE-APACHE", "models"),
    ("models/LICENSE-MIT", "models"),
]
hidden = ["pystray._win32"]

from noise_filter.version_info import version_resource

app_a = Analysis(["packaging/app_main.py"], pathex=["."], datas=datas, hiddenimports=hidden)
bench_a = Analysis(["packaging/bench_main.py"], pathex=["."], datas=datas, excludes=["tkinter", "pystray"])

app_exe = EXE(PYZ(app_a.pure), app_a.scripts, [], exclude_binaries=True,
              name="NoiseFilter", console=False, upx=False,
              version=version_resource("NoiseFilter", "Noise Filter"))
bench_exe = EXE(PYZ(bench_a.pure), bench_a.scripts, [], exclude_binaries=True,
                name="NoiseFilterBench", console=True, upx=False,
                version=version_resource("NoiseFilterBench", "Noise Filter benchmark"))

coll = COLLECT(app_exe, app_a.binaries, app_a.datas,
               bench_exe, bench_a.binaries, bench_a.datas,
               name="NoiseFilter", upx=False)
