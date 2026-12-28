"""Find the LTspice program. Set the environment variable LTSPICE to its full path if it is not found by itself."""
import os
import pathlib
import shutil

_HOME = pathlib.Path.home()
_PLACES = [_HOME / "LTspice.exe", _HOME / "AppData/Local/Programs/ADI/LTspice/LTspice.exe",
           pathlib.Path("C:/Program Files/ADI/LTspice/LTspice.exe")]


def exe():
    found = os.environ.get("LTSPICE") or shutil.which("LTspice") or next((str(p) for p in _PLACES if p.exists()), None)
    if not found:
        raise SystemExit("LTspice not found: set the environment variable LTSPICE to the full path of LTspice.exe")
    return found
