from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Iterator

import requests

BASE_API_URL = "https://grid.deknijf.com/v1/"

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
    from_date: datetime
    until_date: datetime
    granularity: str
    unit: str
    method: str
    data: list[IntensityDataPoint]
    metadata: dict[str, Any]

    @property
    def time_increasing(self) -> bool:
        return self.from_date < self.until_date

    def __post_init__(self):
        assert self.from_date == self.data[0].timestamp, "Start timestamp must be equal to the first data point's timestamp"
        assert self.until_date != self.data[-1].timestamp, "End timestamp must be unequal to the last data point's timestamp"

    def __getitem__(self, hour: int) -> IntensityDataPoint:
        """
        Allow hourly indexing of the data!
        """
        if hour < 0 or hour >= len(self.data):
            raise IndexError("Hour index out of range")
        if self.time_increasing:
            return self.data[hour]
        else:
            return self.data[-(hour + 1)]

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
        if self.time_increasing != other.time_increasing:
            raise ValueError("Cannot add IntensityResponses with different time directions")

        reverse = not self.time_increasing

        combined_data = self.data + other.data
        combined_data.sort(key=lambda x: x.timestamp, reverse=reverse)

        from_date = min(self.from_date, other.from_date) if not reverse else max(self.from_date, other.from_date)
        until_date = max(self.until_date, other.until_date) if not reverse else min(self.until_date, other.until_date)

        return IntensityResponse(
            country=self.country,
            bidding_zone=self.bidding_zone,
            from_date=from_date,
            until_date=until_date,
            granularity=self.granularity,
            unit=self.unit,
            method=self.method,
            data=combined_data,
            metadata={**self.metadata, **other.metadata},
        )

    def __iadd__(self, other: IntensityResponse) -> IntensityResponse:
        return self.__add__(other)

    def get_slice(self, from_date: datetime, until_date: datetime | None = None) -> IntensityResponse | None:
        """
        Returns a new IntensityResponse object containing only the data points within the specified time range.
        The data will fall into a half-open interval [from_date, until_date), meaning that from_date is included, but until_date is excluded.
        If until_date is None, it will default to the IntensityResponse's until_date.
        """
        if until_date is None:
            until_date = self.until_date

        sliced_data = None
        if from_date <= until_date:
            # We want an increasing time range, so we slice the data accordingly
            if self.time_increasing:
                sliced_data = [point for point in self.data if from_date <= point.timestamp < until_date]
            else:
                sliced_data = [point for point in reversed(self.data) if from_date <= point.timestamp < until_date]
        else:
            # We want a decreasing time range, so we slice the data accordingly
            if self.time_increasing:
                sliced_data = [point for point in reversed(self.data) if from_date >= point.timestamp > until_date]
            else:
                sliced_data = [point for point in self.data if from_date >= point.timestamp > until_date]

        if sliced_data is None or len(sliced_data) == 0:
            return None
        return IntensityResponse(
            country=self.country,
            bidding_zone=self.bidding_zone,
            from_date=from_date,
            until_date=until_date,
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

def _patch_data(unpatched_data: list[IntensityDataPoint], start_date: datetime, end_date: datetime) -> list[IntensityDataPoint]:
    """
    Return continuous hourly data from start_date through end_date (inclusive).

    Behavior:
    - Exact timestamps from the API are kept as-is.
    - Missing timestamps between known points are filled with estimated points.
    - If missing before the first known point, the first known intensity is extended backwards.
    - If missing after the last known point, the last known intensity is extended forwards.
    - For interior gaps, estimated intensity uses the midpoint of neighboring known intensities.
    """
    if not unpatched_data:
        raise ValueError("No data points available to patch")
    if end_date < start_date:
        raise ValueError("end_date must be greater than or equal to start_date")

    increment = timedelta(hours=1)

    # Normalize ordering and collapse duplicate timestamps (keep the last item per timestamp).
    deduplicated_by_timestamp: dict[datetime, IntensityDataPoint] = {}
    for point in unpatched_data:
        deduplicated_by_timestamp[point.timestamp] = point

    known_points = sorted(deduplicated_by_timestamp.values(), key=lambda p: p.timestamp)
    patched_data: list[IntensityDataPoint] = []

    current = start_date
    previous_known: IntensityDataPoint | None = None
    next_index = 0

    # Walk the requested range one hour at a time and decide what value belongs to each hour.
    while current < end_date:
        # Move the pointer forward until it reaches the first known point at or after current.
        # Everything strictly before current becomes the latest point "behind" us.
        while next_index < len(known_points) and known_points[next_index].timestamp < current:
            previous_known = known_points[next_index]
            next_index += 1

        # Best case: the API already has an exact value for this timestamp, so keep it unchanged.
        if next_index < len(known_points) and known_points[next_index].timestamp == current:
            exact = known_points[next_index]
            patched_data.append(exact)
            previous_known = exact
            next_index += 1
            current += increment
            continue

        # No exact point for current hour. Determine neighbors around current:
        # - previous_known is the closest known value before current
        # - next_known is the closest known value after current
        next_known = known_points[next_index] if next_index < len(known_points) else None
        if previous_known is not None and next_known is not None:
            # Interior gap: estimate from both sides (currently midpoint interpolation).
            # TODO: consider more types of interpolation (e.g. something like linear interpolation for example)
            estimated_intensity = (previous_known.intensity + next_known.intensity) / 2
        elif previous_known is not None:
            # Right-edge gap: no future point exists, so extend last known intensity forward.
            estimated_intensity = previous_known.intensity
        elif next_known is not None:
            # Left-edge gap: no past point exists yet, so extend first known intensity backward.
            estimated_intensity = next_known.intensity
        else:
            # Defensive guard: impossible in normal flow because unpatched_data is non-empty.
            raise ValueError("No known data points available to estimate missing values")

        patched_data.append(
            IntensityDataPoint(
                timestamp=current,
                intensity=estimated_intensity,
                generation_mix={},
                is_estimated=True,
            )
        )
        current += increment

    return patched_data

def _assert_data_integrity(data: list[IntensityDataPoint]) -> None:
    """
    Checks if the data is continuous and has no holes in it.
    Returns True if the data is continuous, False otherwise.
    """
    if len(data) < 2:
        return

    for i in range(1, len(data)):
        assert (data[i].timestamp - data[i - 1].timestamp) == timedelta(hours=1), f"Data is not continuous at moment {data[i].timestamp.isoformat()}. Previous moment: {data[i - 1].timestamp.isoformat()}. Difference: {(data[i].timestamp - data[i - 1].timestamp)}"
    return


def _parse_intensity_response(raw_response: dict[str, Any]) -> IntensityResponse:
    unpatched_data: list[IntensityDataPoint] = [_parse_data_point(item) for item in raw_response.get("data", [])]
    start_date = _parse_datetime(str(raw_response["start"]))
    end_date = _parse_datetime(str(raw_response["end"]))
    patched_data = _patch_data(unpatched_data, start_date, end_date)
    _assert_data_integrity(patched_data)

    return IntensityResponse(
        country=str(raw_response["country"]),
        bidding_zone=str(raw_response["bidding_zone"]),
        from_date=start_date,
        until_date=end_date,
        granularity=str(raw_response.get("granularity", "hourly")),
        unit=str(raw_response.get("unit", "gCO2eq/kWh")),
        method=str(raw_response.get("method", "location-based")),
        data=patched_data,
        metadata=dict(raw_response.get("metadata", {})),
    )

@lru_cache(maxsize=1)
def _load_countries() -> dict[str, str]:
    raw_response = _request_json("countries")
    countries = {country["code"]: country["name"] for country in raw_response.get("countries", [])}
    return countries

def get_country_name(country_code: str) -> str:
    normalized_code = normalize_country_code(country_code)
    countries = _load_countries()
    if normalized_code not in countries:
        raise ValueError(f"Unknown country code '{country_code}'. Supported values: {', '.join(sorted(countries.keys()))}")

    # Limit 'Germany-Luxembourg' to just 'Germany' for simplicity, since the API returns a combined name for this bidding zone.
    # The full name is too long to show in plots.
    if normalized_code == "DE":
        return "Germany"

    return countries.get(normalized_code, "Unknown")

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
