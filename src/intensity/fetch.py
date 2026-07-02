from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Iterator

import requests

BASE_API_URL = "https://grid.deknijf.com/v1/"

class IntensityMoment:
    def __init__(self, timestamp: datetime, country: str):
        self.timestamp = timestamp
        self.country = country

@dataclass(frozen=True, slots=True)
class IntensityDataPoint:
    timestamp: datetime
    intensity: float
    generation_mix: dict[str, float]
    is_estimated: bool = False

    def __repr__(self) -> str:
        return f"<IntensityDataPoint for {self.timestamp.isoformat(timespec='hours')} with intensity {self.intensity} gCO2eq/kWh>"

    def __str__(self) -> str:
        return f"{self.intensity} gCO2eq/kWh at {self.timestamp}"

    def __float__(self):
        return float(self.intensity)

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

    def __getitem__(self, hour: int) -> IntensityDataPoint:
        """
        Allow hourly indexing of the data!
        """
        # TODO: fix this to not index by a fixed hour, but rather the xth hour of the data:
        # For example, assume the data starts at 2026-02-03 06:00, and the user wants hour 6, then we should return data point of 06:00 + 6 hours = 12:00, not a data point of 06:00, which is what is currently happening.
        # For data starting at 00:00 (which is the majority of the data, luckily), both methods return the same result, but for non-00:00 data, the current method is odd.
        for data_point in self.data:
            if data_point.timestamp.hour == hour:
                return data_point
        # If the hour isn't in the response, interpolate between the two closest data points
        before = None
        after = None
        for data_point in self.data:
            if data_point.timestamp.hour < hour:
                before = data_point
            elif data_point.timestamp.hour > hour and after is None:
                after = data_point
                break

        timestamp: datetime
        intensity: float
        if before is not None and after is not None:
            # TODO: more advanced interpolation, such as linear interpolation, for example:
            # hour = 6, start.hour = 5, end.hour = 12 -> you'd want the value to be closer to the start than end,
            # since it's more likely to be closer to the actual value we're after.
            intensity = before.intensity + after.intensity / 2
            timestamp = before.timestamp.replace(hour=hour)
        elif before is None and after is not None:
            # If there's no data point before the requested hour, use the first data point
            timestamp = after.timestamp.replace(hour=hour)
            intensity = after.intensity
        elif before is not None and after is None:
            # If there's no data point after the requested hour, use the last data point
            timestamp = before.timestamp.replace(hour=hour)
            intensity = before.intensity
        else:
            raise IndexError(f"No data points available for hour {hour}")

        return_val = IntensityDataPoint(
            timestamp=timestamp,
            intensity=intensity,
            generation_mix={}, # Empty interpolation mix, since we don't have any data for it ¯\_(ツ)_/¯
            is_estimated=True,
        )
        return return_val

    def __len__(self) -> int:
        return len(self.data)

    def __iter__(self) -> Iterator[IntensityDataPoint]:
        return iter(self.data)

    # Avoid weirdness with reversing an intensity response, it tries to use __get_item__ with values > 24,
    # which it really isn't built for... This works as a beun until __get_item__ is fixed!
    def __reversed__(self) -> Iterator[IntensityDataPoint]:
        return reversed(self.data)

    def __add__(self, other: IntensityResponse) -> IntensityResponse:
        if self.country != other.country:
            raise ValueError("Cannot add IntensityResponses from different countries")
        if self.granularity != other.granularity:
            raise ValueError("Cannot add IntensityResponses with different granularities")
        if self.unit != other.unit:
            raise ValueError("Cannot add IntensityResponses with different units")

        combined_data = self.data + other.data
        combined_data.sort(key=lambda x: x.timestamp)

        return IntensityResponse(
            country=self.country,
            bidding_zone=self.bidding_zone,
            start=min(self.start, other.start),
            end=max(self.end, other.end),
            granularity=self.granularity,
            unit=self.unit,
            method=self.method,
            data=combined_data,
            metadata={**self.metadata, **other.metadata},
        )

    def __iadd__(self, other: IntensityResponse) -> IntensityResponse:
        return self.__add__(other)

    def get_slice(self, start: datetime, end: datetime | None = None) -> IntensityResponse | None:
        """
        Returns a new IntensityResponse object containing only the data points within the specified time range.

        """
        if end is None:
            end = self.end
        sliced_data = [point for point in self.data if start <= point.timestamp <= end]
        if not sliced_data:
            return None
        return IntensityResponse(
            country=self.country,
            bidding_zone=self.bidding_zone,
            start=start,
            end=end,
            granularity=self.granularity,
            unit=self.unit,
            method=self.method,
            data=sliced_data,
            metadata=self.metadata,
        )

    def get_raw_data(self) -> Iterator[float]:
        """
        Returns an iterator over the raw intensity values in the data points.
        """
        for point in self.data:
            yield point.intensity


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
def _load_countries() -> dict[str, str]:
    raw_response = _request_json("countries")
    countries = {country["code"]: country["name"] for country in raw_response.get("countries", [])}
    return countries


def get_countries(filter: bool, refresh: bool = False) -> list[str]:
    if refresh:
        _load_countries.cache_clear()
    all_countries = list(_load_countries().keys())

    if not filter:
        return all_countries
    else:
        from src.intensity.config import IntensityConfigList
        return IntensityConfigList().get_base_config().filter_countries(all_countries)


def normalize_country_code(country: str) -> str:
    normalized = country.strip().upper()
    if not normalized:
        raise ValueError("country must not be empty")

    available_codes = get_countries(False)
    if normalized not in available_codes:
        supported = ", ".join(sorted(available_codes))
        raise ValueError(
            f"Unknown country '{country}'. Supported values: {supported}"
        )
    return normalized


def fetch_latest_intensity(country: str) -> IntensityResponse:
    normalized_country = normalize_country_code(country)
    raw_response = _request_json(
        "intensity/latest", params={"country": normalized_country}
    )
    return _parse_intensity_response(raw_response)


def _fetch_intensity_range(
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
