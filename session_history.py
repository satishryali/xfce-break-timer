"""Daily work-session totals and migration from the standalone timer."""

import json
import os
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory


def read_history(path):
    try:
        history = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(history, dict):
        return {}
    return {
        day: count for day, count in history.items()
        if type(count) is int and count >= 0
    }


def read_legacy_history(home):
    history = read_history(home / ".break_history.json")
    try:
        raw = (home / ".break_sessions.txt").read_text(encoding="utf-8")
        day, count = raw.strip().split(",")
        day = date.fromisoformat(day).isoformat()
        count = int(count)
    except (OSError, ValueError):
        return history
    if count >= 0:
        history.setdefault(day, count)
    return history


class SessionHistory:
    def __init__(self, test_mode=False):
        self.path = None
        self.days = {}
        if not test_mode:
            home = Path.home()
            state_home = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state")
            self.path = state_home / "xfce-break-timer/history.json"
            self.days = (
                read_history(self.path) if self.path.exists() else read_legacy_history(home)
            )
        self.today = date.today().isoformat()
        self.days.setdefault(self.today, 0)
        self.save()

    @property
    def today_count(self):
        return self.days[self.today]

    def save(self):
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with TemporaryDirectory(prefix=".history-", dir=self.path.parent) as folder:
                temp_path = Path(folder) / self.path.name
                temp_path.write_text(
                    json.dumps(self.days, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                temp_path.replace(self.path)
        except OSError as error:
            print(f"Could not save session history: {error}", file=sys.stderr)

    def roll_over_day(self):
        today = date.today().isoformat()
        if self.today == today:
            return False
        self.today = today
        self.days.setdefault(today, 0)
        self.save()
        return True

    def record_completed_session(self):
        self.days[self.today] += 1
        self.save()
