"""Real-time desktop interface for the ultrasonic target tracker."""
import sys
import time
from collections import deque

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from detector import Detector
from lcd_display import show_on_lcd
from logger import create_log_file, write_row
from serial_reader import open_port, read_measurement

PORT = "/dev/cu.usbmodem101"   # check with `ls /dev/cu.*`
BAUDRATE = 9600
PLOT_WINDOW = 10               # seconds visible on the plot
ALERT_DURATION = 2.0           # seconds an alert stays on the LCD

ALERT_TEXT = {"FOCUS_LOST": "NO FOCUS", "TARGET_LOST": "LOST"}
STATE_COLORS = {"TRACKING": "#0aac23", "SUSPECT": "#f2a600", "LOST": "#dc3c3d"}
CURVE_COLOR = "#257de0"
ALERT_COLOR = "#dc3c3d"
NOISE_COLOR = "#f2a600"


class TrackerWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ultrasonic Target Tracker")
        self.resize(1100, 650)

        self.arduino = open_port(PORT, BAUDRATE)
        self.log_file, self.writer = create_log_file()
        self.det = Detector()

        self.t0 = time.time()
        self.times = deque()
        self.distances = deque()
        self.recent = deque()     # timestamps of the last second, for the rate display
        self.markers = []         # (relative time, plot item) for event lines
        self.alert_count = 0
        self.sample_count = 0

        self.lcd_text = None
        self.alert_until = 0
        self.last_lcd_send = 0

        self.paused = False

        self._build_ui()

        # Poll the serial port without ever blocking the event loop.
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.poll_serial)
        self.timer.start(20)

    # ---------------------------------------------------------------- UI

    def _build_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QHBoxLayout(central)

        pg.setConfigOptions(antialias=True)
        self.plot = pg.PlotWidget()
        self.plot.setBackground("w")
        self.plot.setLabel("left", "Distance", units="cm")
        self.plot.setLabel("bottom", "Time", units="s")
        self.plot.setYRange(0, 200)
        self.plot.showGrid(y=True, alpha=0.25)
        self.curve = self.plot.plot(pen=pg.mkPen(CURVE_COLOR, width=2))

        dashed = pg.mkPen("#878787", width=1.5, style=QtCore.Qt.PenStyle.DashLine)
        label_opts = {"position": 0.95, "color": "#666"}
        self.max_line = pg.InfiniteLine(angle=0, pen=dashed, label="max", labelOpts=label_opts)
        self.min_line = pg.InfiniteLine(angle=0, pen=dashed, label="min", labelOpts=label_opts)
        self.plot.addItem(self.max_line)
        self.plot.addItem(self.min_line)
        layout.addWidget(self.plot, stretch=3)

        side = QtWidgets.QVBoxLayout()
        layout.addLayout(side, stretch=1)

        self.distance_label = QtWidgets.QLabel("-- cm")
        self.distance_label.setStyleSheet("font-size: 40px; font-weight: 500;")
        side.addWidget(self._caption("Distance"))
        side.addWidget(self.distance_label)

        self.state_label = QtWidgets.QLabel()
        self.state_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self._caption("Detector state"))
        side.addWidget(self.state_label)
        self._show_state("TRACKING")

        self.stats_label = QtWidgets.QLabel("Alerts: 0\nSamples: 0\nRate: -- Hz")
        self.stats_label.setStyleSheet("font-size: 14px;")
        side.addWidget(self.stats_label)

        settings = QtWidgets.QGroupBox("Arduino settings")
        form = QtWidgets.QFormLayout(settings)
        self.max_spin = QtWidgets.QSpinBox()
        self.max_spin.setRange(15, 400)
        self.max_spin.setValue(100)
        self.max_spin.setSuffix(" cm")
        self.min_spin = QtWidgets.QSpinBox()
        self.min_spin.setRange(2, 100)
        self.min_spin.setValue(10)
        self.min_spin.setSuffix(" cm")
        send_button = QtWidgets.QPushButton("Send")
        send_button.clicked.connect(self.send_settings)
        form.addRow("Beeping starts at", self.max_spin)
        form.addRow("Continuous beep at", self.min_spin)
        form.addRow(send_button)
        side.addWidget(settings)

        self.pause_button = QtWidgets.QPushButton("Pause")
        self.pause_button.clicked.connect(self.toggle_pause)
        side.addWidget(self.pause_button)

        side.addWidget(self._caption("Event log"))
        self.event_log = QtWidgets.QListWidget()
        self.event_log.setStyleSheet("font-family: Menlo, monospace; font-size: 12px;")
        side.addWidget(self.event_log, stretch=1)

    def _caption(self, text):
        label = QtWidgets.QLabel(text)
        label.setStyleSheet("color: #666; font-size: 12px; margin-top: 8px;")
        return label

    def _show_state(self, state):
        color = STATE_COLORS.get(state, "#666")
        self.state_label.setText(state)
        self.state_label.setStyleSheet(
            f"font-size: 22px; font-weight: 500; color: white; "
            f"background: {color}; border-radius: 6px; padding: 8px;"
        )

    # -------------------------------------------------------------- Data

    def poll_serial(self):
        while self.arduino.in_waiting:
            result = read_measurement(self.arduino)
            if result is not None:
                self.handle_measurement(*result)
        if not self.paused:
            self.refresh_plot()

    def handle_measurement(self, distance, dist_max, dist_min):
        t = time.time()
        rel = t - self.t0
        self.sample_count += 1
        self.recent.append(t)

        event = self.det.update(t, distance)
        write_row(self.writer, t, distance, dist_max, dist_min, self.det.state, event)

        # NaN leaves a gap in the curve instead of plotting -1 for "no echo".
        self.times.append(rel)
        self.distances.append(distance if distance >= 0 else np.nan)
        while self.times and self.times[0] < rel - PLOT_WINDOW:
            self.times.popleft()
            self.distances.popleft()
        while self.recent and self.recent[0] < t - 1:
            self.recent.popleft()

        self.max_line.setValue(dist_max)
        self.min_line.setValue(dist_min)

        if event:
            self.log_event(rel, event)

        self.distance_label.setText("no echo" if distance < 0 else f"{distance} cm")
        self._show_state(self.det.state)
        self.stats_label.setText(
            f"Alerts: {self.alert_count}\n"
            f"Samples: {self.sample_count}\n"
            f"Rate: {len(self.recent)} Hz"
        )

        self.update_lcd(t, event)

    def log_event(self, rel, event):
        self.event_log.insertItem(0, f"{time.strftime('%H:%M:%S')}  {event}")
        while self.event_log.count() > 200:
            self.event_log.takeItem(self.event_log.count() - 1)

        if event in ALERT_TEXT:
            self.alert_count += 1
            line = pg.InfiniteLine(pos=rel, angle=90, pen=pg.mkPen(ALERT_COLOR, width=2))
        elif event == "NOISE":
            pen = pg.mkPen(NOISE_COLOR, width=1, style=QtCore.Qt.PenStyle.DotLine)
            line = pg.InfiniteLine(pos=rel, angle=90, pen=pen)
        else:
            return
        self.plot.addItem(line)
        self.markers.append((rel, line))

    def update_lcd(self, t, event):
        if event in ALERT_TEXT:
            text = ALERT_TEXT[event]
            self.alert_until = t + ALERT_DURATION
        elif t >= self.alert_until:
            text = self.det.state
        else:
            text = self.lcd_text

        # Resend once per second even if nothing changed, in case a command was lost.
        if text != self.lcd_text or t - self.last_lcd_send > 1.0:
            show_on_lcd(self.arduino, text)
            self.lcd_text = text
            self.last_lcd_send = t

    def refresh_plot(self):
        if not self.times:
            return
        now = self.times[-1]
        self.curve.setData(np.array(self.times), np.array(self.distances), connect="finite")
        self.plot.setXRange(now - PLOT_WINDOW, now, padding=0)

        # Drop event lines that have scrolled out of view.
        kept = []
        for rel, line in self.markers:
            if rel < now - PLOT_WINDOW:
                self.plot.removeItem(line)
            else:
                kept.append((rel, line))
        self.markers = kept

    # ----------------------------------------------------------- Actions

    def send_settings(self):
        self.arduino.write(f"MAX {self.max_spin.value()}\n".encode("ascii"))
        self.arduino.write(f"MIN {self.min_spin.value()}\n".encode("ascii"))
        self.event_log.insertItem(0, f"{time.strftime('%H:%M:%S')}  settings sent")

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.setText("Resume" if self.paused else "Pause")

    def closeEvent(self, event):
        self.timer.stop()
        self.log_file.close()
        self.arduino.close()
        print(f"Session ended: {self.sample_count} samples, {self.alert_count} alerts")
        event.accept()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = TrackerWindow()
    window.show()
    sys.exit(app.exec())
