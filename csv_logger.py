import csv
from pathlib import Path
from typing import Dict, Any

class CsvLogger:
    """Append-only CSV logger. Writes header if file doesn't exist."""

    FIELDNAMES = [
        "ts_iso","ts_epoch","tag","name","address","rssi","tx_power","connectable",
        "services","manufacturer_data","service_data"
    ]

    def __init__(self, filepath: str, flush_each_row: bool = False):
        self.filepath = Path(filepath)
        self.flush_each_row = flush_each_row
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        file_exists = self.filepath.exists()
        self.fp = open(self.filepath, "a", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.fp, fieldnames=self.FIELDNAMES)
        if not file_exists:
            self.writer.writeheader()
            self.fp.flush()

    def log_row(self, row: Dict[str, Any]):
        for k in self.FIELDNAMES:
            row.setdefault(k, "")
        self.writer.writerow(row)
        if self.flush_each_row:
            self.fp.flush()

    def log_event(self, evt, include_services=True, include_mfg=True, include_svcdata=True):
        row = {
            "ts_iso": evt.ts_iso,
            "ts_epoch": f"{evt.ts_epoch:.3f}",
            "tag": evt.tag,
            "name": evt.name,
            "address": evt.address,
            "rssi": evt.rssi,
            "tx_power": evt.tx_power,
            "connectable": evt.connectable,
            "services": evt.services if include_services else "",
            "manufacturer_data": evt.manufacturer_data if include_mfg else "",
            "service_data": evt.service_data if include_svcdata else "",
        }
        self.log_row(row)

    def close(self):
        try: self.fp.flush()
        except Exception: pass
        try: self.fp.close()
        except Exception: pass
