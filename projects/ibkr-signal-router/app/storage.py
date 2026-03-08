from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class StoredSignal:
    id: str
    received_at: int
    source: str
    payload: Dict[str, Any]
    status: str  # pending|approved|rejected|filled|error


class SignalStore:
    """Append-only JSONL store + a tiny index file for status updates.

    MVP goal: be robust and easy to inspect manually.
    """

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.data_dir / "signals.jsonl"
        self.status_path = self.data_dir / "status.json"
        if not self.status_path.exists():
            self.status_path.write_text("{}", encoding="utf-8")

    def _load_status(self) -> Dict[str, str]:
        try:
            return json.loads(self.status_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_status(self, status: Dict[str, str]) -> None:
        tmp = self.status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.status_path)

    def add(self, source: str, payload: Dict[str, Any]) -> StoredSignal:
        sid = uuid.uuid4().hex[:12]
        rec = StoredSignal(
            id=sid,
            received_at=int(time.time()),
            source=source,
            payload=payload,
            status="pending",
        )
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec.__dict__, ensure_ascii=False) + "\n")
        status = self._load_status()
        status[sid] = "pending"
        self._save_status(status)
        return rec

    def set_status(self, sid: str, new_status: str) -> None:
        status = self._load_status()
        if sid not in status:
            raise KeyError(f"unknown signal id: {sid}")
        status[sid] = new_status
        self._save_status(status)

    def list(self, limit: int = 50, status_filter: Optional[str] = None) -> list[StoredSignal]:
        status = self._load_status()
        out: list[StoredSignal] = []
        if not self.events_path.exists():
            return out
        # read tail-ish by scanning; fine for MVP
        with self.events_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    sid = d.get("id")
                    cur = status.get(sid, d.get("status", "pending"))
                    d["status"] = cur
                    rec = StoredSignal(**d)
                    if status_filter and rec.status != status_filter:
                        continue
                    out.append(rec)
                except Exception:
                    continue
        return out[-limit:]
