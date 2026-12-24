"""Cvor senzora: simulira senzore temperature i dima i objavljuje mjerenja na MQTT.

Primjer:  python sensor_node.py --scenario plamteci --speed 5
Scenarij se moze mijenjati u toku rada porukom na temu <BASE>/kontrola, npr. {"scenario": "tinjajuci"}.
"""
import argparse, json, time, datetime
import numpy as np
import paho.mqtt.client as mqtt

import config as C
from simulator import Scenario, SensorModel, SCENARIOS


def make_client(client_id: str) -> mqtt.Client:
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="normalno", choices=list(SCENARIOS))
    ap.add_argument("--speed", type=float, default=1.0, help="ubrzanje simulacije (1 = realno vrijeme)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--host", default=C.BROKER_HOST)
    ap.add_argument("--port", type=int, default=C.BROKER_PORT)
    ap.add_argument("--duration", type=int, default=0, help="trajanje u simuliranim sekundama (0 = beskonacno)")
    a = ap.parse_args()

    state = {"scenario": a.scenario, "reset": True}

    def on_connect(cl, userdata, flags, rc, props=None):
        cl.subscribe(C.TOPIC_CONTROL, qos=1)
        cl.publish(C.TOPIC_AVAIL, "online", qos=1, retain=True)
        print("[senzor] povezan na broker", a.host, a.port)

    def on_message(cl, userdata, msg):
        if msg.topic != C.TOPIC_CONTROL:
            return
        try:
            sc = json.loads(msg.payload)["scenario"]
            if sc in SCENARIOS:
                state.update(scenario=sc, reset=True)
                print("[senzor] novi scenarij:", sc)
        except Exception as e:
            print("[senzor] neispravna kontrolna poruka:", e)

    cl = make_client("sensor_node")
    cl.will_set(C.TOPIC_AVAIL, "offline", qos=1, retain=True)   # Last Will
    cl.on_connect, cl.on_message = on_connect, on_message
    cl.connect(a.host, a.port, keepalive=30)
    cl.loop_start()

    rng = np.random.default_rng(a.seed)
    sc = sens = None
    t = 0
    try:
        while True:
            if state["reset"]:
                sc = Scenario(state["scenario"], rng)
                sens = SensorModel(rng)
                t, state["reset"] = 0, False
            tt, ss = sc.truth(t)
            temp, smoke = sens.read(tt, ss)
            ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
            cl.publish(C.TOPIC_TEMP, json.dumps({"ts": ts, "t": t, "value": temp, "unit": "C",
                                                 "scenario": state["scenario"]}), qos=0)
            cl.publish(C.TOPIC_SMOKE, json.dumps({"ts": ts, "t": t, "value": smoke, "unit": "%/m"}), qos=0)
            t += 1
            if a.duration and t >= a.duration:
                break
            time.sleep(C.SAMPLE_PERIOD / a.speed)
    except KeyboardInterrupt:
        pass
    finally:
        cl.publish(C.TOPIC_AVAIL, "offline", qos=1, retain=True).wait_for_publish(2)
        cl.loop_stop(); cl.disconnect()


if __name__ == "__main__":
    main()
