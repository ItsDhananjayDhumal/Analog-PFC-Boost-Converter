"""Run cases in parallel: python run_all.py [N] [name-prefix ...]. Long cases first so they finish in time."""
import subprocess, sys, time, pathlib
from concurrent.futures import ThreadPoolExecutor
from gen import netlist
import cases
from ltspice import exe
LT = exe()
n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
pref = sys.argv[2:]
names = [k for k in cases.CASES if not pref or any(k.startswith(x) for x in pref)]
names.sort(key=lambda k: -cases.CASES[k].get("TSTOP", 0.3) * (7 if cases.CASES[k].get("OPAMP") == "ADTL084" else 1))
def one(name):
    path = netlist(name, **cases.CASES[name]); t = time.time()
    subprocess.run([LT, "-b", str(path)], check=False)
    ok = "Total elapsed" in (pathlib.Path(path).with_suffix(".log").read_text(errors="ignore"))
    msg = f"{time.strftime('%H:%M:%S')} {name}: {time.time()-t:.0f} s {'OK' if ok else 'FAILED'}"
    print(msg, flush=True); return msg
with ThreadPoolExecutor(n) as ex:
    list(ex.map(one, names))
print("ALL DONE", flush=True)
