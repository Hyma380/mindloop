"""Pulse engine: composes and delivers hourly status reports."""
import getpass
import subprocess
import webbrowser
import urllib.parse
import uuid
from datetime import datetime, timedelta

from . import storage
from .models import EntryStatus, DeadlineHealth, PulseReport, today_key


def compose(window_start: datetime, manager_name: str = "") -> PulseReport:
    now = datetime.now()
    entries = storage.get_entries()
    deadlines = storage.get_deadlines()

    completed, in_progress = [], []
    for e in entries:
        updated = datetime.fromisoformat(e.updated_at)
        if e.status == EntryStatus.DONE.value and updated >= window_start:
            completed.append(f"✅ {e.title}")
        elif e.status == EntryStatus.WIP.value:
            in_progress.append(f"🔄 {e.title}")

    pending = [
        i.text for i in storage.get_plan().items if not i.done
    ]
    pending_lines

> ⚠️ The response reached the length limit. Reply **continue** to get the rest.
