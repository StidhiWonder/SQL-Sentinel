"""Presentation models shared by the GUI and report exporter."""
from dataclasses import dataclass
from math import isfinite

from sql_sentinel.models import Snapshot


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    value: int | None
    tone: str = "neutral"
    note: str = ""


def number(value):
    try:
        return int(value) if isfinite(float(value)) else None
    except (ValueError, TypeError, OverflowError):
        return None


def metrics(snapshot: Snapshot) -> tuple[Metric, ...]:
    # Η απουσία δεδομένων δεν μετατρέπεται σε μηδενική μέτρηση.
    sections = {s.key: s for s in snapshot.sections if not s.error}
    memory = sections.get("memory")
    blocking = sections.get("blocking")
    deadlocks = sections.get("deadlocks")
    backups = sections.get("backups")
    m = number(memory.rows[0][0]) if memory and memory.rows else None
    pressure = bool(memory and memory.rows and any(memory.rows[0][1:3]))
    b = len(blocking.rows) if blocking else None
    d = number(deadlocks.rows[0][1]) if deadlocks and deadlocks.rows else None
    missing = sum(row[1] is None for row in backups.rows) if backups else None
    return (
        Metric("memory", "SQL memory (MB)", m, "warning" if pressure else "neutral",
               "Pressure flag reported" if pressure else "Process memory"),
        Metric("blocking", "Blocked rows", b, "warning" if b else "neutral", "Up to 50 returned"),
        Metric("deadlocks", "Deadlocks (raw)", d, "neutral", "Cumulative counter"),
        Metric("backups", "Missing backup records", missing, "warning" if missing else "neutral",
               "Returned databases only"),
    )


def trend(history: list[Snapshot], key: str) -> list[int | None]:
    return [next((m.value for m in metrics(s) if m.key == key), None) for s in history]


def filter_rows(rows, term: str):
    query = term.strip().casefold()
    return [r for r in rows if not query or any(query in str(v).casefold() for v in r)]


def sorted_rows(rows, column: int, descending: bool = False):
    # Οι κενές τιμές τοποθετούνται στο τέλος ανεξαρτήτως κατεύθυνσης.
    valid = [r for r in rows if r[column] is not None]
    missing = [r for r in rows if r[column] is None]

    def key(row):
        value = row[column]
        if isinstance(value, str):
            return (1, value.casefold())
        try:
            n = float(value)
            if isfinite(n):
                return (0, n)
        except (ValueError, TypeError, OverflowError):
            pass
        return (1, str(value).casefold())

    return sorted(valid, key=key, reverse=descending) + missing
