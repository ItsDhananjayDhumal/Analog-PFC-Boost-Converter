"""Run one or more cases headless: python run.py name [name ...] (cases defined in cases.py)."""
import subprocess, sys, time, pathlib
from gen import netlist
import cases
from ltspice import exe
LT = exe()
for name in sys.argv[1:]:
    path = netlist(name, **cases.CASES[name])
    t = time.time()
    subprocess.run([LT, "-b", str(path)], check=False)
    print(f"{name}: {time.time()-t:.0f} s", flush=True)
