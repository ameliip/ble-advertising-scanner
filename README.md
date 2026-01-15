# BLE Advertising Scanner (SimplePyBLE GUI)

A small desktop GUI application (Python + Tkinter + SimplePyBLE) to **scan BLE advertisements** and inspect advertising payloads in real time.

It supports filtering devices, live RSSI updates, and shows **Manufacturer Data** (with decoded Bluetooth SIG Company Identifier names when available).

> Originally designed for Windows (SimpleBLE Windows backend), but it may work on other platforms supported by SimpleBLE.

---

## ✨ Features

- Real-time BLE scanning using **SimplePyBLE**
- Device list updated live via scan callbacks (`FOUND` / `UPDATED`)
- Filters:
  - **MAC address filter** (exact match)
  - **Name contains** filter
  - **RSSI min** filter
- Advertising data inspection:
  - RSSI
  - Services (optional)
  - **Manufacturer data** (raw hex + decoded company name)
  - Service data (if supported by your SimplePyBLE build)
- Optional **CSV logging**
- Responsive GUI (scanner runs in a background thread)
- Graceful stop handling

---

## 📁 Project structure

```text
ble_gui_scanner/
├─ main.py                      # GUI entry point
├─ ble_scanner.py               # scanner thread + event model + dump helpers
├─ manufacturer_db.py           # company-id decoding from YAML
├─ company_identifiers.yaml     # Bluetooth SIG Company IDs (offline)
├─ requirements.txt
└─ README.md
```

---

## ✅ Requirements

- Python **3.9+**
- A BLE adapter available on the system (USB dongle or internal Bluetooth)
- `simplepyble`

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## ▶️ Run

From the project directory:

```bash
python main.py
```

---

## 🧭 Usage

1. Select the **BLE adapter**
2. Set filters (optional):
   - **MAC address filter**: strict match (example `cc:f9:57:bd:9e:85`)
   - **Name contains**: substring match
   - **RSSI min**: ignore weaker signals
3. Click **Start**
4. Devices will appear and update dynamically
5. Select a row to inspect details (if your UI version includes a details pane)

---

## 📝 Notes about device names

Many BLE peripherals **do not advertise a local name**, so the name/identifier may show as empty.

This is normal and expected:
- Some devices advertise only MAC + payload
- Some devices advertise name only sometimes
- Some devices rotate random/private addresses

---

## 🏷 Manufacturer Data decoding (Bluetooth SIG)

If manufacturer data is present, the app decodes the **Company Identifier** from the first field using an offline YAML database:

- `company_identifiers.yaml`

A small subset may ship by default.
To get full decoding coverage, replace the YAML file with the official Bluetooth SIG list:

- Bluetooth SIG Assigned Numbers repository  
  `company_identifiers/company_identifiers.yaml`

> This project is offline-friendly by design: updating the YAML is a manual step.

---

## 🧾 CSV Logging

If CSV logging is enabled, each scan event (or each update) can be written to a CSV file with relevant fields such as:

- timestamp
- device name + address
- RSSI
- manufacturer data (hex)
- service data (hex)
- services list

This makes it easy to analyze later using Excel / Pandas.

---

## ⚠ Known limitations

- On some Windows SimplePyBLE builds, `service_data()` may be missing  
  → the application should handle it gracefully (empty service data).
- RSSI is noisy: it fluctuates rapidly due to multipath / antenna orientation / interference.
- Some devices use privacy random addresses, so MAC-based filtering is not always reliable.

---

## 📜 License

DO WHAT THE FUCK YOU WANT TO PUBLIC LICENSE
                   Version 2, December 2004
 
Copyright (C) 2004 Sam Hocevar <sam@hocevar.net>

Everyone is permitted to copy and distribute verbatim or modified
copies of this license document, and changing it is allowed as long
as the name is changed.
 
           DO WHAT THE FUCK YOU WANT TO PUBLIC LICENSE
  TERMS AND CONDITIONS FOR COPYING, DISTRIBUTION AND MODIFICATION

 0. You just DO WHAT THE FUCK YOU WANT TO.

[![WTFPL](https://upload.wikimedia.org/wikipedia/commons/thumb/0/0a/WTFPL_badge.svg/120px-WTFPL_badge.svg.png)](https://www.wtfpl.net/about/)
