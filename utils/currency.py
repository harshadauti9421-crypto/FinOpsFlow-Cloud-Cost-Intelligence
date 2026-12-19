"""Currency-aware reference conversion helpers for FinOpsFlow.

Financial rule:
- Never mix multiple billing currencies in the same aggregation without
  explicit FX conversion.
- Underlying billing records in DuckDB/Parquet remain in their native source
  currency (USD); conversions for display (e.g., INR, EUR, GBP, JPY) use the
  documented static reference table at data/reference/currency_rates.csv.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FX_RATES_PATH = PROJECT_ROOT / "data" / "reference" / "currency_rates.csv"

DEFAULT_RATES: Dict[str, Dict[str, Any]] = {
    "USD": {"currency_code": "USD", "currency_symbol": "$", "rate_from_usd": 1.0, "rate_date": "2024-09-30", "source_note": "Base billing currency"},
    "INR": {"currency_code": "INR", "currency_symbol": "₹", "rate_from_usd": 84.50, "rate_date": "2024-09-30", "source_note": "Reference FX rate for display"},
    "EUR": {"currency_code": "EUR", "currency_symbol": "€", "rate_from_usd": 0.92, "rate_date": "2024-09-30", "source_note": "Reference FX rate for display"},
    "GBP": {"currency_code": "GBP", "currency_symbol": "£", "rate_from_usd": 0.79, "rate_date": "2024-09-30", "source_note": "Reference FX rate for display"},
    "JPY": {"currency_code": "JPY", "currency_symbol": "¥", "rate_from_usd": 152.0, "rate_date": "2024-09-30", "source_note": "Reference FX rate for display"},
}


@lru_cache(maxsize=4)
def load_currency_rates(fx_path: Path = FX_RATES_PATH) -> Dict[str, Dict[str, Any]]:
    """Load FX rate table from data/reference/currency_rates.csv."""
    if not fx_path.exists():
        return dict(DEFAULT_RATES)
    df = pd.read_csv(fx_path)
    out: Dict[str, Dict[str, Any]] = {}
    for _, row in df.iterrows():
        code = str(row["currency_code"]).strip().upper()
        out[code] = {
            "currency_code": code,
            "currency_symbol": str(row["currency_symbol"]),
            "rate_from_usd": float(row["rate_from_usd"]),
            "rate_date": str(row.get("rate_date", "")),
            "source_note": str(row.get("source_note", "")),
        }
    return out


def list_supported_currencies() -> List[str]:
    """Return available target display currency codes."""
    return list(load_currency_rates().keys())


def get_currency_info(currency_code: str) -> Dict[str, Any]:
    """Return symbol and FX multiplier relative to USD."""
    rates = load_currency_rates()
    code = (currency_code or "USD").strip().upper()
    if code not in rates:
        raise ValueError(f"Unsupported currency '{currency_code}'. Supported: {list(rates.keys())}")
    return rates[code]


def convert_usd_amount(amount: float | None, target_currency: str = "USD") -> float | None:
    """Convert a USD amount into target_currency using the documented FX table."""
    if amount is None:
        return None
    info = get_currency_info(target_currency)
    return float(amount) * float(info["rate_from_usd"])


def format_currency(amount: float | None, target_currency: str = "USD", decimals: int = 2) -> str:
    """Format a USD amount converted to target_currency with its currency symbol."""
    if amount is None:
        return "N/A"
    info = get_currency_info(target_currency)
    converted = float(amount) * float(info["rate_from_usd"])
    sym = info["currency_symbol"]
    if converted < 0:
        return f"-{sym}{abs(converted):,.{decimals}f}"
    return f"{sym}{converted:,.{decimals}f}"
