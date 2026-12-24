"""Pomocni alat: biljezi poruke sa teme statusa u CSV (za analizu i grafike)."""
import argparse, csv, json
import paho.mqtt.client as mqtt
import config as C

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="results/mqtt_log.csv")
ap.add_argument("--host", default=C.BROKER_HOST)
a = ap.parse_args()
f = open(a.out, "w", newline="")
w = csv.writer(f)
w.writerow(["t", "scenario", "state", "level", "temp", "smoke", "temp_f", "smoke_f", "ror", "reason"])
alarm_events = []

def on_connect(cl, u, fl, rc, p=None):
    cl.subscribe([(C.TOPIC_STATUS, 1), (C.TOPIC_ALARM, 1)])

def on_message(cl, u, msg):
    if msg.topic == C.TOPIC_ALARM:
        print("ALARM topic ->", msg.payload.decode(), flush=True)
        return
    try:
        d = json.loads(msg.payload)
    except ValueError:
        return
    w.writerow([d["t"], d["scenario"], d["state"], d["level"], d["temp"], d["smoke"],
                d["temp_f"], d["smoke_f"], d["ror"], d["reason"]]); f.flush()

cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mqtt_logger")
cl.on_connect, cl.on_message = on_connect, on_message
cl.connect(a.host, C.BROKER_PORT)
try: cl.loop_forever()
except KeyboardInterrupt: f.close()
