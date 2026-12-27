"""Persist per-field revisions and bounded conversation context for a paired bridge."""
import json
import os
import tempfile
import time
from pathlib import Path
from copy import deepcopy


class Replica:
    def __init__(self, directory, role, memory, history):
        self.path = Path(directory) / ".xeno-revisions.json"
        self.role = role
        self.rows = json.loads(self.path.read_text()) if self.path.exists() else {}
        for key, (stamp, source, value) in self.rows.items():
            kind, session, field = json.loads(key)
            if kind == "history" and value:
                history[session] = value
        self.capture(memory, history, initial=not self.path.exists())

    def persist(self):
        with tempfile.NamedTemporaryFile(mode="w", dir=self.path.parent, delete=False) as f:
            json.dump(self.rows, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, self.path)

    def capture(self, memory, history, initial=False):
        live = {json.dumps(["profile", user, field]): value
                for user, fields in memory.items() for field, value in fields.items()}
        live.update({json.dumps(["history", session, ""]): turns
                     for session, turns in history.items()})
        changed = False
        for key in live.keys() | self.rows.keys():
            old = self.rows.get(key, [0, "", None])
            if old[2] != live.get(key):
                stamp = 1 if initial else max(time.time_ns() // 1000000, old[0]+1)
                self.rows[key] = [stamp, self.role, deepcopy(live.get(key))]
                changed = True
        if changed or initial:
            self.persist()

    def merge(self, incoming, memory, history, limit, save):
        self.capture(memory, history)
        changed = profiles = False
        for key, row in incoming.items():
            if row[:2] <= self.rows.get(key, [0, ""])[:2]:
                continue
            kind, user, field = json.loads(key)
            value = row[2]
            if kind == "history":
                history[user] = (value or [])[-limit:]
            elif kind == "profile":
                fields = memory.setdefault(user, {})
                if value is None:
                    fields.pop(field, None)
                else:
                    fields[field] = deepcopy(value)
                profiles = True
            else:
                raise ValueError("unknown record")
            self.rows[key] = row
            changed = True
        if profiles:
            save()
        if changed:
            self.persist()
        return deepcopy(self.rows)

