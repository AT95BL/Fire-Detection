"""Cvor za obradu (gateway): prima sirova mjerenja, odredjuje nivo upozorenja i
objavljuje status (retained) i komandu alarma (ON/OFF)."""
import argparse, json
import paho.mqtt.client as mqtt

import config as C
from detector import FusionDetector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=C.BROKER_HOST)
    ap.add_argument("--port", type=int, default=C.BROKER_PORT)
    a = ap.parse_args()

    det = FusionDetector(C.DetectorParams(), dt=C.SAMPLE_PERIOD)
    last = {"temp": None, "t": -1, "scenario": "-"}
    prev_state = {"s": None}

    def on_connect(cl, userdata, flags, rc, props=None):
        cl.subscribe([(C.TOPIC_TEMP, 0), (C.TOPIC_SMOKE, 0)])
        print("[obrada] povezan, cekam mjerenja...")

    def on_message(cl, userdata, msg):
        if msg.topic not in (C.TOPIC_TEMP, C.TOPIC_SMOKE):
            return
        try:
            d = json.loads(msg.payload)
            float(d["value"]); int(d["t"])
        except (ValueError, KeyError, TypeError):
            print("[obrada] odbacena neispravna poruka na", msg.topic)
            return
        if msg.topic == C.TOPIC_TEMP:
            if d["t"] == 0:                       # novi scenarij -> reset detektora
                det.__init__(C.DetectorParams(), dt=C.SAMPLE_PERIOD)
                prev_state["s"] = None
            last.update(temp=d["value"], t=d["t"], scenario=d.get("scenario", "-"))
            return
        if last["temp"] is None:
            return
        state, info = det.update(last["temp"], d["value"])
        status = {"ts": d["ts"], "t": last["t"], "scenario": last["scenario"],
                  "state": C.STATE_NAMES[state], "level": state,
                  "temp": last["temp"], "smoke": d["value"], **info}
        cl.publish(C.TOPIC_STATUS, json.dumps(status), qos=1, retain=True)
        if state != prev_state["s"]:
            cl.publish(C.TOPIC_ALARM, "ON" if state == C.ALARM else "OFF", qos=1, retain=True)
            print(f"[obrada] t={last['t']:>4}s  stanje -> {C.STATE_NAMES[state]}  ({info['reason']})")
            prev_state["s"] = state

    cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="processing_node")
    cl.on_connect, cl.on_message = on_connect, on_message
    cl.connect(a.host, a.port, keepalive=30)
    try:
        cl.loop_forever()
    except KeyboardInterrupt:
        cl.disconnect()


if __name__ == "__main__":
    main()
