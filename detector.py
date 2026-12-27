from collections import deque
from statistics import median


class Detector:
    """Flags when the sensor stops looking at the same object.

    Each new distance is compared with the median of the last accepted values.
    A jump that would require an implausible speed is first marked as SUSPECT;
    it only becomes a FOCUS_LOST event if the next readings stay at the new
    distance. Otherwise it was a missed echo and is reported as NOISE.

    States: TRACKING, SUSPECT, LOST.
    Events returned by update(): None, SUSPECT, NOISE, FOCUS_LOST,
    TARGET_LOST, NEW_TARGET.
    """

    def __init__(self, max_speed=400, min_jump=15, n_confirm=3, n_missing=5,
                 window=5, tolerance=10):
        self.max_speed = max_speed    # cm/s, faster than this is not a real movement
        self.min_jump = min_jump      # cm, smaller jumps are just sensor jitter
        self.n_confirm = n_confirm    # readings needed to confirm a new target
        self.n_missing = n_missing    # consecutive "no echo" before TARGET_LOST
        self.tolerance = tolerance    # cm, how close suspect readings must be to each other

        self.state = "TRACKING"
        self.history = deque(maxlen=window)
        self.t_prev = None
        self.candidate = None
        self.n_candidate = 0
        self.missing_count = 0

    def update(self, t, distance):
        """Feed one reading (t in seconds, distance in cm, -1 = no echo)."""
        if distance < 0:
            self.missing_count += 1
            if self.missing_count == self.n_missing:
                self.state = "LOST"
                return "TARGET_LOST"
            return None

        if self.state == "LOST" or not self.history:
            was_lost = self.state == "LOST"
            self._reset(t, distance)
            return "NEW_TARGET" if was_lost else None

        self.missing_count = 0

        reference = median(self.history)
        jump = abs(distance - reference)
        dt = max(t - self.t_prev, 1e-3)   # avoid dividing by ~0 on bursts of frames
        speed = jump / dt
        self.t_prev = t

        if speed > self.max_speed and jump > self.min_jump:
            if self.state == "SUSPECT" and abs(distance - self.candidate) <= self.tolerance:
                self.n_candidate += 1
            else:
                self.state = "SUSPECT"
                self.n_candidate = 1
            self.candidate = distance

            if self.n_candidate >= self.n_confirm:
                self._reset(t, distance)
                return "FOCUS_LOST"
            return "SUSPECT"

        # Back to a plausible value: a pending suspicion was only an outlier.
        event = "NOISE" if self.state == "SUSPECT" else None
        self.state = "TRACKING"
        self.candidate = None
        self.n_candidate = 0
        self.history.append(distance)
        return event

    def _reset(self, t, distance):
        """Start tracking a new target from this reading."""
        self.history.clear()
        self.history.append(distance)
        self.t_prev = t
        self.state = "TRACKING"
        self.candidate = None
        self.n_candidate = 0
        self.missing_count = 0


if __name__ == "__main__":
    # Quick check: an outlier, a real target change, a dropout, then a new target.
    det = Detector()
    readings = [50, 51, 50, 52, 51, 130, 51, 50,
                120, 121, 120, 119, -1, -1, -1, -1, -1, 80, 81]
    for i, d in enumerate(readings):
        t = i * 0.05
        event = det.update(t, d)
        print(f"t={t:.2f}s  d={d:4} cm  state={det.state:8}  {event or ''}")
