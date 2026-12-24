# Inteligentni sistem za detekciju pozara (IoT, Python + Mosquitto + Streamlit)

Instalacija: `pip install -r requirements.txt`  (Mosquitto: https://mosquitto.org/download/)

Pokretanje (svaka komanda u zasebnom terminalu):
1. `mosquitto -c mosquitto.conf`
2. `python processing_node.py`
3. `python virtual_alarm.py`
4. `streamlit run dashboard.py`
5. `python sensor_node.py --scenario plamteci --speed 5`   (scenariji: normalno, kuvanje, tinjajuci, plamteci)

Scenarij se moze mijenjati i sa nadzorne table (bocni meni).
Offline poredjenje algoritama (tabele + grafici u results/): `python run_scenarios.py 500`
Analiza osjetljivosti: `python sensitivity.py 150`
