"""Virtualni alarm: pretplacen na temu alarma i statusa; ispisuje stanje u konzoli
(i oglasava zvucni signal terminala kada je alarm ukljucen)."""
import argparse, json
import paho.mqtt.client as mqtt

import config as C

COL = {"NORMALNO": "\033[92m", "UPOZORENJE": "\033[93m", "ALARM": "\033[91m"}
END = "\033[0m"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=C.BROKER_HOST)
    ap.add_argument("--port", type=int, default=C.BROKER_PORT)
    a = ap.parse_args()
    cur = {"s": None}

    def on_connect(cl, userdata, flags, rc, props=None):
        cl.subscribe([(C.TOPIC_ALARM, 1), (C.TOPIC_STATUS, 1)])
        print("[alarm] virtualni alarm aktivan")

    def on_message(cl, userdata, msg):
        if msg.topic == C.TOPIC_ALARM:
            if msg.payload.decode() == "ON":
                print(f"{COL['ALARM']}\a*** SIRENA UKLJUCENA *** (pozar detektovan){END}")
            else:
                print("[alarm] sirena iskljucena")
        else:
            try:
                d = json.loads(msg.payload)
            except ValueError:
                return
            if d["state"] != cur["s"]:
                cur["s"] = d["state"]
                print(f"{COL[d['state']]}[status] {d['state']:<10} T={d['temp_f']}°C "
                      f"dim={d['smoke_f']} %/m  ROR={d['ror']} K/min{END}")

    cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="virtual_alarm")
    cl.on_connect, cl.on_message = on_connect, on_message
    cl.connect(a.host, a.port, keepalive=30)
    try:
        cl.loop_forever()
    except KeyboardInterrupt:
        cl.disconnect()


if __name__ == "__main__":
    main()
