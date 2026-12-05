from pathlib import Path

ROOT = Path(SPECPATH).parent
a = Analysis([str(ROOT / "installer" / "launcher.py")], pathex=[str(ROOT / "installer")],
             excludes=["pytest", "numpy", "pandas"], noarchive=False)
pyz = PYZ(a.pure)
icon = ROOT / "installer" / "icon.ico"
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="AIArcade", console=False,
          icon=str(icon) if icon.exists() else None)
coll = COLLECT(exe, a.binaries, a.datas, name="launcher")
