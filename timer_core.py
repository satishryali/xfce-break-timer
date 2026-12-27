"""Work and break countdowns, independent of the GTK interface."""

from math import ceil
from time import monotonic


WORK_SECONDS = 30 * 60
BREAK_SECONDS = 5 * 60


class Timer:
    def __init__(self, work_seconds=WORK_SECONDS, break_seconds=BREAK_SECONDS, clock=monotonic):
        self.work_seconds = work_seconds
        self.break_seconds = break_seconds
        self.clock = clock
        self.completed_work = False
        self._start_countdown("WORK", work_seconds)

    @property
    def time_text(self):
        minutes, seconds = divmod(ceil(self.remaining), 60)
        return f"{minutes:02d}:{seconds:02d}"

    @property
    def can_control_work(self):
        return self.state in ("WORK", "PAUSED")

    def _start_countdown(self, state, seconds):
        self.state = state
        self.remaining = seconds
        self.deadline = self.clock() + seconds

    def toggle_pause(self):
        if self.state == "WORK":
            self.tick()
            if self.state == "WORK":
                self.state = "PAUSED"
        elif self.state == "PAUSED":
            self._start_countdown("WORK", self.remaining)

    def reset(self):
        if self.can_control_work:
            self._start_countdown("WORK", self.work_seconds)

    def start_break(self, completed_work=False):
        if self.can_control_work:
            self.completed_work = completed_work
            self._start_countdown("BREAK", self.break_seconds)

    def resume_work(self):
        if self.state == "WAITING":
            self.completed_work = False
            self._start_countdown("WORK", self.work_seconds)

    def tick(self):
        if self.state not in ("WORK", "BREAK"):
            return
        self.remaining = max(0, self.deadline - self.clock())
        if self.remaining > 0:
            return
        if self.state == "WORK":
            self.start_break(completed_work=True)
        else:
            self.state = "WAITING"
