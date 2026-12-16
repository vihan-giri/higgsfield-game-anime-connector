# PyInstaller spec — Windows Lite app (UNVERIFIED: PyInstaller is not
# installed in the build workspace and a Linux build is NOT a Windows EXE.
# Build on Windows with packaging/build-windows.ps1, then verify the EXE
# on a real Windows machine before claiming it exists.)
# Entry point is the stdlib app server; UI + catalog + playbook are data.
import os
ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
a = Analysis(
    [os.path.join(ROOT, "app", "server.py")],
    pathex=[ROOT], binaries=[],
    datas=[(os.path.join(ROOT, "app", "index.html"), "app"),
           (os.path.join(ROOT, "app", "app.js"), "app"),
           (os.path.join(ROOT, "app", "style.css"), "app"),
           (os.path.join(ROOT, "data", "catalog.json"), "data"),
           (os.path.join(ROOT, "playbook"), "playbook")],
    hiddenimports=[], hookspath=[], runtime_hooks=[],
    excludes=["tkinter"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name="higgsfield-connector", debug=False, strip=False,
          upx=False, console=True)  # console: shows local URL + Ctrl+C stop
