import csv
import os
import time


def create_log_file():
    """Create a new CSV file for this session and return (file, writer)."""
    os.makedirs("data", exist_ok=True)
    path = f"data/session_{time.strftime('%Y-%m-%d_%H-%M-%S')}.csv"
    f = open(path, "w", newline="", encoding="utf-8")
    writer = csv.writer(f)
    writer.writerow(["timestamp", "distance", "max", "min", "state", "event"])
    print("Logging to", path)
    return f, writer


def write_row(writer, t, distance, dist_max, dist_min, state, event):
    writer.writerow([t, distance, dist_max, dist_min, state, event or ""])
