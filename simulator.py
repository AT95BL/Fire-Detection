"""Simulacija senzora temperature i dima i scenarija rada.

Svaki scenarij daje "pravu" vrijednost velicina (model fizickog procesa), a
SensorModel dodaje sumove i povremene izuzetke (outlier) kao kod realnih senzora.
"""
import math
import numpy as np

T_IGN = 120.0   # trenutak pocetka pozara/smetnje u scenarijima (s)

SCENARIOS = {
    "normalno": "Normalan rad (šum i povremeni izuzeci)",
    "kuvanje": "Smetnja: dim od kuvanja / zagorjelog tosta",
    "tinjajuci": "Tinjajući požar (sporo, dim prije temperature)",
    "plamteci": "Plamteći požar (brz porast temperature i dima)",
}


class Scenario:
    def __init__(self, name: str, rng: np.random.Generator):
        self.name = name
        self.rng = rng
        self.t_amb = 22.0 + rng.uniform(-2.0, 2.0)
        self.drift_amp = rng.uniform(0.5, 1.5)
        self.k = rng.uniform(0.8, 1.25)          # varijacija intenziteta
        self.peak = rng.uniform(5.5, 7.5)        # vrh dima kod kuvanja
        self.dT_cook = rng.uniform(2.0, 5.0)

    def truth(self, t: float):
        amb = self.t_amb + self.drift_amp * math.sin(2 * math.pi * t / 900.0)
        smoke = 0.2
        temp = amb
        dt = t - T_IGN
        if self.name == "kuvanje" and dt > 0:
            # trokutasti impuls dima: uspon 10 s, plato 20 s, opadanje 60 s
            if dt < 10: s = self.peak * dt / 10
            elif dt < 30: s = self.peak
            elif dt < 90: s = self.peak * (1 - (dt - 30) / 60)
            else: s = 0.0
            smoke += s
            temp += self.dT_cook * min(dt / 120.0, 1.0) * (1 if dt < 240 else max(0, 1 - (dt - 240) / 120))
        elif self.name == "tinjajuci" and dt > 0:
            smoke += self.k * 14.0 / (1 + math.exp(-(dt - 200) / 50)) - 0.25
            temp += self.k * 0.035 * dt
        elif self.name == "plamteci" and dt > 0:
            temp += min(self.k * 0.002 * dt ** 2, 250.0)
            smoke += min(self.k * 0.00035 * dt ** 2, 40.0)
        return temp, max(smoke, 0.0)


class SensorModel:
    """Dodaje Gaussov sum i rijetke izuzetke (kratkotrajne lazne vrijednosti)."""
    def __init__(self, rng, sig_t=0.25, sig_s=0.12, p_out=0.002):
        self.rng, self.sig_t, self.sig_s, self.p_out = rng, sig_t, sig_s, p_out

    def read(self, temp, smoke):
        r = self.rng
        t = temp + r.normal(0, self.sig_t)
        s = smoke + r.normal(0, self.sig_s)
        if r.random() < self.p_out:
            t += r.uniform(8, 40)
        if r.random() < self.p_out:
            s += r.uniform(3, 8)
        return round(t, 2), round(max(s, 0.0), 3)


def generate(name: str, seed: int, duration: int = 600):
    """Vraca nizove (t, temp_izmjerena, dim_izmjeren, temp_prava, dim_pravi)."""
    rng = np.random.default_rng(seed)
    sc, sens = Scenario(name, rng), SensorModel(rng)
    ts, T, S, T0, S0 = [], [], [], [], []
    for t in range(duration):
        tt, ss = sc.truth(t)
        mt, ms = sens.read(tt, ss)
        ts.append(t); T.append(mt); S.append(ms); T0.append(tt); S0.append(ss)
    return (np.array(ts), np.array(T), np.array(S), np.array(T0), np.array(S0))
