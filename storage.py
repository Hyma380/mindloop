"""JSON-file persistence. One file per collection in ~/.mindloop/."""
import json
import os
import uuid
from pathlib import Path
from typing import Any, Dict

from .models import (
    TimelineEntry, DailyPlan, Deadline, ChainedTask, PulseReport, today_key,
)

DATA_DIR = Path.home() / ".mindloop"


class Store:
    """Generic JSON store: data/{name}.json holds a dict id→object."""

    def __init__(self, name: str):
        DATA_DIR.mkdir(exist_ok=True)
        self.path = DATA_DIR / f"{name}.json"
        self.data: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = {}

    def save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def put(self, obj_id: str, obj: dict) -> None:
        self.data[obj_id] = obj
        self.save()

    def get(self, obj_id: str) -> Optional[dict]:
        return self.data.get(obj_id)

    def delete(self, obj_id: str) -> None:
        self.data.pop(obj_id, None)
        self.save()

    def all(self) -> Dict[str, Any]:
        return self.data


def new_id() -> str:
    return uuid.uuid4().hex[:12]


# --- Collection accessors (module-level singletons) ---

_entries = Store("entries")
_plans = Store("plans")
_deadlines = Store("deadlines")
_chains = Store("chains")
_pulses = Store("pulses")
_settings = Store("settings")


# --- Settings ---

DEFAULT_SETTINGS = {
    "manager_name": "",
    "manager_contact": "",
    "manager_channel": "copy",       # copy | email | whatsapp | telegram
    "pulse_enabled": True,
    "pulse_interval_hours": 2,
    "workday_start_hour": 9,
    "workday_end_hour": 18,
    "last_pulse_sent_at": None,
}


def get_settings() -> dict:
    s = dict(DEFAULT_SETTINGS)
    s.update(_settings.data.get("app", {}))
    return s


def save_settings(s: dict) -> None:
    _settings.put("app", s)


# --- Entries ---

def add_entry(title: str, note: str = "") -> TimelineEntry:
    e = TimelineEntry(id=new_id(), title=title, note=note)
    _entries.put(e.id, e.to_dict())
    return e


def get_entries() -> list:
    return sorted(
        (TimelineEntry.from_dict(v) for v in _entries.all().values()),
        key=lambda e: e.created_at,
    )


def update_entry(entry: TimelineEntry) -> None:
    entry.updated_at = TimelineEntry.updated_at.__defaults__  # noop guard
    from .models import now_iso
    entry.updated_at = now_iso()
    _entries.put(entry.id, entry.to_dict())


# --- Daily plan ---

def get_plan(dk: str = None) -> DailyPlan:
    dk = dk or today_key()
    raw = _plans.get(dk)
    if raw:
        return DailyPlan.from_dict(raw)
    return DailyPlan(date_key=dk, items=[])


def save_plan(plan: DailyPlan) -> None:
    _plans.put(plan.date_key, plan.to_dict())


def yesterday_leftovers() -> list:
    """Pending items from previous plans (any earlier date, newest first)."""
    dk = today_key()
    leftovers = []
    for key in sorted(_plans.all().keys(), reverse=True):
        if key >= dk:
            continue
        plan = DailyPlan.from_dict(_plans.all()[key])
        for item in plan.items:
            if not item.done:
                leftovers.append(item)
        if leftovers:
            break  # only most recent past plan
    return leftovers


# --- Deadlines ---

def add_deadline(title: str, due_date: str, target: int) -> Deadline:
    d = Deadline(id=new_id(), title=title, due_date=due_date, target_count=target)
    _deadlines.put(d.id, d.to_dict())
    return d


def get_deadlines() -> list:
    return [Deadline.from_dict(v) for v in _deadlines.all().values()]


def save_deadline(d: Deadline) -> None:
    _deadlines.put(d.id, d.to_dict())


# --- Chained tasks ---

def add_chain(title: str, step_titles: list) -> ChainedTask:
    from .models import ChainedStep
    c = ChainedTask(
        id=new_id(), title=title,
        steps=[ChainedStep(title=t) for t in step_titles],
    )
    _chains.put(c.id, c.to_dict())
    return c


def get_chains() -> list:
    return [ChainedTask.from_dict(v) for v in _chains.all().values()]


def save_chain(c: ChainedTask) -> None:
    _chains.put(c.id, c.to_dict())


# --- Pulse archive ---

def save_pulse(report) -> None:
    _pulses.put(report.id, report.to_dict())


def get_pulses() -> list:
    return sorted(
        (PulseReport.from_dict(v) for v in _pulses.all().values()),
        key=lambda p: p.generated_at,
    )


# --- Backup ---

def export_all(path: str) -> None:
    bundle = {
        "entries": _entries.all(),
        "plans": _plans.all(),
        "deadlines": _deadlines.all(),
        "chains": _chains.all(),
        "pulses": _pulses.all(),
        "settings": _settings.all(),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2, ensure_ascii=False)
