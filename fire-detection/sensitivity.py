"""Analiza osjetljivosti predlozenog algoritma na parametre: sirina medijan filtra,
broj uzastopnih uzoraka za alarm (trajnost) i prag dima za alarm."""
import sys, dataclasses
import numpy as np, pandas as pd
from config import DetectorParams, ALARM
from detector import FusionDetector
from simulator import generate, T_IGN
N = int(sys.argv[1]) if len(sys.argv) > 1 else 200

def episode_start(st):
    if st[-1] < ALARM: return np.nan
    b = np.where(st < ALARM)[0]
    return float(b[-1] + 1) if len(b) else 0.0

def evaluate(params):
    out = {}
    for sc in ["tinjajuci", "plamteci", "normalno", "kuvanje"]:
        vals = []
        for seed in range(N):
            t, T, S, _, _ = generate(sc, seed)
            d = FusionDetector(params); st = np.array([d.update(T[i], S[i])[0] for i in range(len(t))])
            vals.append(episode_start(st) - T_IGN if sc in ("tinjajuci", "plamteci") else float((st >= ALARM).any()))
        v = np.array(vals, dtype=float)
        out[sc] = np.nanmean(v) if sc in ("tinjajuci", "plamteci") else 100 * v.mean()
        if sc in ("tinjajuci", "plamteci"): out[sc + "_det"] = 100 * np.mean(~np.isnan(v))
    return out

rows = []
base = DetectorParams()
for name, field, values in [("Širina medijan filtra (uzoraka)", "med_win", [1, 3, 5, 9]),
                            ("Trajnost za alarm n_alarm (s)", "n_alarm", [1, 5, 10, 20]),
                            ("Prag dima za alarm (%/m)", "s_alarm", [5.0, 6.5, 8.0, 10.0])]:
    for v in values:
        r = evaluate(dataclasses.replace(base, **{field: v}))
        rows.append(dict(parametar=name, vrijednost=v, plamteci_s=r["plamteci"], tinjajuci_s=r["tinjajuci"],
                         tinj_det=r["tinjajuci_det"], lazni_normalno=r["normalno"], lazni_kuvanje=r["kuvanje"]))
        print(rows[-1], flush=True)
pd.DataFrame(rows).round(1).to_csv("results/sensitivity.csv", index=False)
