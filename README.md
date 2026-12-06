# TrafficCast — semafoare inteligente pentru fluidizarea traficului

## Echipa

- Student 1: Avram Darius
- Student 2: Vancea Paul
- Student 3: Sima Alin

## Scenariu IoT și scop

TrafficCast simulează în [SUMO](https://sumo.dlr.de/) o intersecție cu patru
brațe, două benzi pe sens și viraje. Are **16 senzori simulați**: 8 E2 pe
intrări pentru trafic și cozi, respectiv 8 E1 pe ieșiri pentru treceri și debite.
Sunt urmărite anomalii precum oprirea unui senzor, duplicate și mesaje lipsă.

Scopul final este fluidizarea traficului prin adaptarea semafoarelor.
Procesele senzor transmit date către gateway. Semafoarele folosesc implicit
programul fix din SUMO, iar `--control adaptive` activează controlul după
numărul de vehicule staționate.

## Arhitectură

```text
SUMO → adaptor TraCI → 4 procese senzor → MQTT / Mosquitto → gateway → SQLite
                          N / E / S / W
```

Un singur adaptor distribuie citirile prin cozi locale. Procesele publică pe
topicuri separate; gateway-ul validează, deduplică și salvează. Un monitor
independent și jurnalele permit urmărirea mesajelor.
Detalii: [arhitectură](docs/arhitectura.md), [protocol](docs/protocol.md)
și [transmisie](docs/transmisie.md).

## Întrebare de cercetare

**RQ:** În ce condiții de cerere poate controlul bazat pe senzori să reducă
așteptarea și cozile față de semaforizarea fixă?

## Ipoteză

**H1:** Pentru cerere variabilă, controlul bazat pe măsurători reduce așteptarea
medie fără reducerea numărului de vehicule evacuate, comparativ cu programul fix.
Ipoteza va fi testată prin comparația dintre cele două moduri de control.

## Referință (baseline)

Programul fix SUMO: 30 s verde, 3 s galben și 2 s toate roșu pentru fiecare
axă, alternativ Nord/Sud și Est/Vest.

## Abordare propusă

La începutul fiecărui verde, controlul adaptiv însumează vehiculele staționate
pe benzile de intrare și compară cele două axe. Verdele durează 40 s când axa
care primește verde are cel puțin trei vehicule staționate în plus și 20 s
când are cel puțin trei în minus. În celelalte cazuri sau dacă o citire E2
este indisponibilă, verdele durează 30 s. Galbenul durează 3 s, iar degajarea
cu toate semafoarele pe roșu durează 2 s.

## Plan experimental

- **Date:** generate de SUMO în [7 profiluri de trafic](docs/experimente.md).
- **Variabile controlate:** rețea, cerere, seed și durată.
- **Evaluare curentă:** corespondența mesajelor citite, transmise și salvate.
- **Evaluare viitoare:** adaptiv versus fix; așteptare, cozi și vehicule evacuate.

## Tehnologii

- **Simulare:** SUMO / SUMO-GUI și TraCI.
- **Senzori și gateway:** Python >=3.11, multiprocessing.
- **Comunicație:** MQTT 3.1.1, QoS 1, Mosquitto și Eclipse Paho.
- **Stocare și teste:** SQLite, jurnale JSONL și pytest.

## Pornire

Instalare: **[ghid Windows/Linux](docs/pornire.md)**.
După configurare, din rădăcina proiectului, cu Mosquitto pornit:

Windows — PowerShell:

```powershell
.\.venv\Scripts\python.exe -m trafficcast demo --external-broker --gui --steps 120 --pace 1
```

Linux — Bash:

```bash
.venv/bin/python -m trafficcast demo --external-broker --gui --steps 120 --pace 1
```

Fără broker activ, omite `--external-broker`. Pentru trafic continuu,
înlocuiește `--steps 120` cu `--continuous`; oprire cu Ctrl+C.
Datele și jurnalele sunt în `data/runtime/`.
Adaugă `--control adaptive` la `demo` sau `run` pentru a regla verdele după
cozi. Fiecare decizie apare în jurnalul sursei ca `TLS_DECISION`.

## Rezultate curente

Ultima verificare: **68 de teste trecute**. În modul fix, 120 de pași produc
**480 de măsurători**, verificate până în SQLite. Testele modului adaptiv
verifică în SUMO duratele verdelui și tranzițiile între faze.
Vezi și [verificările anterioare](docs/verificare.md).
Comparația adaptiv/fix nu a fost încă realizată.

## Limitări

Traficul este integral simulat, fără pietoni. E2 observă numai 150 m.
Nu există recuperare offline garantată sau retenție automată a datelor.

## Bibliografie

- [SUMO și TraCI](https://sumo.dlr.de/docs/TraCI/Interfacing_TraCI_from_Python.html)
- [Detectoare E2](https://sumo.dlr.de/docs/Simulation/Output/Lanearea_Detectors_(E2).html) și [E1](https://sumo.dlr.de/docs/Simulation/Output/Induction_Loops_Detectors_(E1).html)
- [Semaforizarea în SUMO](https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html)
- [Eclipse Paho MQTT Python](https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html) și [Mosquitto](https://mosquitto.org/)
