"""
Bluetooth SIG Company Identifier lookup using a local YAML file.

This project ships with a small 'company_identifiers.yaml' file you can replace
manually with the official one from Bluetooth SIG:
https://bitbucket.org/bluetooth-SIG/public/src/main/assigned_numbers/company_identifiers/company_identifiers.yaml

No PyYAML dependency: we parse the simple "- value: ... / name: ..." structure
used by the SIG repo with a tiny line-based parser.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Union

_YAML_FILENAME = "company_identifiers.yaml"

# Fallback minimal built-in mapping (used if YAML missing or parse fails)
_BUILTIN: Dict[int, str] = {
    0x0006: "Microsoft",
    0x000F: "Broadcom",
    0x004C: "Apple, Inc.",
    0x0059: "Nordic Semiconductor ASA",
    0x0065: "Texas Instruments Inc.",
    0x0075: "Samsung Electronics Co. Ltd.",
    0x0131: "Google",
}

_CACHE: Optional[Dict[int, str]] = None


def _parse_sig_yaml(text: str) -> Dict[int, str]:
    """
    Parse Bluetooth SIG YAML for company identifiers.
    Expected repeating blocks like:
      - value: 0x004C
        name: Apple, Inc.
    This parser is intentionally simple and ignores unknown fields.
    """
    out: Dict[int, str] = {}
    current_value: Optional[int] = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # Start of an item: "- value: 0x004C" OR "value: 0x004C"
        if line.startswith("-"):
            line = line[1:].strip()

        if line.lower().startswith("value:"):
            val = line.split(":", 1)[1].strip()
            try:
                if val.lower().startswith("0x"):
                    current_value = int(val, 16)
                else:
                    current_value = int(val)
            except Exception:
                current_value = None
            continue

        if line.lower().startswith("name:") and current_value is not None:
            name = line.split(":", 1)[1].strip()
            # strip surrounding quotes if any
            if (name.startswith('"') and name.endswith('"')) or (name.startswith("'") and name.endswith("'")):
                name = name[1:-1]
            out[current_value] = name
            # keep current_value for potential additional fields; but name is enough
            continue

    return out


def _load_yaml_db() -> Dict[int, str]:
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    yaml_path = Path(__file__).resolve().parent / _YAML_FILENAME
    if not yaml_path.exists():
        _CACHE = {}
        return _CACHE

    try:
        text = yaml_path.read_text(encoding="utf-8", errors="replace")
        parsed = _parse_sig_yaml(text)
        _CACHE = parsed
        return _CACHE
    except Exception:
        _CACHE = {}
        return _CACHE


def company_name(company_id: Union[int, str]) -> str:
    """
    Return vendor name for a Company Identifier.
    Accepts int or hex string like "0x004c".
    """
    try:
        cid = int(company_id, 16) if isinstance(company_id, str) else int(company_id)
    except Exception:
        return "Unknown"

    db = _load_yaml_db()
    return db.get(cid) or _BUILTIN.get(cid) or "Unknown"
