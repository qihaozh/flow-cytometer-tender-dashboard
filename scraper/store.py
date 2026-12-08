"""Raw announcement store: data/raw/<source>/YYYY-MM.jsonl, one JSON object per line.

Records are keyed by `id` (source + platform id); the canonical URL is unique too,
which gives incremental de-duplication across runs.  Files are rewritten sorted by
id so weekly commits produce small, readable diffs.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"


class Store:
    def __init__(self, raw_dir: Path = RAW_DIR):
        self.raw_dir = raw_dir
        self.records: dict[str, dict] = {}
        self._dirty_months: set[tuple[str, str]] = set()
        self._by_url: dict[str, str] = {}
        for f in sorted(raw_dir.glob("*/*.jsonl")):
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.records[rec["id"]] = rec
                    self._by_url[rec["url"]] = rec["id"]

    @staticmethod
    def _month_key(rec):
        return rec["source"], (rec.get("publish_date") or "unknown")[:7]

    def upsert(self, rec: dict) -> bool:
        """Insert or merge; returns True if the record is new."""
        rid = self._by_url.get(rec["url"], rec["id"])
        old = self.records.get(rid)
        if old:
            merged = {**old, **{k: v for k, v in rec.items() if v is not None}}
            merged["id"] = rid
            if merged != old:
                self.records[rid] = merged
                self._dirty_months.add(self._month_key(merged))
            return False
        self.records[rid] = rec
        self._by_url[rec["url"]] = rid
        self._dirty_months.add(self._month_key(rec))
        return True

    def save(self):
        groups = defaultdict(list)
        for rec in self.records.values():
            k = self._month_key(rec)
            if k in self._dirty_months:
                groups[k].append(rec)
        for (src, month), recs in groups.items():
            path = self.raw_dir / src / f"{month}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            recs.sort(key=lambda r: r["id"])
            path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
                                    for r in recs), encoding="utf-8", newline="\n")
        self._dirty_months.clear()
