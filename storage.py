"""Small, single-process JSON store for an existing SlotBot installation."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return [] if default is None else default


def save_json(path, data):
    # Never replace a good file with a partial write.
    with NamedTemporaryFile("w", dir=Path(path).parent, delete=False, encoding="utf-8") as f:
        try:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def reset_deadline(now, hours, default_pings=3):
    period = hours * 3600
    state = load_json("schedule.json", {})
    if state.get("hours") != hours:
        state = {"hours": hours, "next": now + period}
        save_json("schedule.json", state)
    if now >= state["next"]:
        slots = load_json("pingcount.json")
        for slot in slots:
            if "budgets" in slot:
                slot["remaining"] = slot["budgets"].copy()
            slot["ping_count"] = slot.get("max_pings", default_pings)
        save_json("pingcount.json", slots)
        state["next"] += ((now - state["next"]) // period + 1) * period
        save_json("schedule.json", state)
    return state["next"]
