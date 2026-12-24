"""Obrada mjerenja i definicija nivoa upozorenja.

FusionDetector  - predlozeni algoritam: medijan filtar + brzina porasta + fuzija
                  senzora + trajnost uslova + histereza.
NaiveTempDetector / NaiveThresholdDetector - referentni (jednostavni) algoritmi
                  koji se koriste za poredjenje u scenarijima.
Sve klase imaju isti interfejs: update(temp, smoke) -> (state, info).
"""
from collections import deque
from statistics import median

from config import NORMAL, WARNING, ALARM, DetectorParams


class FusionDetector:
    def __init__(self, params: DetectorParams | None = None, dt: float = 1.0):
        self.p = params or DetectorParams()
        self.dt = dt
        self.tbuf = deque(maxlen=self.p.med_win)
        self.sbuf = deque(maxlen=self.p.med_win)
        self.thist = deque(maxlen=self.p.ror_win + 1)
        self.state = NORMAL
        self.warn_cnt = self.alarm_cnt = self.clear_cnt = 0

    def update(self, temp: float, smoke: float):
        p = self.p
        self.tbuf.append(temp)
        self.sbuf.append(smoke)
        tf, sf = median(self.tbuf), median(self.sbuf)
        self.thist.append(tf)
        n = len(self.thist) - 1
        # ROR se racuna tek kad je prozor pun (izbjegava artefakte pri pokretanju)
        ror = (tf - self.thist[0]) / (n * self.dt) * 60.0 if n >= self.p.ror_win else 0.0

        # trenutni uslovi (prije provjere trajnosti)
        warn_c = tf >= p.t_warn or sf >= p.s_warn or ror >= p.ror_warn
        alarm_c = (tf >= p.t_alarm or sf >= p.s_alarm
                   or (sf >= p.s_alarm_comb and tf >= p.t_comb))
        # uslovi za zadrzavanje nivoa (histereza)
        alarm_h = (tf >= p.t_alarm - p.dt_hyst or sf >= p.s_alarm * p.s_hyst
                   or (sf >= p.s_alarm_comb * p.s_hyst and tf >= p.t_comb - p.dt_hyst))
        warn_h = (tf >= p.t_warn - p.dt_hyst or sf >= p.s_warn * p.s_hyst
                  or ror >= p.ror_warn * 0.6)

        self.warn_cnt = self.warn_cnt + 1 if warn_c else 0
        self.alarm_cnt = self.alarm_cnt + 1 if alarm_c else 0

        target = self.state
        if self.alarm_cnt >= p.n_alarm:
            target = ALARM
        elif self.warn_cnt >= p.n_warn and self.state < WARNING:
            target = WARNING

        if target > self.state:
            self.state, self.clear_cnt = target, 0
        else:
            hold = ALARM if alarm_h else WARNING if warn_h else NORMAL
            if hold < self.state:
                self.clear_cnt += 1
                if self.clear_cnt >= p.n_clear:
                    self.state, self.clear_cnt = hold, 0
            else:
                self.clear_cnt = 0

        reasons = []
        if tf >= p.t_alarm: reasons.append("temperatura iznad praga alarma")
        elif tf >= p.t_warn: reasons.append("temperatura iznad praga upozorenja")
        if ror >= p.ror_warn: reasons.append("brz porast temperature")
        if sf >= p.s_alarm: reasons.append("visoka koncentracija dima")
        elif sf >= p.s_warn: reasons.append("povisena koncentracija dima")
        info = {"temp_f": round(tf, 2), "smoke_f": round(sf, 2),
                "ror": round(ror, 2), "reason": "; ".join(reasons) or "-"}
        return self.state, info


class NaiveTempDetector:
    """Referenca 1: samo temperatura, trenutni pragovi (bez filtriranja)."""
    def __init__(self, params: DetectorParams | None = None, dt: float = 1.0):
        self.p = params or DetectorParams()

    def update(self, temp, smoke):
        p = self.p
        s = ALARM if temp >= p.t_alarm else WARNING if temp >= p.t_warn else NORMAL
        return s, {"temp_f": temp, "smoke_f": smoke, "ror": 0.0, "reason": "-"}


class NaiveThresholdDetector:
    """Referenca 2: oba senzora, nezavisni trenutni pragovi, bez filtriranja."""
    def __init__(self, params: DetectorParams | None = None, dt: float = 1.0):
        self.p = params or DetectorParams()

    def update(self, temp, smoke):
        p = self.p
        if temp >= p.t_alarm or smoke >= p.s_alarm_comb:
            s = ALARM
        elif temp >= p.t_warn or smoke >= p.s_warn:
            s = WARNING
        else:
            s = NORMAL
        return s, {"temp_f": temp, "smoke_f": smoke, "ror": 0.0, "reason": "-"}


DETECTORS = {
    "M1: samo temperatura": NaiveTempDetector,
    "M2: nezavisni pragovi": NaiveThresholdDetector,
    "M3: fuzija + filtriranje": FusionDetector,
}
