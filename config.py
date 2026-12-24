"""Zajednicka konfiguracija sistema za detekciju pozara (MQTT teme, pragovi, parametri)."""
from dataclasses import dataclass

BROKER_HOST = "localhost"
BROKER_PORT = 1883

ZONE = "zona1"
BASE = f"pozar/{ZONE}"
TOPIC_TEMP = f"{BASE}/senzori/temperatura"   # sirova mjerenja
TOPIC_SMOKE = f"{BASE}/senzori/dim"          # sirova mjerenja
TOPIC_STATUS = f"{BASE}/status"              # obradjeno stanje (retained)
TOPIC_ALARM = f"{BASE}/alarm"                # ON/OFF (retained)
TOPIC_CONTROL = f"{BASE}/kontrola"           # izbor scenarija
TOPIC_AVAIL = f"{BASE}/dostupnost"           # LWT: online/offline

SAMPLE_PERIOD = 1.0   # s, period uzorkovanja senzora

NORMAL, WARNING, ALARM = 0, 1, 2
STATE_NAMES = ["NORMALNO", "UPOZORENJE", "ALARM"]


@dataclass
class DetectorParams:
    # pragovi temperature (degC)
    t_warn: float = 45.0
    t_alarm: float = 57.0
    t_comb: float = 35.0          # povisena temperatura u kombinaciji sa dimom
    # pragovi dima (% zamucenja po metru)
    s_warn: float = 2.0
    s_alarm_comb: float = 5.0
    s_alarm: float = 8.0
    # brzina porasta temperature (K/min)
    ror_warn: float = 5.0
    # obrada signala
    med_win: int = 5              # prozor medijan filtra (uzoraka)
    ror_win: int = 30             # prozor za racunanje brzine porasta (uzoraka)
    n_warn: int = 5               # uzastopnih uzoraka za upozorenje
    n_alarm: int = 10             # uzastopnih uzoraka za alarm
    n_clear: int = 30             # uzastopnih uzoraka za silazak na nizi nivo
    dt_hyst: float = 3.0          # histereza temperature (K)
    s_hyst: float = 0.8           # histereza dima (faktor)
