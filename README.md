# Fire Detection IoT

An intelligent, multi-sensor fire detection system simulated locally with Python, MQTT (Eclipse Mosquitto) and a real-time Streamlit dashboard. Simulated temperature and smoke sensors publish readings over MQTT, a processing node filters and fuses them into three warning levels, and a virtual alarm and live dashboard react to the result.

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?style=flat-square) ![MQTT](https://img.shields.io/badge/MQTT-3.1.1-660066?style=flat-square) ![Mosquitto](https://img.shields.io/badge/Eclipse%20Mosquitto-2.0-3c5280?style=flat-square) ![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-ff4b4b?style=flat-square) ![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## Screenshots

> Normal state — all readings within limits

![Normal](screenshots/dashboard-normal.png)

> Warning state — rapid temperature rise or elevated smoke detected

![Warning](screenshots/dashboard-warning.png)

> Alarm state — fire detected, virtual siren ON

![Alarm](screenshots/dashboard-alarm.png)

> Virtual alarm — console subscriber reacting to MQTT messages

![Virtual alarm](screenshots/dashboard-virtual-alarm.png)

---

## Features

- **Simulated sensors** — temperature and smoke with Gaussian noise and rare outlier spikes, like real hardware
- **Four scenarios** — normal operation, cooking smoke (nuisance), smouldering fire, flaming fire
- **Three warning levels** — `NORMALNO` (normal), `UPOZORENJE` (warning), `ALARM`
- **Sensor fusion** — smoke and temperature are evaluated together, so cooking smoke alone does not trigger an alarm
- **Signal processing** — median filter, rate-of-rise (K/min), persistence checks, and hysteresis against flapping
- **MQTT transport** — QoS 0 for raw readings, QoS 1 + retained messages for status and alarm, Last Will for sensor availability
- **Virtual alarm** — separate subscriber process that reacts to the alarm topic
- **Live dashboard** — Streamlit status banner, raw vs. filtered charts, event log, scenario selector
- **Reproducible evaluation** — 500 Monte Carlo runs per scenario comparing three detection algorithms, with tables and charts
- **Parameter sensitivity analysis** — shows which settings actually drive false alarms and detection delay
- **Robust nodes** — invalid or unexpected MQTT messages are rejected instead of crashing the pipeline

---

## Architecture

```
 sensor_node.py ──► pozar/zona1/senzori/#  ──►  MQTT broker (Mosquitto)  ──► processing_node.py
 (temp + smoke)                                  localhost:1883                 filter + fusion
                                                      ▲   │                          │
                                       kontrola       │   │  status, alarm           │
                                   (scenario select)  │   ▼  (retained, QoS 1)        │
                                                dashboard.py  ◄──────────────────────┘
                                                (Streamlit)         virtual_alarm.py
```

Every component is a separate process that communicates only through the broker, so they can be moved to different machines without code changes.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.10+ |
| Messaging | MQTT, Eclipse Mosquitto 2.0 |
| MQTT client | paho-mqtt 2.x |
| Dashboard | Streamlit |
| Simulation & analysis | NumPy, pandas, Matplotlib |

---

## Project Structure

```
fire_detection/
├── config.py            # MQTT topics, broker settings, detector parameters
├── simulator.py         # scenario models + sensor noise/outlier model
├── detector.py          # FusionDetector (proposed) + two baseline detectors
├── sensor_node.py       # publishes simulated readings, Last Will, listens for control
├── processing_node.py   # subscribes to readings, publishes status and alarm
├── virtual_alarm.py     # virtual siren / console alarm
├── dashboard.py         # Streamlit live dashboard
├── run_scenarios.py     # offline Monte Carlo comparison, tables and charts
├── sensitivity.py       # parameter sensitivity analysis
├── mqtt_logger.py       # logs status messages to CSV
├── mosquitto.conf       # minimal local broker config
├── requirements.txt
└── results/             # generated CSV tables and PNG charts
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- Eclipse Mosquitto

On Debian / Ubuntu / Linux Mint:

```bash
sudo apt update
sudo apt install -y mosquitto mosquitto-clients python3-venv python3-pip
sudo systemctl stop mosquitto      # use our own broker instance on port 1883
```

### Install

```bash
git clone https://github.com/AT95BL/fire-detection-iot.git
cd fire-detection-iot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Run

Open five terminals. In each one, activate the environment first (`source venv/bin/activate`), then:

| Terminal | Command |
|----------|---------|
| 1 | `mosquitto -c mosquitto.conf` |
| 2 | `python processing_node.py` |
| 3 | `python virtual_alarm.py` |
| 4 | `streamlit run dashboard.py` |
| 5 | `python sensor_node.py --scenario plamteci --speed 5` |

The dashboard opens at `http://localhost:8501`. Scenarios can also be switched from the dashboard sidebar.

Available scenarios: `normalno`, `kuvanje`, `tinjajuci`, `plamteci`. Use `--speed 1` for real time.

### Quick MQTT check

```bash
mosquitto_sub -t "pozar/zona1/#" -v
```

### Offline evaluation (no broker needed)

```bash
python run_scenarios.py 500    # comparison tables and charts into results/
python sensitivity.py 150      # parameter sensitivity analysis
```

---

## Warning Levels

Evaluated on filtered values (median filter, 5 samples). `T` = temperature, `S` = smoke, `ROR` = rate of rise.

| Level | Condition | Must hold for |
|-------|-----------|---------------|
| NORMALNO | none of the conditions below | — |
| UPOZORENJE | `T ≥ 45 °C` or `S ≥ 2 %/m` or `ROR ≥ 5 K/min` | 5 s |
| ALARM | `T ≥ 57 °C` or `S ≥ 8 %/m` or (`S ≥ 5 %/m` and `T ≥ 35 °C`) | 10 s |
| Return to lower level | hysteresis: `T` −3 K, `S` ×0.8, `ROR` ×0.6 | 30 s |

All thresholds live in `DetectorParams` in `config.py`.

---

## MQTT Topics

Base: `pozar/zona1/`

| Topic | Publisher | QoS | Payload |
|-------|-----------|-----|---------|
| `senzori/temperatura` | sensor node | 0 | measured temperature (°C) |
| `senzori/dim` | sensor node | 0 | measured smoke (% obscuration/m) |
| `status` (retained) | processing node | 1 | level, raw + filtered values, ROR, reason |
| `alarm` (retained) | processing node | 1 | `ON` / `OFF` on state change |
| `kontrola` | dashboard | 1 | `{"scenario": "..."}` |
| `dostupnost` (retained, LWT) | sensor node | 1 | `online` / `offline` |

Example status message:

```json
{"ts": "2026-12-19T09:00:41+00:00", "t": 240, "scenario": "plamteci",
 "state": "ALARM", "level": 2, "temp": 59.1, "smoke": 7.8,
 "temp_f": 58.7, "smoke_f": 7.6, "ror": 28.4,
 "reason": "temperatura iznad praga alarma; brz porast temperature"}
```

---

## Evaluation

Three detection algorithms were compared in four scenarios, 500 runs each:

- **M1** — temperature only, instant thresholds
- **M2** — both sensors, independent instant thresholds
- **M3** — the proposed fusion detector (filter + rate of rise + fusion + persistence + hysteresis)

| Scenario | Metric | M1 | M2 | M3 |
|----------|--------|:--:|:--:|:--:|
| Smouldering fire | time to alarm | not detected | 171.6 s | 225.8 s |
| Flaming fire | time to warning | 104.2 s | 73.0 s | **41.4 s** |
| Flaming fire | time to alarm | 129.7 s | 117.2 s | 127.7 s |
| Normal operation | false alarms | 19.2 % | 62.0 % | **0.0 %** |
| Cooking smoke | false alarms | 22.4 % | 100 % | **0.0 %** |

Key takeaways:

- A temperature-only detector never detects a smouldering fire.
- Independent thresholds are fast but produce false alarms constantly.
- The fusion detector has no false alarms and gives the earliest warning of a flaming fire, at the cost of a later alarm for smouldering fires.
- The sensitivity analysis shows the smoke alarm threshold, not the filter width, is the most important tuning parameter.

All numbers come from simulation, with parameters chosen as realistic assumptions, not measured in a lab. The system is a demonstration and is not certified to any fire-safety standard (e.g. EN 54).

Generated outputs are saved in `results/`: summary CSVs, `fig_scenariji.png`, `fig_vrijeme_detekcije.png`, `fig_lazni_alarmi.png`, and more.

---

## Limitations and Future Work

- Sensors and fires are modelled mathematically, not measured
- No MQTT authentication or TLS (local testing only) — production would need both, plus ACLs
- No alarm latching until manual acknowledgement
- Planned: real sensors on a microcontroller (e.g. ESP32 with MQTT), multiple zones on one broker, e-mail / push notifications, automatic threshold calibration

---

## What I Learned

- Designing an event-driven IoT pipeline with the publish/subscribe model
- Using MQTT QoS levels, retained messages, and Last Will for reliable status reporting
- Combining sensors (fusion) to cut false alarms without losing sensitivity
- Signal processing for noisy data: median filtering, rate of rise, persistence, hysteresis
- Evaluating algorithms fairly with Monte Carlo simulation instead of a single run
- Making network clients robust against unexpected messages from the broker
- Building a live dashboard with Streamlit fed by a background MQTT thread

---

## Author

**Andrej Trožić**
- GitHub: [@AT95BL](https://github.com/AT95BL)
- LinkedIn: [Andrej Trožić](https://www.linkedin.com/in/andrej-tro%C5%BEi%C4%87-57957122b/)
- Portfolio: [at95-portfolio.com](https://at95bl.github.io/html-portfolio/)

---

## License

MIT License — feel free to use this project as a reference or starting point.
