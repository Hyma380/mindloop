"""All data models. Pure stdlib, JSON-serializable."""
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from enum import Enum
from typing import Optional


class EntryStatus(Enum):
    PENDING = "pending"
    WIP = "wip"
    DONE = "done"


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today_key(d: Optional[date] = None) -> str:
    d = d or date.today()
    return d.isoformat()


@dataclass
class TimelineEntry:
    id: str
    title: str
    note: str = ""
    status: str = EntryStatus.PENDING.value
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "TimelineEntry":
        return cls(**d)

    def cycle(self) -> None:
        """pending → wip → done → pending"""
        order = [s.value for s in EntryStatus]
        i = order.index(self.status)
        self.status = order[(i + 1) % len(order)]
        self.updated_at = now_iso()


@dataclass
class PlanItem:
    text: str
    done: bool = False
    carried: bool = False   # True if carried over from yesterday


@dataclass
class DailyPlan:
    date_key: str
    items: list = field(default_factory=list)   # list[PlanItem]

    def to_dict(self) -> dict:
        return {
            "date_key": self.date_key,
            "items": [asdict(i) for i in self.items],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DailyPlan":
        return cls(
            date_key=d["date_key"],
            items=[PlanItem(**i) for i in d.get("items", [])],
        )


class DeadlineHealth(Enum):
    GREEN = "🟢"
    AMBER = "🟡"
    RED = "🔴"


@dataclass
class Deadline:
    id: str
    title: str
    due_date: str            # ISO date
    target_count: int
    done_count: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Deadline":
        return cls(**d)

    # --- health engine ---
    def days_left(self) -> int:
        due = date.fromisoformat(self.due_date)
        return (due - date.today()).days

    def remaining(self) -> int:
        return max(0, self.target_count - self.done_count)

    def required_per_day(self) -> float:
        days = self.days_left()
        if days <= 0:
            return float(self.remaining())
        return self.remaining() / days

    def health(self) -> DeadlineHealth:
        days = self.days_left()
        if self.remaining() == 0:
            return DeadlineHealth.GREEN
        if days < 0:
            return DeadlineHealth.RED
        if days == 0:
            return DeadlineHealth.AMBER
        pace = self.required_per_day()
        if pace > 5:
            return DeadlineHealth.RED
        if pace > 2:
            return DeadlineHealth.AMBER
        return DeadlineHealth.GREEN


@dataclass
class ChainedStep:
    title: str
    done: bool = False


@dataclass
class ChainedTask:
    id: str
    title: str
    steps: list = field(default_factory=list)   # list[ChainedStep]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "steps": [asdict(s) for s in self.steps],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ChainedTask":
        return cls(
            id=d["id"],
            title=d["title"],
            steps=[ChainedStep(**s) for s in d.get("steps", [])],
        )

    def current_step(self) -> Optional[ChainedStep]:
        for s in self.steps:
            if not s.done:
                return s
        return None

    def is_complete(self) -> bool:
        return all(s.done for s in self.steps)


@dataclass
class PulseReport:
    id: str
    generated_at: str
    window_start: str
    manager_name: str
    composed_text: str
    sent: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "PulseReport":
        return cls(**d)
