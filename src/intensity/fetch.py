from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

import requests

BASE_API_URL = "https://grid.deknijf.com/v1/"


@dataclass(frozen=True, slots=True)
class CountryInfo:
    code: str
    name: str
    bidding_zone: str


@dataclass(frozen=True, slots=True)
class IntensityDataPoint:
    timestamp: datetime
    intensity: float
    generation_mix: dict[str, float]
    is_estimated: bool = False


@dataclass(frozen=True, slots=True)
class IntensityResponse:
    country: str
    bidding_zone: str
    start: datetime
    end: datetime
    granularity: str
    unit: str
    method: str
    data: list[IntensityDataPoint]
    metadata: dict[str, Any]


def _request_json(
    endpoint: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    response = requests.get(
        f"{BASE_API_URL}{endpoint.lstrip('/')}",
        params=params,
        timeout=30,
        headers={"Accept": "application/json"},
    )
    response.raise_for_status()
    return response.json()


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _to_utc_isoformat(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


def _parse_country_info(raw_country: dict[str, Any]) -> CountryInfo:
    return CountryInfo(
        code=str(raw_country["code"]),
        name=str(raw_country["name"]),
        bidding_zone=str(raw_country["bidding_zone"]),
    )


def _parse_data_point(raw_point: dict[str, Any]) -> IntensityDataPoint:
    generation_mix = {
        str(key): float(value)
        for key, value in raw_point.get("generation_mix", {}).items()
    }
    return IntensityDataPoint(
        timestamp=_parse_datetime(str(raw_point["timestamp"])),
        intensity=float(raw_point["intensity"]),
        generation_mix=generation_mix,
        is_estimated=bool(raw_point.get("is_estimated", False)),
    )


def _parse_intensity_response(raw_response: dict[str, Any]) -> IntensityResponse:
    return IntensityResponse(
        country=str(raw_response["country"]),
        bidding_zone=str(raw_response["bidding_zone"]),
        start=_parse_datetime(str(raw_response["start"])),
        end=_parse_datetime(str(raw_response["end"])),
        granularity=str(raw_response.get("granularity", "hourly")),
        unit=str(raw_response.get("unit", "gCO2eq/kWh")),
        method=str(raw_response.get("method", "location-based")),
        data=[_parse_data_point(item) for item in raw_response.get("data", [])],
        metadata=dict(raw_response.get("metadata", {})),
    )


@lru_cache(maxsize=1)
def _load_countries() -> tuple[CountryInfo, ...]:
    raw_response = _request_json("countries")
    return tuple(
        _parse_country_info(country) for country in raw_response.get("countries", [])
    )


def get_countries(refresh: bool = False) -> list[CountryInfo]:
    if refresh:
        _load_countries.cache_clear()
    return list(_load_countries())


def get_country_name_map(refresh: bool = False) -> dict[str, str]:
    return {country.code: country.name for country in get_countries(refresh=refresh)}


def get_country_lookup(refresh: bool = False) -> dict[str, CountryInfo]:
    return {country.code: country for country in get_countries(refresh=refresh)}


def normalize_country_code(country: str) -> str:
    normalized = country.strip().upper()
    if not normalized:
        raise ValueError("country must not be empty")

    available_codes = get_country_lookup()
    if normalized not in available_codes:
        supported = ", ".join(sorted(available_codes))
        raise ValueError(
            f"Unknown country or bidding zone '{country}'. Supported values: {supported}"
        )
    return normalized


def fetch_latest_intensity(country: str) -> IntensityResponse:
    normalized_country = normalize_country_code(country)
    raw_response = _request_json(
        "intensity/latest", params={"country": normalized_country}
    )
    return _parse_intensity_response(raw_response)


def fetch_intensity_range(
    country: str, start: datetime, end: datetime
) -> IntensityResponse:
    if end <= start:
        raise ValueError("end must be later than start")

    normalized_country = normalize_country_code(country)
    raw_response = _request_json(
        "intensity",
        params={
            "country": normalized_country,
            "start": _to_utc_isoformat(start),
            "end": _to_utc_isoformat(end),
        },
    )
    return _parse_intensity_response(raw_response)


def fetch_intensity_for_date(country: str, day: date) -> IntensityResponse:
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return fetch_intensity_range(country, start, end)


def fetch_intensity(
    country: str,
    start: datetime | None = None,
    end: datetime | None = None,
) -> IntensityResponse:
    if start is None and end is None:
        return fetch_latest_intensity(country)

    if start is None or end is None:
        raise ValueError(
            "start and end must either both be provided or both be omitted"
        )

    return fetch_intensity_range(country, start, end)
