"""Greater Johannesburg rental market loader and Decimal lookup utilities."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
from typing import Any, Optional

from src.validation import quantize_cents, quantize_tenths, to_decimal

DEFAULT_RENT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "rent_estimates.json"


@dataclass(frozen=True)
class JohannesburgRentEstimate:
    """Resolved Johannesburg location rental benchmark, market range, and source metadata."""

    area_id: str
    area_name: str
    corridor: str
    unit_type: str
    unit_label: str
    unit_description: str
    monthly_rent: Decimal
    benchmark_rent: Decimal
    published_range_min: Decimal
    published_range_max: Decimal
    is_custom_rent: bool
    gauteng_provincial_avg: Decimal
    source_name: str
    source_url: str
    retrieved_date: str
    notes: str


@lru_cache(maxsize=4)
def load_rent_estimates(path: Path | str = DEFAULT_RENT_DATA_PATH) -> dict[str, Any]:
    """Load and cache Greater Johannesburg rental benchmark JSON."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def list_johannesburg_areas(rent_data: Optional[dict[str, Any]] = None) -> dict[str, str]:
    """Return ordered mapping of area_id -> display name for Greater Johannesburg locations."""
    data = rent_data or load_rent_estimates()
    return {area_id: str(meta["name"]) for area_id, meta in data["areas"].items()}


def list_unit_types(rent_data: Optional[dict[str, Any]] = None) -> dict[str, dict[str, str]]:
    """Return ordered mapping of unit_type -> {'label', 'description'}."""
    data = rent_data or load_rent_estimates()
    return {
        u_key: {"label": str(u_meta["label"]), "description": str(u_meta["description"])}
        for u_key, u_meta in data["unit_types"].items()
    }


def get_affordability_guidelines(rent_data: Optional[dict[str, Any]] = None) -> dict[str, Decimal]:
    """Return rent-to-net percentage thresholds as Decimals."""
    data = rent_data or load_rent_estimates()
    cfg = data["affordability_guidelines"]
    return {
        "comfortable_max_pct": quantize_tenths(
            to_decimal(cfg["comfortable_max_pct"], "Comfortable max %")
        ),
        "recommended_max_pct": quantize_tenths(
            to_decimal(cfg["recommended_max_pct"], "Recommended max %")
        ),
        "stretched_max_pct": quantize_tenths(
            to_decimal(cfg["stretched_max_pct"], "Stretched max %")
        ),
    }


def get_rent_estimate(
    area_id: str,
    unit_type: str = "one_bed",
    custom_rent_monthly: Optional[Decimal] = None,
    rent_data: Optional[dict[str, Any]] = None,
) -> JohannesburgRentEstimate:
    """Resolve benchmark or custom monthly rent and citation metadata for a Johannesburg area."""
    data = rent_data or load_rent_estimates()
    areas = data["areas"]
    units = data["unit_types"]

    if area_id not in areas:
        raise KeyError(
            f"Unknown Johannesburg area '{area_id}'. Available areas: {list(areas.keys())}"
        )
    if unit_type not in units:
        raise KeyError(
            f"Unknown unit type '{unit_type}'. Available unit types: {list(units.keys())}"
        )

    area = areas[area_id]
    unit = units[unit_type]

    benchmark = quantize_cents(to_decimal(area["rents_monthly"][unit_type], "Benchmark rent"))
    band = area["published_ranges_monthly"][unit_type]
    band_min = quantize_cents(to_decimal(band["min"], "Published min rent"))
    band_max = quantize_cents(to_decimal(band["max"], "Published max rent"))

    is_custom = custom_rent_monthly is not None
    effective_rent = (
        quantize_cents(to_decimal(custom_rent_monthly, "Custom monthly rent"))
        if is_custom
        else benchmark
    )
    gauteng_avg = quantize_cents(
        to_decimal(
            data["provincial_reference"]["gauteng_average_monthly_rent"],
            "Gauteng provincial average rent",
        )
    )

    return JohannesburgRentEstimate(
        area_id=area_id,
        area_name=str(area["name"]),
        corridor=str(area["corridor"]),
        unit_type=unit_type,
        unit_label=str(unit["label"]),
        unit_description=str(unit["description"]),
        monthly_rent=effective_rent,
        benchmark_rent=benchmark,
        published_range_min=band_min,
        published_range_max=band_max,
        is_custom_rent=is_custom,
        gauteng_provincial_avg=gauteng_avg,
        source_name=str(area["source_name"]),
        source_url=str(area["source_url"]),
        retrieved_date=str(area["retrieved_date"]),
        notes=str(area["notes"]),
    )
