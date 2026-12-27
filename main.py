"""Terminal-only version: reads the sensor, logs to CSV and drives the LCD,
without the GUI. Stop with Ctrl+C."""
import time

from detector import Detector
from lcd_display import show_on_lcd
from logger import create_log_file, write_row
from serial_reader import open_port, read_measurement

PORT = "/dev/cu.usbmodem101"   # check with `ls /dev/cu.*`
BAUDRATE = 9600
ALERT_DURATION = 2.0           # seconds an alert stays on the LCD

ALERT_TEXT = {
    "FOCUS_LOST": "NO FOCUS",
    "TARGET_LOST": "LOST",
}

arduino = open_port(PORT, BAUDRATE)
det = Detector()
f, writer = create_log_file()

measurements = []
lcd_text = None
alert_until = 0

print("Reading... (Ctrl+C to stop)")

try:
    while True:
        result = read_measurement(arduino)
        if result is None:
            continue

        distance, dist_max, dist_min = result
        t = time.time()
        measurements.append(distance)

        event = det.update(t, distance)
        write_row(writer, t, distance, dist_max, dist_min, det.state, event)

        if distance < 0:
            print("no echo", event or "")
        else:
            print(distance, event or "")

        # Alerts are short events, so keep them on screen for a moment
        # instead of switching straight back to the state.
        if event in ALERT_TEXT:
            text = ALERT_TEXT[event]
            alert_until = t + ALERT_DURATION
        elif t >= alert_until:
            text = det.state
        else:
            text = lcd_text

        if text != lcd_text:
            show_on_lcd(arduino, text)
            lcd_text = text

except KeyboardInterrupt:
    print("Measurements:", len(measurements))
    f.close()
    arduino.close()
