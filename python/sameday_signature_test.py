import sys, os
sys.argv=["x"]; sys.path.insert(0, os.getcwd())
exec(open("identification_study.py", encoding="utf-8-sig").read().split("results = {}")[0])
import numpy as np
rowsU = idn.usable(te)
for name, extra in (("12-07 only (shipped-style)", []), ("12-07 + live A (same-day signature)", runA), ("live A only", runA)):
    fit = (rowsU if "only (ship" in name or "+" in name else []) + (extra if extra else [])
    if name == "live A only": fit = idn.usable(runA)
    m = idn.IdentModel().fit(fit, tr)
    pr, _ = m.predict(runB)
    metrics(runB, pr, name)
    names, cm = confusion(runB, pr, ["normal","T1","T2","T3","T4"])
    P("    confusion", names); [P("     ", c, r.tolist()) for c, r in zip(["normal","T1","T2","T3","T4"], cm)]




