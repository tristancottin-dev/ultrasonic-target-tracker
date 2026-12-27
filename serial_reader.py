import time

import serial


def open_port(port, baudrate):
    """Open the serial link to the Arduino and wait for the board to boot."""
    arduino = serial.Serial(port, baudrate, timeout=0.1)
    # Opening the port resets the Uno, so give it time to restart,
    # then drop whatever piled up in the buffer meanwhile.
    time.sleep(2.5)
    arduino.reset_input_buffer()
    return arduino


def read_measurement(arduino):
    """Read one line from the Arduino.

    Returns (distance, dist_max, dist_min) for a data frame "D,<d>,<max>,<min>",
    or None for anything else (empty line, command reply, truncated frame).
    """
    line = arduino.readline().decode(errors="ignore").strip()
    if not line:
        return None

    if line.startswith("D,"):
        fields = line.split(",")
        try:
            distance = int(fields[1])
            dist_max = int(fields[2])
            dist_min = int(fields[3])
        except (ValueError, IndexError):
            # The first frame after a reset is often cut in half.
            return None
        return distance, dist_max, dist_min

    if line.startswith("OK") or line.startswith("ERR"):
        print(line)
    return None
