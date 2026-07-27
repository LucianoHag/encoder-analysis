# Idea: have a cache of intensity data, to reduce the load on the server (and to avoid getting ip-blocked or something) and speed up the program!
# The API allows for time-spans of up to 31 days, so we can cache data for a month at a time, and fetch any data within that month from the cache.
# There's two main dimensions to all datapoints: the country & the datetime (year, month, day, hour). We can store data as a dict with the key being a country,
# and the value being a IntensityResponse object, that grows with each additional month of data requested.

# The class is supposed to be a facade for all fetching functions, and expose an API to retrieve data in the following forms:
## 1. The latest intensity for a given country (this is not cacheable!)
## 2. The intensity for a given country at a given day
## 3. The intensity for a given country at a given time range
## 4. The countries for which you can request data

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
        # print(f"Fetched intensity data for {country} from {month_start} to {month_end}.")

        current_cached: dict[tuple[int, int], IntensityResponse] = self.cache[country]
        current_cached[(year, month)] = data

        return data

    def _next_month(self, year: int, month: int, count_up: bool) -> datetime:
        if count_up:
            if month == 12:
                return datetime(year + 1, 1, 1, tzinfo=timezone.utc)
            else:
                return datetime(year, month + 1, 1, tzinfo=timezone.utc)
        else:
            if month == 1:
                return datetime(year - 1, 12, 1, tzinfo=timezone.utc)
            else:
                return datetime(year, month - 1, 1, tzinfo=timezone.utc)


    def _get_range(self, country: str, from_date: datetime, until_date: datetime) -> IntensityResponse:
        """
        Gets the given range out of cache if present, otherwise fetches it and appends it to the cache, and returns the range.
        """
        if country not in self.cache:
            raise ValueError(f"Country '{country}' is not supported.")

        count_up = True if until_date >= from_date else False

        data = self._get_month(country, from_date.year, from_date.month)
        start_mut = self._next_month(from_date.year, from_date.month, count_up)

        while True:
            data += self._get_month(country, start_mut.year, start_mut.month)
            start_mut = self._next_month(start_mut.year, start_mut.month, count_up)
            if count_up and start_mut > until_date:
                break
            if not count_up and start_mut < until_date:
                break

        response = data.get_slice(from_date, until_date)
        assert response is not None, "Data should have been fetched for the given range, data should not be None"

        return response

    def get_daily_intensity(self, country: str, day: date) -> IntensityResponse:
        start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        return self.get_intensity_range(country, start, end)

    def get_intensity_range(self, country: str, from_date: datetime, until_date: datetime) -> IntensityResponse:
        if country not in self.cache:
            raise ValueError(f"Country '{country}' is not supported.")
        if from_date > datetime.now(timezone.utc) or until_date > datetime.now(timezone.utc):
            raise ValueError("Cannot fetch intensity data for future dates.")
        return self._get_range(country, from_date, until_date)

cache = IntensityCache()

def get_latest_intensity(country: str) -> IntensityResponse:
    result = fetch_latest_intensity(country)  # This is not cacheable, so we just fetch it directly
    return result

def get_daily_intensity(country: str, day: date) -> IntensityResponse:
    return cache.get_daily_intensity(country, day)

def get_intensity(country: str, from_date: datetime, until_date: datetime) -> IntensityResponse:
    """
    Fetches the intensity data for a given country and time range, via the cache.
    Returns the data as an interval of [from_date, until_date)
    From date and until date don't need to logically follow each other, if the from date is later
    than the until date, the data will simply be reversed.
    """
    return cache.get_intensity_range(country, from_date, until_date)
