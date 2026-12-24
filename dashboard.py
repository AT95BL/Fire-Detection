"""Streamlit nadzorna tabla: prikaz stanja (normalno / upozorenje / alarm), grafikona
mjerenja u realnom vremenu, dnevnika dogadjaja i izbor scenarija.

Pokretanje:  streamlit run dashboard.py
"""
import json
import threading
from collections import deque

import pandas as pd
import paho.mqtt.client as mqtt
import streamlit as st

import config as C
from simulator import SCENARIOS

st.set_page_config(page_title="Detekcija pozara", page_icon="🔥", layout="wide")


@st.cache_resource
def get_store():
    """Jedan MQTT klijent i zajednicki bafer podataka za sve sesije."""
    store = {"lock": threading.Lock(), "hist": deque(maxlen=600), "events": deque(maxlen=50),
             "alarm": "OFF", "avail": "?", "last_state": None, "connected": False}

    def on_connect(cl, userdata, flags, rc, props=None):
        store["connected"] = (rc == 0)
        cl.subscribe([(C.TOPIC_STATUS, 1), (C.TOPIC_ALARM, 1), (C.TOPIC_AVAIL, 1)])

    def on_message(cl, userdata, msg):
        with store["lock"]:
            if msg.topic == C.TOPIC_STATUS:
                try:
                    d = json.loads(msg.payload)
                except ValueError:
                    return
                store["hist"].append(d)
                if d["state"] != store["last_state"]:
                    store["events"].appendleft({"ts": d["ts"][11:19], "t [s]": d["t"],
                                                "stanje": d["state"], "razlog": d["reason"]})
                    store["last_state"] = d["state"]
            elif msg.topic == C.TOPIC_ALARM:
                store["alarm"] = msg.payload.decode()
            else:
                store["avail"] = msg.payload.decode()

    cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="streamlit_dashboard")
    cl.on_connect, cl.on_message = on_connect, on_message
    try:
        cl.connect(C.BROKER_HOST, C.BROKER_PORT, keepalive=30)
        cl.loop_start()
    except OSError:
        pass
    store["client"] = cl
    return store


store = get_store()

st.title("🔥 Inteligentni sistem za detekciju požara")
st.caption(f"MQTT broker: {C.BROKER_HOST}:{C.BROKER_PORT} · zona: {C.ZONE}")

with st.sidebar:
    st.header("Upravljanje simulacijom")
    sc = st.selectbox("Scenarij", list(SCENARIOS), format_func=lambda k: SCENARIOS[k])
    if st.button("Pokreni scenarij", width="stretch"):
        store["client"].publish(C.TOPIC_CONTROL, json.dumps({"scenario": sc}), qos=1)
        with store["lock"]:
            store["hist"].clear(); store["events"].clear(); store["last_state"] = None
        st.success(f"Poslan scenarij: {sc}")
    st.divider()
    st.write("Veza s brokerom:", "✅ povezan" if store["connected"] else "❌ nije povezan")


@st.fragment(run_every=1)
def live():
    with store["lock"]:
        hist = list(store["hist"]); events = list(store["events"])
        alarm, avail = store["alarm"], store["avail"]
    if not hist:
        st.info("Čekam podatke... pokrenite sensor_node.py i processing_node.py.")
        return
    cur = hist[-1]
    color = {"NORMALNO": "#2e7d32", "UPOZORENJE": "#f9a825", "ALARM": "#c62828"}[cur["state"]]
    icon = {"NORMALNO": "✅", "UPOZORENJE": "⚠️", "ALARM": "🚨"}[cur["state"]]
    st.markdown(
        f"<div style='background:{color};color:white;padding:18px;border-radius:10px;"
        f"font-size:32px;font-weight:700;text-align:center'>{icon} {cur['state']}</div>",
        unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temperatura", f"{cur['temp_f']:.1f} °C", f"{cur['temp'] - cur['temp_f']:+.1f} (sirovo−filtr.)")
    c2.metric("Dim", f"{cur['smoke_f']:.2f} %/m")
    c3.metric("Porast temperature", f"{cur['ror']:.1f} K/min")
    c4.metric("Virtualni alarm", "🔊 SIRENA ON" if alarm == "ON" else "🔇 OFF")
    st.caption(f"Razlog: {cur['reason']} · simulirano vrijeme: {cur['t']} s · "
               f"senzorski čvor: {avail} · scenarij: {cur['scenario']}")

    df = pd.DataFrame(hist).set_index("t")
    g1, g2 = st.columns(2)
    g1.subheader("Temperatura (°C)")
    g1.line_chart(df[["temp", "temp_f"]].rename(columns={"temp": "izmjereno", "temp_f": "filtrirano"}))
    g2.subheader("Koncentracija dima (%/m)")
    g2.line_chart(df[["smoke", "smoke_f"]].rename(columns={"smoke": "izmjereno", "smoke_f": "filtrirano"}))
    st.subheader("Dnevnik promjena stanja")
    st.dataframe(pd.DataFrame(events), width="stretch", hide_index=True)


live()
