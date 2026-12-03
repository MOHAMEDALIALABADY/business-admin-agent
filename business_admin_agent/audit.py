"""Append-only audit trail (handbook: evaluation and observability). Each entry carries the hash of the previous one,
so any later edit is detectable."""
import hashlib
import json
from pathlib import Path

GENESIS = "0" * 64


def _digest(prev, body):
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256((prev + raw).encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.entries = []
        self._prev = GENESIS
        if self.path and self.path.exists():
            lines = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if not verify(lines):
                raise ValueError("existing audit file fails its hash check; use a new file")
            self.entries = lines
            self._prev = lines[-1]["hash"] if lines else GENESIS

    def record(self, event, step=None, **fields):
        body = {"seq": len(self.entries) + 1, "event": event, "step": step, **fields}
        digest = _digest(self._prev, body)
        entry = {"body": body, "prev": self._prev, "hash": digest}
        self.entries.append(entry)
        self._prev = digest
        if self.path:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
        return body

    @property
    def events(self):
        return [entry["body"] for entry in self.entries]


def verify(entries):
    """True when every link in the chain matches its recomputed hash."""
    prev = GENESIS
    for entry in entries:
        if entry.get("prev") != prev or _digest(prev, entry["body"]) != entry.get("hash"):
            return False
        prev = entry["hash"]
    return True


def verify_file(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return verify([json.loads(line) for line in lines if line.strip()])
