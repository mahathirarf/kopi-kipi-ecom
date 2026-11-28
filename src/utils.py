"""Shared helpers for the Kopi Kipi notebooks and data generator."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "kopikipi_config.yaml"
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Load the synthetic data world configuration."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def format_rupiah(value: float, short: bool = False) -> str:
    """Format a number as Indonesian Rupiah.

    Data is stored in full Rupiah; this is for display only.
    format_rupiah(1250000) -> 'Rp 1.250.000'
    format_rupiah(1250000, short=True) -> 'Rp 1,25 jt'
    """
    if short:
        for divisor, suffix in ((1e9, "M"), (1e6, "jt"), (1e3, "rb")):
            if abs(value) >= divisor:
                text = f"{value / divisor:,.2f}".rstrip("0").rstrip(".")
                return f"Rp {text.replace(',', 'X').replace('.', ',').replace('X', '.')} {suffix}"
    return f"Rp {value:,.0f}".replace(",", ".")
