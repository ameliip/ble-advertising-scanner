import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import queue

from ble_scanner import BleScanner, ScanConfig, ScanEvent
from csv_logger import CsvLogger


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BLE Advertising Logger")
        self.geometry("1150x650")

        self.event_q: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self.scanner = BleScanner()
        self.scanner.on_status = lambda msg: self.event_q.put(("status", msg))
        self.scanner.on_error = lambda msg: self.event_q.put(("error", msg))
        self.scanner.on_event = lambda evt: self.event_q.put(("event", evt))

        self.csv_logger = None

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(side=tk.TOP, fill=tk.X, padx=8, pady=8)

        ttk.Label(top, text="Adapter:").grid(row=0, column=0, sticky="w")
        self.adapter_var = tk.StringVar(value="0")
        self.adapter_combo = ttk.Combobox(top, width=18, textvariable=self.adapter_var, state="readonly")
        self._refresh_adapters()
        self.adapter_combo.grid(row=0, column=1, padx=4, sticky="w")
        ttk.Button(top, text="Refresh", command=self._refresh_adapters).grid(row=0, column=2, padx=4)

        ttk.Label(top, text="MAC:").grid(row=0, column=3, sticky="e")
        self.mac_var = tk.StringVar()
        ttk.Entry(top, width=18, textvariable=self.mac_var).grid(row=0, column=4, padx=4)

        ttk.Label(top, text="Name contains:").grid(row=0, column=5, sticky="e")
        self.name_var = tk.StringVar()
        ttk.Entry(top, width=18, textvariable=self.name_var).grid(row=0, column=6, padx=4)

        ttk.Label(top, text="RSSI min:").grid(row=0, column=7, sticky="e")
        self.rssi_var = tk.StringVar()
        ttk.Entry(top, width=8, textvariable=self.rssi_var).grid(row=0, column=8, padx=4)

        ttk.Label(top, text="Throttle (s):").grid(row=0, column=9, sticky="e")
        self.throttle_var = tk.StringVar(value="1.0")
        ttk.Entry(top, width=8, textvariable=self.throttle_var).grid(row=0, column=10, padx=4)

        opt = ttk.Frame(self)
        opt.pack(side=tk.TOP, fill=tk.X, padx=8)

        self.show_services_var = tk.BooleanVar(value=False)
        self.show_mfg_var = tk.BooleanVar(value=True)
        self.show_svcdata_var = tk.BooleanVar(value=True)
        self.found_only_var = tk.BooleanVar(value=False)
        self.updated_only_var = tk.BooleanVar(value=False)

        ttk.Checkbutton(opt, text="Show services", variable=self.show_services_var).grid(row=0, column=0, padx=4, sticky="w")
        ttk.Checkbutton(opt, text="Show manufacturer data", variable=self.show_mfg_var).grid(row=0, column=1, padx=4, sticky="w")
        ttk.Checkbutton(opt, text="Show service data", variable=self.show_svcdata_var).grid(row=0, column=2, padx=4, sticky="w")

        ttk.Checkbutton(opt, text="FOUND only", variable=self.found_only_var, command=self._mutual_found).grid(row=0, column=3, padx=12, sticky="w")
        ttk.Checkbutton(opt, text="UPDATED only", variable=self.updated_only_var, command=self._mutual_updated).grid(row=0, column=4, padx=4, sticky="w")

        csvf = ttk.Frame(self)
        csvf.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 0))

        ttk.Label(csvf, text="CSV file:").grid(row=0, column=0, sticky="w")
        self.csv_path_var = tk.StringVar()
        ttk.Entry(csvf, width=60, textvariable=self.csv_path_var).grid(row=0, column=1, padx=4, sticky="w")
        ttk.Button(csvf, text="Browse", command=self._browse_csv).grid(row=0, column=2, padx=4)

        self.csv_enable_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(csvf, text="Enable CSV logging", variable=self.csv_enable_var).grid(row=0, column=3, padx=12)

        self.csv_flush_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(csvf, text="Flush each row", variable=self.csv_flush_var).grid(row=0, column=4, padx=4)

        ctrl = ttk.Frame(self)
        ctrl.pack(side=tk.TOP, fill=tk.X, padx=8, pady=8)

        self.start_btn = ttk.Button(ctrl, text="Start scan", command=self.start_scan)
        self.stop_btn = ttk.Button(ctrl, text="Stop", command=self.stop_scan, state="disabled")
        self.clear_btn = ttk.Button(ctrl, text="Clear table", command=self.clear_table)

        self.start_btn.pack(side=tk.LEFT, padx=4)
        self.stop_btn.pack(side=tk.LEFT, padx=4)
        self.clear_btn.pack(side=tk.LEFT, padx=4)

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(ctrl, textvariable=self.status_var).pack(side=tk.RIGHT)

        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=3)
        paned.add(right, weight=2)

        columns = ("Timestamp", "Tag", "Name", "Addr", "RSSI", "Tx", "Connectable")
        self.tree = ttk.Treeview(left, columns=columns, show="headings", height=22)
        for c, w in zip(columns, (180, 80, 220, 160, 70, 70, 110)):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, stretch=False)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        #ttk.Label(right, text="Advertising / Data details").pack(anchor="w")
        self.details = tk.Text(right, height=24, wrap="word")
        self.details.pack(fill=tk.BOTH, expand=True)
        self.details.configure(state="disabled")

        self._row_to_event: dict[str, ScanEvent] = {}

    def _refresh_adapters(self):
        try:
            items = BleScanner.list_adapters()
            if not items:
                items = ["0"]
            self.adapter_combo["values"] = items
            if not self.adapter_combo.get():
                self.adapter_combo.set(items[0])
        except Exception as e:
            messagebox.showerror("Adapters", f"Failed to list adapters: {e}")

    def _mutual_found(self):
        if self.found_only_var.get():
            self.updated_only_var.set(False)

    def _mutual_updated(self):
        if self.updated_only_var.get():
            self.found_only_var.set(False)

    def _browse_csv(self):
        path = filedialog.asksaveasfilename(
            title="Select CSV file",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if path:
            self.csv_path_var.set(path)

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.event_q.get_nowait()
                if kind == "status":
                    self.status_var.set(str(payload))
                elif kind == "error":
                    self.status_var.set("Error")
                    messagebox.showerror("BLE Advertising Logger", str(payload))
                    self._set_running(False)
                elif kind == "event":
                    self._handle_event(payload)
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def _set_running(self, running: bool):
        self.start_btn.configure(state=("disabled" if running else "normal"))
        self.stop_btn.configure(state=("normal" if running else "disabled"))

    def _parse_adapter_index(self) -> int:
        v = self.adapter_combo.get().strip()
        if ":" in v:
            v = v.split(":", 1)[0]
        return int(v)

    def _get_config(self) -> ScanConfig:
        mac = self.mac_var.get().strip() or None
        name = self.name_var.get().strip() or None
        rssi_min = self.rssi_var.get().strip()
        rssi_min_val = int(rssi_min) if rssi_min else None
        throttle = self.throttle_var.get().strip()
        throttle_val = float(throttle) if throttle else 0.0

        return ScanConfig(
            adapter_index=self._parse_adapter_index(),
            mac_filter=mac,
            name_filter=name,
            rssi_min=rssi_min_val,
            throttle_s=throttle_val,
            show_services=self.show_services_var.get(),
            show_mfg=self.show_mfg_var.get(),
            show_svcdata=self.show_svcdata_var.get(),
            found_only=self.found_only_var.get(),
            updated_only=self.updated_only_var.get(),
        )

    def start_scan(self):
        try:
            cfg = self._get_config()
        except Exception as e:
            messagebox.showerror("Config error", f"Invalid configuration: {e}")
            return

        if self.csv_enable_var.get():
            path = self.csv_path_var.get().strip()
            if not path:
                messagebox.showerror("CSV", "Please select a CSV file path or disable CSV logging.")
                return
            try:
                self.csv_logger = CsvLogger(path, flush_each_row=self.csv_flush_var.get())
            except Exception as e:
                messagebox.showerror("CSV", f"Failed to open CSV file: {e}")
                return
        else:
            self.csv_logger = None

        self.status_var.set("Starting scan...")
        self._set_running(True)
        self.scanner.start(cfg)

    def stop_scan(self):
        self.scanner.stop()
        if self.csv_logger:
            self.csv_logger.close()
            self.csv_logger = None
        self._set_running(False)
        self.status_var.set("Stopped.")

    def clear_table(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._row_to_event.clear()
        self._set_details("")

    def _handle_event(self, evt: ScanEvent):
        iid = self.tree.insert(
            "",
            "end",
            values=(evt.ts_iso, evt.tag, evt.name, evt.address, evt.rssi, evt.tx_power, evt.connectable),
        )
        self._row_to_event[iid] = evt
        self.tree.see(iid)
        self.tree.selection_set(iid)

        if len(self._row_to_event) > 2500:
            first = self.tree.get_children()[0]
            self.tree.delete(first)
            self._row_to_event.pop(first, None)

        if self.csv_logger:
            self.csv_logger.log_event(
                evt,
                include_services=(evt.services != ""),
                include_mfg=(evt.manufacturer_data != ""),
                include_svcdata=(evt.service_data != ""),
            )

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        evt = self._row_to_event.get(iid)
        if not evt:
            return

        lines = []
        lines.append(f"[{evt.tag}] {evt.name} {evt.address}")
        lines.append(f"Timestamp: {evt.ts_iso}")
        lines.append(f"RSSI: {evt.rssi}   TX: {evt.tx_power}   Connectable: {evt.connectable}")

        if evt.services:
            lines.append("")
            lines.append("Services:")
            for s in evt.services.split("|"):
                lines.append(f"  - {s}")

        if evt.manufacturer_data:
            lines.append("")
            lines.append("Manufacturer data:")
            for part in evt.manufacturer_data.split("|"):
                lines.append(f"  - {part}")

        if evt.service_data:
            lines.append("")
            lines.append("Service data:")
            for part in evt.service_data.split("|"):
                lines.append(f"  - {part}")

        self._set_details("\n".join(lines))

    def _set_details(self, text: str):
        self.details.configure(state="normal")
        self.details.delete("1.0", tk.END)
        self.details.insert("1.0", text)
        self.details.configure(state="disabled")


if __name__ == "__main__":
    App().mainloop()
