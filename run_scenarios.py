"""Offline simulacija: poredjenje tri algoritma detekcije u cetiri scenarija.

Za svaki scenarij i algoritam izvrsava se N nezavisnih simulacija (razlicit seed),
mjere se vrijeme detekcije, ucestalost lazno-pozitivnih alarma i broj promjena
stanja, a rezultati se cuvaju kao CSV i grafici (PNG) u folderu results/.
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import NORMAL, WARNING, ALARM, STATE_NAMES
from detector import DETECTORS, FusionDetector
from simulator import generate, T_IGN, SCENARIOS

N_RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 300
OUT = "results"
os.makedirs(OUT, exist_ok=True)
FIRE = ["tinjajuci", "plamteci"]
NOFIRE = ["normalno", "kuvanje"]
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10})


def run_one(det_cls, scenario, seed):
    t, T, S, _, _ = generate(scenario, seed)
    d = det_cls()
    states = np.empty(len(t), dtype=int)
    for i in range(len(t)):
        states[i], _ = d.update(T[i], S[i])
    return t, T, S, states


def first_time(states, level):
    """Pocetak POSLJEDNJE neprekinute epizode u kojoj je stanje >= level.
    Za scenarije pozara to je trenutak kada je pozar trajno detektovan (pozar traje
    do kraja simulacije); NaN znaci da pozar nije detektovan."""
    if states[-1] < level:
        return np.nan
    below = np.where(states < level)[0]
    return float(below[-1] + 1) if len(below) else 0.0


def any_before(states, level, t_end):
    """Da li je stanje >= level bilo aktivno u bilo kom trenutku prije t_end."""
    return bool(np.any(states[: int(t_end)] >= level))


rows = []
for sc in SCENARIOS:
    for mname, cls in DETECTORS.items():
        for seed in range(N_RUNS):
            t, T, S, st = run_one(cls, sc, seed)
            if sc in FIRE:
                tw, ta = first_time(st, WARNING), first_time(st, ALARM)
                early = any_before(st, ALARM, T_IGN)
            else:   # bez pozara: bilo koja pojava stanja je "lazna"
                tw = float(np.where(st >= WARNING)[0][0]) if (st >= WARNING).any() else np.nan
                ta = float(np.where(st >= ALARM)[0][0]) if (st >= ALARM).any() else np.nan
                early = False
            rows.append(dict(scenario=sc, method=mname, seed=seed,
                             t_warn=tw, t_alarm=ta, early_alarm=early,
                             transitions=int(np.sum(np.diff(st) != 0))))
df = pd.DataFrame(rows)
df.to_csv(f"{OUT}/raw_runs.csv", index=False)

# ---- agregacija ----
summ = []
for (sc, m), g in df.groupby(["scenario", "method"], sort=False):
    if sc in FIRE:
        # za pozare mjeri se kasnjenje u odnosu na trenutak nastanka pozara
        ok_a = (g.t_alarm.dropna() - T_IGN).clip(lower=0)
        early = int(g.early_alarm.sum())
        ok_w = (g.t_warn.dropna() - T_IGN).clip(lower=0)
        summ.append(dict(scenario=sc, method=m,
                         detekcija_alarm_pct=100 * len(ok_a) / len(g),
                         vrijeme_do_upozorenja_s=ok_w.mean() if len(ok_w) else np.nan,
                         vrijeme_do_alarma_s=ok_a.mean() if len(ok_a) else np.nan,
                         std_alarm_s=ok_a.std() if len(ok_a) else np.nan,
                         lazni_alarm_prije_pozara_pct=100 * early / len(g)))
    else:
        summ.append(dict(scenario=sc, method=m,
                         lazni_alarm_pct=100 * g.t_alarm.notna().mean(),
                         lazno_upozorenje_pct=100 * g.t_warn.notna().mean(),
                         prosj_promjena_stanja=g.transitions.mean()))
sdf = pd.DataFrame(summ)
fire_df = sdf[sdf.scenario.isin(FIRE)].dropna(axis=1, how="all")
nofire_df = sdf[sdf.scenario.isin(NOFIRE)].dropna(axis=1, how="all")
fire_df.round(1).to_csv(f"{OUT}/summary_fire.csv", index=False)
nofire_df.round(1).to_csv(f"{OUT}/summary_nofire.csv", index=False)
print(fire_df.round(1).to_string(index=False)); print()
print(nofire_df.round(1).to_string(index=False))

# ---- grafik 1: vremenski tokovi (M3) po scenarijima ----
colors = {NORMAL: "#c8e6c9", WARNING: "#fff59d", ALARM: "#ef9a9a"}
fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True)
for ax, sc in zip(axes.ravel(), SCENARIOS):
    t, T, S, st = run_one(FusionDetector, sc, seed=7)
    for lvl in (NORMAL, WARNING, ALARM):
        m = st == lvl
        ax.fill_between(t, 0, 1, where=m, color=colors[lvl], alpha=.8,
                        transform=ax.get_xaxis_transform(), step="mid", lw=0)
    ax.plot(t, T, color="#d32f2f", lw=1, label="Temperatura (°C)")
    ax.set_ylabel("°C")
    ax2 = ax.twinx()
    ax2.plot(t, S, color="#1565c0", lw=1, label="Dim (%/m)")
    ax2.set_ylabel("%/m")
    ax.set_title(SCENARIOS[sc], fontsize=9)
    if ax in axes[1]: ax.set_xlabel("Vrijeme (s)")
h = [plt.Line2D([], [], color="#d32f2f"), plt.Line2D([], [], color="#1565c0")] + \
    [plt.Rectangle((0, 0), 1, 1, color=colors[l]) for l in (NORMAL, WARNING, ALARM)]
fig.legend(h, ["Temperatura (°C)", "Dim (%/m)", "NORMALNO", "UPOZORENJE", "ALARM"],
           loc="lower center", ncol=5, frameon=False)
fig.tight_layout(rect=(0, .05, 1, 1))
fig.savefig(f"{OUT}/fig_scenariji.png", dpi=200); plt.close(fig)

# ---- grafik 2: vrijeme do alarma ----
fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
mnames = list(DETECTORS)
cols = ["#90a4ae", "#ffb74d", "#43a047"]
for ax, sc in zip(axes, FIRE):
    sub = fire_df[fire_df.scenario == sc].set_index("method").loc[mnames]
    vals = sub.vrijeme_do_alarma_s.fillna(0).values
    bars = ax.bar(range(3), vals, yerr=sub.std_alarm_s.fillna(0).values, color=cols, capsize=4)
    for b, (v, det) in zip(bars, zip(sub.vrijeme_do_alarma_s, sub.detekcija_alarm_pct)):
        txt = "NIJE\nDETEKTOVAN" if np.isnan(v) else f"{v:.0f} s\n({det:.0f}%)"
        sd = 0 if np.isnan(v) else sub.loc[sub.vrijeme_do_alarma_s == v, "std_alarm_s"].iloc[0]
        ax.text(b.get_x() + b.get_width() / 2, (0 if np.isnan(v) else v + sd) + 4, txt,
                ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(3)); ax.set_xticklabels(["M1", "M2", "M3"])
    ax.set_title(SCENARIOS[sc], fontsize=9); ax.set_ylabel("Vrijeme do alarma (s)")
    ax.set_ylim(0, max(v for v in vals) * 1.45 + 10)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_vrijeme_detekcije.png", dpi=200); plt.close(fig)

# ---- grafik 3: lazni alarmi ----
fig, ax = plt.subplots(figsize=(7, 3.6))
w = .35
for j, sc in enumerate(NOFIRE):
    sub = nofire_df[nofire_df.scenario == sc].set_index("method").loc[mnames]
    ax.bar(np.arange(3) + (j - .5) * w, sub.lazni_alarm_pct, w, label=SCENARIOS[sc],
           color=["#5c6bc0", "#ef5350"][j])
    for x, v in zip(np.arange(3) + (j - .5) * w, sub.lazni_alarm_pct):
        ax.text(x, v + 1, f"{v:.0f}%", ha="center", fontsize=8)
ax.set_xticks(range(3)); ax.set_xticklabels(["M1", "M2", "M3"])
ax.set_ylabel("Lažni alarm (% simulacija)"); ax.set_ylim(0, 115)
ax.legend(fontsize=8, frameon=False); fig.tight_layout()
fig.savefig(f"{OUT}/fig_lazni_alarmi.png", dpi=200); plt.close(fig)
print("\nGotovo. Rezultati u", OUT)
