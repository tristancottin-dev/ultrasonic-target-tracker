# Ultrasonic Target Tracker

![Arduino](https://img.shields.io/badge/Arduino-C%2B%2B-00979D?logo=arduino&logoColor=white)
![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![pyqtgraph](https://img.shields.io/badge/GUI-pyqtgraph-41CD52)

An end-to-end sensing pipeline built around a low-cost HC-SR04 ultrasonic sensor: non-blocking Arduino firmware, a bidirectional serial protocol, and a Python back-end that logs every measurement and detects, in real time, when the sensor loses its target or locks onto a different object.

<p align="center">
  <img src="docs/preview.jpeg" alt="Hardware setup" width="600">
</p>

## Highlights

- **Non-blocking firmware**: distance measurement, proximity buzzer, LED and LCD feedback, all scheduled with `millis()`.
- **Bidirectional serial protocol**: data frames (`D,distance,max,min`) and runtime commands (`MAX`, `MIN`, `FREQ`, `LCD`) with `OK` / `ERR` acknowledgements.
- **Target-change detection**: a state machine comparing each measurement with a rolling median. Implausible jumps must be confirmed over several samples before a focus-loss alert; isolated outliers are filtered as noise.
- **Real-time interface**: live distance plot with thresholds and event markers, detector state, event log, and controls to retune the Arduino.
- **Timestamped CSV logging**: one file per session, with the detector state and events.

## Hardware

| Component | Notes |
|---|---|
| Arduino Uno | 5 V board |
| HC-SR04 | Ultrasonic sensor, 2 cm – 4 m, ~15° beam |
| LCD 1602 | Parallel, 4-bit mode, 10 kΩ potentiometer for contrast |
| Passive buzzer | With a 100 Ω resistor |
| Red LED | With a 220 Ω resistor |

## Wiring

| Arduino pin | Connected to |
|---|---|
| 7 | HC-SR04 Trig |
| 8 | HC-SR04 Echo |
| 13 | LED (via 220 Ω) |
| A5 | Buzzer + (via 100 Ω) |
| 12, 11 | LCD RS, E |
| 5, 4, 3, 2 | LCD D4, D5, D6, D7 |
| 5V / GND | Sensor, LCD, potentiometer (LCD RW to GND, V0 to the potentiometer wiper) |

## Tech stack

C++ (Arduino) · Python · pyserial · pyqtgraph / PyQt6 · NumPy