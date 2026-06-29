# Idea: have a cache of intensity data, to reduce the load on the server (and to avoid getting ip-blocked or something) and speed up the program!
# The API allows for time-spans of up to 31 days, so we can cache data for a month at a time, and fetch any data within that month from the cache.
# There's two main dimensions to all datapoints: the country & the datetime (year, month, day, hour). We can store data as a dict with the key being a country,
# and the value being a IntensityResponse object, that grows with each additional month of data requested.

# The class is supposed to be a facade for all fetching functions, and expose an API to retrieve data in the following forms:
## 1. The latest intensity for a given country (this is not cacheable!)
## 2. The intensity for a given country at a given day
## 3. The intensity for a given country at a given time range
## 4. The countries for which you can request data

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

from src.intensity.fetch import IntensityResponse, _fetch_intensity_range, _load_countries, fetch_latest_intensity


class IntensityCache:
    def __init__(self):
        self.cache: dict[str, dict[tuple[int, int], IntensityResponse]] = {}
        countries: dict[str, str] = _load_countries()
        for country in countries.keys():
            self.cache[country] = {}  # Initialize the cache with an empty dict for each country

    def _has_data(self, country: str, year: int, month: int) -> bool:
        return (year, month) in self.cache[country]

    def _get_month(self, country: str, year: int, month: int) -> IntensityResponse:
        """
        Gets the intensity data for a given country and month from the cache, or fetches it if not present.
        """
        assert 1 <= month <= 12, "Month must be between 1 and 12"
        assert country in self.cache, f"Country '{country}' is not supported."
        if self._has_data(country, year, month):
            return self.cache[country][(year, month)]

        # fetch the data for the month of the given date, and append it to the cache for the given country
        month_start = datetime(year, month, 1, tzinfo=timezone.utc)
        month_end = datetime(year, month + 1, 1, tzinfo=timezone.utc) if month < 12 else datetime(year + 1, 1, 1, tzinfo=timezone.utc)

        if month_end - month_start > timedelta(days=31):
            raise ValueError("Cannot fetch data for more than 31 days at a time.")

        # maximize fetch to the current moment, we can't know intensity for future dates just yet.
        current_date = date.today()
        if month_end.date() > current_date:
            month_end = datetime(current_date.year, current_date.month, current_date.day, tzinfo=timezone.utc)

        data = _fetch_intensity_range(country, month_start, month_end)
        print(f"Fetched intensity data for {country} from {month_start} to {month_end}.")

        current_cached: dict[tuple[int, int], IntensityResponse] = self.cache[country]
        current_cached[(year, month)] = data

        return data

    def _get_range(self, country: str, start: datetime, end: datetime) -> IntensityResponse:
        """
        Gets the given range out of cache if present, otherwise fetches it and appends it to the cache, and returns the range.
        """
        if country not in self.cache:
            raise ValueError(f"Country '{country}' is not supported.")

        data = self._get_month(country, start.year, start.month)
        start_mut = datetime(start.year, start.month + 1, 1, tzinfo=timezone.utc) if start.month < 12 else datetime(start.year + 1, 1, 1, tzinfo=timezone.utc)
        while start_mut < end:
            data += self._get_month(country, start_mut.year, start_mut.month)
            start_mut = datetime(start_mut.year, start_mut.month + 1, 1, tzinfo=timezone.utc) if start_mut.month < 12 else datetime(start_mut.year + 1, 1, 1, tzinfo=timezone.utc)

        response = data.get_slice(start, end)
        assert response is not None, "Data should have been fetched for the given range, data should not be None"

        return response

    def get_daily_intensity(self, country: str, day: date) -> IntensityResponse:
        start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        return self.get_intensity_range(country, start, end)

    def get_intensity_range(self, country: str, start: datetime, end: datetime) -> IntensityResponse:
        if country not in self.cache:
            raise ValueError(f"Country '{country}' is not supported.")
        if end > datetime.now(timezone.utc):
            raise ValueError("Cannot fetch intensity data for future dates.")
        if end <= start:
            raise ValueError("End date must be later than start date.")
        return self._get_range(country, start, end)

cache = IntensityCache()

def get_latest_intensity(country: str) -> IntensityResponse:
    result = fetch_latest_intensity(country)  # This is not cacheable, so we just fetch it directly
    return result

def get_daily_intensity(country: str, day: date) -> IntensityResponse:
    return cache.get_daily_intensity(country, day)

def get_intensity(country: str, start: datetime, end: datetime) -> IntensityResponse:
    return cache.get_intensity_range(country, start, end)
