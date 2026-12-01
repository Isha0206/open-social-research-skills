"""On-disk cache of normalized results.

Re-running an analysis should not re-hit the platform: that is the single biggest lever for
staying under rate limits. Only successful, normalized results are cached, never raw pages.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from socialfetch.net import data_dir

MODES = ("on", "refresh", "off")


class Cache:
    def __init__(self, directory: Path | None = None, ttl_hours: float = 24.0, mode: str = "on"):
        if mode not in MODES:
            raise ValueError(f"cache mode must be one of {MODES}")
        self.dir = directory or (data_dir() / "results")
        self.ttl = ttl_hours * 3600
        self.mode = mode

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.dir / digest[:2] / f"{digest}.json"

    def get(self, key: str) -> dict | None:
        if self.mode != "on":
            return None
        path = self._path(key)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if time.time() - float(data.get("stored_at", 0)) > self.ttl:
            return None
        return data.get("value")

    def set(self, key: str, value: dict) -> None:
        if self.mode == "off":
            return
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"key": key, "stored_at": time.time(), "value": value}), encoding="utf-8")
        os.replace(tmp, path)
