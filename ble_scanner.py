import time
import datetime
import threading
from dataclasses import dataclass
from typing import Callable, Optional, Dict, Any, List

import simplepyble
from manufacturer_db import company_name


def mac_norm(mac: str) -> str:
    return (mac or "").strip().lower()


def safe_call_method(obj, method_name: str, default=None):
    """Safe method call that also handles missing attributes."""
    try:
        m = getattr(obj, method_name, None)
        if m is None:
            return default
        return m()
    except Exception:
        return default


def name_match(peripheral, wanted: str) -> bool:
    ident = safe_call_method(peripheral, "identifier", "") or ""
    return wanted.lower() in ident.lower()


def encode_services(peripheral) -> str:
    services = safe_call_method(peripheral, "services", []) or []
    return "|".join(services)


def encode_mfg_data(peripheral) -> str:
    mdata = safe_call_method(peripheral, "manufacturer_data", {}) or {}
    parts = []
    for company_id, raw in mdata.items():
        try:
            cid_int = int(company_id)
            vendor = company_name(cid_int)
            parts.append(f"0x{cid_int:04x}({vendor}):{raw.hex()}")
        except Exception:
            pass
    return "|".join(parts)


def encode_service_data(peripheral) -> str:
    # may not exist on some builds; handled safely
    sdata = safe_call_method(peripheral, "service_data", {}) or {}
    parts = []
    for uuid, raw in sdata.items():
        try:
            parts.append(f"{uuid}:{raw.hex()}")
        except Exception:
            pass
    return "|".join(parts)


@dataclass
class ScanConfig:
    adapter_index: int = 0
    mac_filter: Optional[str] = None
    name_filter: Optional[str] = None
    rssi_min: Optional[int] = None
    throttle_s: float = 0.0

    show_services: bool = False
    show_mfg: bool = True
    show_svcdata: bool = True

    found_only: bool = False
    updated_only: bool = False


@dataclass
class ScanEvent:
    ts_iso: str
    ts_epoch: float
    tag: str
    name: str
    address: str
    rssi: Any
    tx_power: Any
    connectable: Any
    services: str
    manufacturer_data: str
    service_data: str


class BleScanner:
    """Runs scan_start() and emits ScanEvent via on_event from a background thread."""

    def __init__(self):
        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._adapter = None
        self._cfg: Optional[ScanConfig] = None
        self._last_emit_ts: Dict[str, float] = {}

        self.on_status: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_event: Optional[Callable[[ScanEvent], None]] = None

    @staticmethod
    def list_adapters() -> List[str]:
        adapters = simplepyble.Adapter.get_adapters()
        labels = []
        for i, ad in enumerate(adapters):
            ident = safe_call_method(ad, "identifier", None)
            labels.append(f"{i}: {ident}" if ident else f"{i}")
        return labels

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, cfg: ScanConfig):
        if self.is_running():
            return
        self._cfg = cfg
        self._stop_evt.clear()
        self._last_emit_ts.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_evt.set()
        try:
            if self._adapter is not None:
                self._adapter.scan_stop()
        except Exception:
            pass

    def _status(self, msg: str):
        if self.on_status:
            self.on_status(msg)

    def _error(self, msg: str):
        if self.on_error:
            self.on_error(msg)

    def _should_emit(self, addr: str) -> bool:
        cfg = self._cfg
        if not cfg:
            return False
        if cfg.throttle_s <= 0:
            return True
        now = time.time()
        prev = self._last_emit_ts.get(addr, 0.0)
        if (now - prev) >= cfg.throttle_s:
            self._last_emit_ts[addr] = now
            return True
        return False

    def _matches_filters(self, peripheral) -> bool:
        cfg = self._cfg
        if not cfg:
            return False

        addr = mac_norm(safe_call_method(peripheral, "address", "") or "")

        if cfg.mac_filter and addr != mac_norm(cfg.mac_filter):
            return False
        if cfg.name_filter and not name_match(peripheral, cfg.name_filter):
            return False

        if cfg.rssi_min is not None:
            rssi = safe_call_method(peripheral, "rssi", None)
            if rssi is None:
                return False
            try:
                rssi_int = int(rssi)
            except Exception:
                return False
            if rssi_int < cfg.rssi_min:
                return False

        return True

    def _emit(self, peripheral, tag: str):
        if not self._matches_filters(peripheral):
            return

        addr = mac_norm(safe_call_method(peripheral, "address", "") or "")
        if not self._should_emit(addr):
            return

        cfg = self._cfg or ScanConfig()
        ts = datetime.datetime.now()

        name = (safe_call_method(peripheral, "identifier", "") or "").strip()
        if not name:
            name = 'Unknown'

        evt = ScanEvent(
            ts_iso=ts.isoformat(timespec="milliseconds"),
            ts_epoch=time.time(),
            tag=tag,
            name=name,
            address=safe_call_method(peripheral, "address", "") or "",
            rssi=safe_call_method(peripheral, "rssi", ""),
            tx_power=safe_call_method(peripheral, "tx_power", ""),
            connectable=safe_call_method(peripheral, "is_connectable", ""),
            services=encode_services(peripheral) if cfg.show_services else "",
            manufacturer_data=encode_mfg_data(peripheral) if cfg.show_mfg else "",
            service_data=encode_service_data(peripheral) if cfg.show_svcdata else "",
        )

        if self.on_event:
            self.on_event(evt)

    def _run(self):
        try:
            adapters = simplepyble.Adapter.get_adapters()
            if not adapters:
                self._error("No BLE adapters found.")
                return

            cfg = self._cfg or ScanConfig()
            if cfg.adapter_index < 0 or cfg.adapter_index >= len(adapters):
                self._error(f"Adapter index {cfg.adapter_index} out of range (0..{len(adapters)-1}).")
                return

            self._adapter = adapters[cfg.adapter_index]
            self._status("Scanning...")

            def on_found(*cb_args):
                peripheral = cb_args[-1]
                if cfg.updated_only:
                    return
                self._emit(peripheral, "FOUND")

            def on_updated(*cb_args):
                peripheral = cb_args[-1]
                if cfg.found_only:
                    return
                self._emit(peripheral, "UPDATED")

            self._adapter.set_callback_on_scan_found(on_found)
            self._adapter.set_callback_on_scan_updated(on_updated)
            self._adapter.scan_start()

            while not self._stop_evt.is_set():
                time.sleep(0.1)

            try:
                self._adapter.scan_stop()
            except Exception:
                pass

            self._status("Stopped.")
        except Exception as e:
            self._error(f"Scanner error: {e}")
