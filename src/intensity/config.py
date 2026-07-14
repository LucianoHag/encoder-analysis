from datetime import date, datetime, timedelta, timezone
from enum import StrEnum, IntEnum
from typing import Any, Self
from copy import deepcopy
from statistics import mode
import numpy as np
import math

from src.intensity.cache import get_intensity
from src.intensity.fetch import IntensityDataPoint

class TemporalGroup(IntEnum):
    REAL_TIME = 0
    PRE_PROCESSED = 1
    DISTRIBUTION = 2
    # Special case: Not bound to a specific hour
    CONTINOUS = 3


class SchedulingMode(StrEnum):
    ON_DEMAND = "on_demand"
    MANUAL = "manual"
    OPTIMAL = "optimal"
    FORECAST = "forecast"
    HISTORICAL = "historical"

OPTIMAL_SEARCH_HOURS = 48  # How many hours before the given hour to search for the optimal hour to use for the temporal groups
FORECAST_MAX_NMAE = 0.3  # Normalized Mean Absolute Error, as a fraction of the average carbon intensity of the grid
FORECAST_RHO_NOISE = 0.9  # rho value for the forecast AR1 error sequence
HISTORICAL_SEARCH_WEEKS = 4  # How many weeks before the given date to search for the historical data to use for the temporal groups

class IntensityMoment:
    def __init__(self, date: date, country: str, hours: list[int])-> None:
        if len(hours) != len(TemporalGroup) - 1:
            raise ValueError(f"Length of hours list must be equal to the number of variable temporal groups: ({len(TemporalGroup) - 1}), but got {len(hours)}")
        self.date = date
        self.country = country
        self.hours = hours

    @classmethod
    def get_default_moment(cls) -> Self:
        moment = IntensityConfigList().get_default_moment()
        return cls(moment.date, moment.country, moment.hours) # IDK why I need to do this, but otherwise it complains about the return type so yeah... ¯\_(ツ)_/¯

class IntensityConfig:
    """
    A Python class representation of all configuration elements related to 'live' (API-based) carbon intensity data,
    as defined in the TOML configuration file.
    """

    # Default fallbacks if the configuration is not properly defined in the TOML file
    __default_date = date(2024, 6, 1)
    __default_country = "NL"
    __default_hour = 12
    __default_view_count = 1000

    def __init__(self, em_cfg: dict[str, Any]) -> None:
        """
        Initialize the IntensityConfig object with the provided raw configuration dictionary.
        Assumes the configuration already is pre-selected to be under the [scenario.emission]
        section of the TOML file.
        """
        # Store the date for which to fetch the intensity data. If the date is not properly configured, use a default date and print a warning.
        date_dict = em_cfg.get("date", {})
        if not all(k in date_dict for k in ("year", "month", "day")):
            print(f"Emission date configuration is incomplete. Expected keys: 'year', 'month', 'day'. Got: {date_dict}")
            default_date = self.__default_date
            print(f"Using default date: {default_date}")
            self.date = default_date
        else:
            self.date: date = date(date_dict["year"], date_dict["month"], date_dict["day"])

        self.country_filter = em_cfg.get("countries", [])
        self.country = em_cfg.get("country", self.__default_country)  # Set to default if not specified

        # TODO: Handle None case for this dict and combine parsing with other temporal dictionaries.
        temp_times_dict: dict[str, int] = em_cfg.get("temporal_times", {})
        self._bar_temporal_times: dict[TemporalGroup, int] = {tg: self.__default_hour for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS}  # Default to default_hour for all variable temporal groups
        for k, v in temp_times_dict.items():
            if k == "real_time":
                self._bar_temporal_times[TemporalGroup.REAL_TIME] = v
            elif k == "pre_processed":
                self._bar_temporal_times[TemporalGroup.PRE_PROCESSED] = v
            elif k == "distribution":
                self._bar_temporal_times[TemporalGroup.DISTRIBUTION] = v
            else:
                print(f"Warning: Unknown temporal group '{k}' in bar_temporal_times configuration. Skipping this entry.")

        # Keep compatibility with legacy config keys, but ignore them.
        if "temporal_offset" in em_cfg or "use_temporal_offset" in em_cfg:
            print("Warning: 'temporal_offset' and 'use_temporal_offset' are deprecated and ignored.")

        raw_mode = em_cfg.get("scheduling_mode", SchedulingMode.MANUAL.value)
        try:
            self.scheduling_mode = SchedulingMode(raw_mode)
        except ValueError:
            print(f"Warning: Unknown scheduling mode '{raw_mode}'. Defaulting to '{SchedulingMode.MANUAL.value}'.")
            self.scheduling_mode = SchedulingMode.MANUAL

        manual_dict: dict[str, int] | None = em_cfg.get("temporal_manual")  # type: ignore
        if manual_dict is None:
            print("Warning: 'temporal_manual' is not defined in the configuration. Defaulting to default hour for all variable temporal groups.")
            self.temporal_manual = {TemporalGroup.PRE_PROCESSED: self.__default_hour, TemporalGroup.DISTRIBUTION: self.__default_hour}
        else:
            self.temporal_manual = {
                TemporalGroup.PRE_PROCESSED: manual_dict.get("pre_processed", self.__default_hour),
                TemporalGroup.DISTRIBUTION: manual_dict.get("distribution", self.__default_hour),
            }

        self.view_count = em_cfg.get("view_count", self.__default_view_count)
        self.name = em_cfg.get("name", "default")

        self.awake_hours = em_cfg.get("awake_hours", None)
        if self.awake_hours is not None and (not isinstance(self.awake_hours, list) or len(self.awake_hours) != 2):
            print(f"Warning: 'awake_hours' should be a list of two integers. Got: {self.awake_hours}. Ignoring this configuration.")
            self.awake_hours = None

    # def __convert_raw_temporal_times(self, raw_times: dict[str, int]) -> dict[TemporalGroup, int]:
    #     """
    #     Convert a raw dictionary of temporal times from the configuration file into a dictionary
    #     with TemporalGroup keys and integer hour values.
    #     """
    #     converted_times: dict[TemporalGroup, int] = {tg: self.__default_hour for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS}
    #     for k, v in raw_times.items():
    #         if k == "real_time":
    #             converted_times[TemporalGroup.REAL_TIME] = v
    #         elif k == "pre_processed":
    #             converted_times[TemporalGroup.PRE_PROCESSED] = v
    #         elif k == "distribution":
    #             converted_times[TemporalGroup.DISTRIBUTION] = v
    #         else:
    #             print(f"Warning: Unknown temporal group '{k}' in bar_temporal_times configuration. Skipping this entry.")
    #     return converted_times

    def filter_countries(self, countries: list[str]) -> list[str]:
        if not self.country_filter:
            return countries
        else:
            return [country for country in self.country_filter if country in countries]

    def get_temporal_times(self, hour: int) -> list[int]:
        match self.scheduling_mode:
            case SchedulingMode.OPTIMAL: return self._resolve_optimal_times(hour, self.date)
            case SchedulingMode.ON_DEMAND: return self._resolve_on_demand_times(hour)
            case SchedulingMode.MANUAL: return self._resolve_maual_times(hour)
            case SchedulingMode.HISTORICAL: return self._resolve_historical_times(hour)
            case SchedulingMode.FORECAST: return self._resolve_forecast_times(hour)
            case _: raise ValueError(f"Unknown scheduling mode: {self.scheduling_mode}")

    def _resolve_on_demand_times(self, hour: int) -> list[int]:
        return [hour, hour, hour]

    def _resolve_maual_times(self, hour: int) -> list[int]:
        return [hour, self.temporal_manual[TemporalGroup.PRE_PROCESSED], self.temporal_manual[TemporalGroup.DISTRIBUTION]]

    def _resolve_optimal_times(self, hour: int, date: date, intensities: list[IntensityDataPoint] | None = None) -> list[int]:
        # Define the optimal hours to use for each temporal group based on the provided hour.
        # How do we determine this? For now, let's use the naive approach: Fetch the carbon intensities, and look for the lowest intensity hour.
        # Limit the search to 48 hours beforehand, as to not explode the search space.
        # Steps to take in this function:
        # 1. Fetch the carbon intensities for the stored date & country (assume diurnal is used with the stored country value!)
        # 2. Find the lowest intensity hour in the range of [hour-48, hour] (or whatever range is reasonable)
        # 3. Return the optimal hours for these temporal groups.

        true_intensities: bool = False
        if intensities is None:
            true_intensities = True
            end_date = datetime(date.year, date.month, date.day, hour, tzinfo=timezone.utc)  # The stored date at the provided hour
            start_date = end_date - timedelta(hours=OPTIMAL_SEARCH_HOURS)  # 48 hours before the stored date
            intensities = get_intensity(self.country, start_date, end_date).data  # Fetch the intensity data for the given country and date range

        lowest_intensity = intensities[-1].intensity
        optimal_hour = intensities[-1].timestamp  # Default to the 'current' hour if no lower intensity is found
        iteration = reversed(intensities[:-1])
        for intensity in iteration:
            if intensity.intensity < lowest_intensity:
                lowest_intensity = intensity.intensity
                optimal_hour = intensity.timestamp

        offset_time: timedelta = (intensities[-1].timestamp - optimal_hour)
        offset_hour: int = int(offset_time.total_seconds() / 3600)  # Convert to hours

        if hour == 3 and self.date.day == 13 and true_intensities:
            print(f"end date: {date}, optimal hour: {optimal_hour}, offset hour: {offset_hour}, lowest intensity: {lowest_intensity}")

        if hour == 11 and self.date.day == 9 and true_intensities:
            print(f"end date: {date}, optimal hour: {optimal_hour}, offset hour: {offset_hour}, lowest intensity: {lowest_intensity}")

        # Return the optimal hours for the temporal groups, with the real-time hour being the provided hour
        hours = [hour, hour - offset_hour, hour - offset_hour]  # For now, just return the same optimal hour for all temporal groups. This can be improved later based on more sophisticated logic.

        return hours

    def _resolve_historical_times(self, hour: int) -> list[int]:
        # General idea: Fetch historical data for HISTORICAL_SEARCH_WEEKS and find the most optimal hour using a mode function
        # Search through the historical data day by day, as that is also how the scheduling is done

        end_date = datetime(self.date.year, self.date.month, self.date.day, 0, tzinfo=timezone.utc)
        start_date = end_date - timedelta(weeks=HISTORICAL_SEARCH_WEEKS)
        intensities = get_intensity(self.country, start_date, end_date)

        # Traverse through the historical data day by day, and find the most optimal hour using a mode function
        optimal_hours = []
        day_diff = timedelta(days=1)
        range_start_date = end_date - day_diff
        for i in range(0, HISTORICAL_SEARCH_WEEKS * 7):
            # Get slice to search
            bin = intensities.get_slice(range_start_date, end_date)

            # Update dates for next iteration
            end_date = range_start_date
            range_start_date = range_start_date - day_diff

            # Continue if the slice is None
            if not bin:
                continue

            # Find optimal hour and append it to the list
            optimal_hour = -1
            lowest_intensity = float('inf')
            for intensity in bin:
                if intensity.intensity < lowest_intensity:
                    lowest_intensity = intensity.intensity
                    optimal_hour = intensity.timestamp.hour
            optimal_hours.append(optimal_hour)

        optimal_hour = mode(optimal_hours)  # Find the most common optimal hour across all bins

        if hour == 3 and self.date.day == 13:
            print(f"Historical optimal hour for {self.date} at hour {hour}: {optimal_hour}")

        return [hour, optimal_hour, optimal_hour]  # For now, just return the same optimal hour for all temporal groups. This can be improved later based on more sophisticated logic.

    def _resolve_forecast_times(self, hour: int) -> list[int]:
        # As an example, I've taken the forecast from electricitymaps, which they detail in their blog:
        # https://www.electricitymaps.com/resources/publications/behind-the-forecasts-(part-2)-how-we-built-an-engine-to-predict-the-future-of-electricity-grids
        # From the figure, you can see they target a maximum nMAE of 0.3 (for Lithuania), which can give us more info about their MAE if we know the normalization factor.
        # (forget about this:) Since we know the average carbon intensity of the Lituanian grid (in 2024) to be 139 gCO2eq/kWh: https://www.nowtricity.com/country/lithuania/, we know that 0.3 * 139 = 41.7 gCO2eq/kWh, which is the MAE.


        # So what does this function need to do? A few steps:
        # 1. Create forecasted carbon intensity data from the actual data, and given nMAE
        # 2. Use forecasted data to detrmine the optimal hours for the temporal groups, similar to how it's done in the _resolve_optimal_times function.
        # 3. Return the optimal hours for the temporal groups, with the real-time hour being the provided hour.

        # 1: Create forecasted carbon intensity data from the actual data, and given nMAE
        # 1.1 Fetch the true data for the real-time date/hour, and the day before it
        end_date = datetime(self.date.year, self.date.month, self.date.day, hour, tzinfo=timezone.utc)  # The stored date at the provided hour
        start_date = end_date - timedelta(hours=OPTIMAL_SEARCH_HOURS)  # Since we're using the optimal search function
        intensity_response = get_intensity(self.country, start_date, end_date)
        true_intensities: list[IntensityDataPoint] = intensity_response.data  # Fetch the intensity data for the given country and date range
        intensities = np.array([intensity.intensity for intensity in true_intensities])  # Convert to numpy array for easier manipulation

        # 1.2: derive the variables needed for the standard deviation
        sigma_z = 0.1  # Arbitrary standard deviation: will be rescaled after
        sigma_small_z = sigma_z * math.sqrt(1 - FORECAST_RHO_NOISE**2)  # Standard deviation of the white noise component

        # 1.3: Create an array of errors (as AR(1) sequence), sampled from a normal distribution with mean 0 and standard deviation sigma,
        # and add them to the true intensities to create the forecasted intensities.
        log_errors = np.zeros_like(intensities)
        seed = sum(map(lambda x: ord(x), self.date.isoformat())) * hour  # Seed the random number generator with the sum of the ASCII values of the date string, to ensure reproducibility for the same date
        rng = np.random.default_rng(seed=seed)

        log_errors[0] = rng.normal(0, sigma_z)
        for i in range(1, len(log_errors)):
            log_errors[i] = FORECAST_RHO_NOISE * log_errors[i - 1] + rng.normal(0, sigma_small_z)

        # Make preliminary forecasted intensities by adding the errors to the true intensities
        exp = np.exp(log_errors)
        forecasted_intensities = intensities * exp

        # 1.4: Adjust nMAE of synthetic forecast into desired nMAE, by rescaling the errors
        normalization_factor = sum(map(float, true_intensities)) / len(true_intensities)  # Average carbon intensity of the grid over the fetched data
        target_nmae = rng.uniform(0.1, FORECAST_MAX_NMAE)
        current_nmae = np.mean(np.abs(forecasted_intensities - intensities)) / normalization_factor

        scaling_factor = target_nmae / current_nmae
        log_errors *= scaling_factor  # TODO: fix assumption that e^z is approximately 1+z for small z, dunno how large becomes in this model :shrug:
        forecasted_intensities = intensities * np.exp(log_errors)

        # 1.5? Turn forcasted intensities back into IntensityDataPoints to give to _resolve_optimal_times function, which expects a list of IntensityDataPoints
        forecasted_intensities = [IntensityDataPoint(timestamp=intensity.timestamp, intensity=float(forecasted_intensities[i]), generation_mix = {}, is_estimated = True) for i, intensity in enumerate(true_intensities)]

        # Debugging prints:
        # print(f"Forecasted intensities: {forecasted_intensities.tolist()}")
        # diff = np.diff(forecasted_intensities)
        # print(f"max jump = {np.max(diff)}, min jump = {np.min(diff)}, mean jump = {np.mean(diff)}, std jump = {np.std(diff)}")
        # nmae_forecasted = np.mean(np.abs(forecasted_intensities - intensities)) / np.mean(intensities)
        # print(f"target nMAE: {target_nmae}, nMAE (forecasted): {nmae_forecasted}, nMAE forecasted pre-scaling: {current_nmae}, scaling factor: {scaling_factor}")
        # print(f"nMAE offset: {target_nmae - nmae_forecasted}, nMAE offset pre-scaling: {target_nmae - current_nmae}")

        # 2: Use forecasted data to determine the optimal hours for the temporal groups, similar to how it's done in the _resolve_optimal_times function.
        hours = self._resolve_optimal_times(hour, self.date, forecasted_intensities)
        # if hour == 0 and self.date.day == 1:
        #     opt_index = (hour - hours[1]) * -1  # Don't ask, it's correct
        #     print(f"Forecasted optimal hours for {self.date} at hour {hour}: {hours}, with true intensity: {true_intensities[opt_index]}")

        return hours

    def get_bar_temporal_times(self) -> list[int]:
        return [self._bar_temporal_times[tg] for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS]

    def get_awake_hours(self) -> slice:
        if self.awake_hours is None:
            return slice(0, 24)  # Default to the full range of hours if awake_hours is not defined
        else:
            start, end = self.awake_hours
            if not (0 <= start < end <= 23):
                print(f"Warning: 'awake_hours' values are out of bounds or in incorrect order. Got: {self.awake_hours}. Ignoring this configuration.")
                return slice(0, 24)
            return slice(start, end)

    def get_default_moment(self) -> IntensityMoment:
        return IntensityMoment(self.date, self.country, self.get_bar_temporal_times())

class IntensityConfigList:
    # Rough description of the class which I had in mind below:
    # Main idea: have a base IntensityConfig object, which can be varied in a couple of different ways, described in the TOML file.
    # Have different functions that return a list of IntensityConfig objects, which are differing based on the differentiating parameters.
    #   -> i.e. Different hours for the bar chart, different dates for the diurnal chart, among others

    # Needed for singleton pattern
    _instance: Self | None = None

    # Used for the singleton pattern: return already instantiated class if it already exists,
    # otherwise create one and set the class variable to it
    def __new__(cls, *args, **kwargs) -> Self:
        if cls._instance is not None:
            return cls._instance
        instance = super().__new__(cls)
        cls._instance = instance
        return instance

    # Store the base configuration and all possible parameter tweakings based on the provided raw configuration dict,
    # which comes straight from the TOML file!
    def __init__(self, raw_config: dict[str, Any] | None = None) -> None:
        if raw_config is None and IntensityConfigList._instance is None:
            raise ValueError("Raw configuration dictionary must be provided to initialize IntensityConfigList")
        elif raw_config is None:
            # This means the singleton instance is already returned from the __new__ method, so we can just return
            return

        em_cfg: dict[str, Any] = raw_config.get("scenario", {}).get("emission", {})
        if em_cfg is None:
            raise ValueError("Emission configuration is missing in the TOML file under [scenario.emission]")
        em_cfg["name"] = "default"  # Give the base configuration a default name

        self._base_config: IntensityConfig = IntensityConfig(em_cfg)

        variants: dict[str, Any] = em_cfg.get("variants", {})

        raw_date_options: list[dict[str, int]] = variants.get("dates", [])
        self._date_options: list[date] = [self._base_config.date]  # Always include the base date as the first option
        for date_option in raw_date_options:
            if isinstance(date_option, dict) and all(k in date_option for k in ("year", "month", "day")):
                self._date_options.append(date(date_option["year"], date_option["month"], date_option["day"]))
            else:
                print(f"Warning: Invalid date option '{date_option}' in configuration. Skipping this entry.")

        self._country_options: list[str] = [self._base_config.country] + variants.get("line_countries", [])

        self._hour_options: list[int] = [self._base_config.get_bar_temporal_times()[TemporalGroup.REAL_TIME]] + variants.get("hours", [])
        raw_modes = variants.get("scheduling_modes", [])
        if not raw_modes:
            print("Warning: No scheduling modes defined in the configuration. Defaulting to ['on_demand', 'manual', 'optimal'].")
            raw_modes = [SchedulingMode.ON_DEMAND.value, SchedulingMode.MANUAL.value, SchedulingMode.OPTIMAL.value]
        if raw_modes[-1] != SchedulingMode.OPTIMAL.value:
            print(f"Warning: The last scheduling mode in the configuration is not 'optimal'. It is recommended to have 'optimal' as the last option. Got: {raw_modes[-1]}")
        self._scheduling_mode_options: list[str] = raw_modes

    def get_default_moment(self) -> IntensityMoment:
        return self._base_config.get_default_moment()

    def get_base_config(self) -> IntensityConfig:
        """
        Get a copy of the base config. If there's any value of the config needed, use the get_base_value() function instead!
        """
        return deepcopy(self._base_config)

    def get_base_value(self, attribute: str) -> Any:
        """
        Get a reference to the base config's attribute value. This should not be modified!
        """
        if not hasattr(self._base_config, attribute):
            raise AttributeError(f"Base config does not have an attribute named '{attribute}'")
        return getattr(self._base_config, attribute)

    def get_raw_country_options(self) -> list[str]:
        return self._country_options

    def get_date_options(self, include_default: bool = True, base_config: IntensityConfig | None = None) -> list[IntensityConfig]:
        """
        Get a few different date options for the line chart mainly? Maybe even bar chart tho? whatever works ig
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        # Filter out the default if requested, it should be the first option in the option list
        options = self._date_options if include_default else self._date_options[1:]

        # Make a copy of the base configuration for every date option in the configuration
        # TODO: possibly use replace instead of deepcopy? Allows for changes to be given immediately!
        result = [(deepcopy(base_config), opt) for opt in options]

        # Then, change the date for every configuration in the list to the accompanying date option
        for config, new_date in result:
            config.date = new_date
            config.name = f"date_{new_date.isoformat()}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_country_options(self, include_default: bool = True, base_config: IntensityConfig | None = None) -> list[IntensityConfig]:
        """
        Made for the line chart, so there isn't just a single country for which the emissions are calculated
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        # Filter out the default if requested, it should be the first option in the option list
        options = self._country_options if include_default else self._country_options[1:]

        # Make a copy of the base configuration for every country option in the configuration
        result = [(deepcopy(base_config), opt) for opt in options]

        # Then, change the country for every configuration in the list to the accompanying country option
        for config, new_country in result:
            config.country = new_country
            config.name = f"country_{new_country}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_hour_options(self, include_default: bool = True, override_hours: list[int] | None = None, base_config: IntensityConfig | None = None) -> list[IntensityConfig]:
        """
        Made for the bar chart, so each country can have a few different hours for the real-time temporal group!
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        # Filter out the default if requested, it should be the first option in the option list
        hour_options = self._hour_options if include_default else self._hour_options[1:]

        # Override the TOML configured hours if needed
        hour_options = override_hours if override_hours is not None else hour_options

        # Make a copy of the base configuration for every hour option in the configuration
        result = [(deepcopy(base_config), opt) for opt in hour_options]

        # Then, change the real-time hour for every configuration.
        if base_config.scheduling_mode != SchedulingMode.MANUAL:
            print("Warning: The scheduling mode is not set to 'manual'. The `get_hour_options` method is yet unable to deal with this!")

        for config, new_hour in result:
            config._bar_temporal_times[TemporalGroup.REAL_TIME] = new_hour
            config.name = f"hour_{new_hour}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_scheduling_options(self, base_config: IntensityConfig | None = None) -> list[IntensityConfig]:
        """
        Get scheduling strategy variants to compare in analysis plots.
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        seen_modes: set[SchedulingMode] = set()
        # mode_values = [self._base_config.scheduling_mode.value] + self._scheduling_mode_options
        mode_values = self._scheduling_mode_options

        assert mode_values[-1] == SchedulingMode.OPTIMAL.value, "The last scheduling mode in the configuration should be 'optimal' for proper comparison."

        configs: list[IntensityConfig] = []
        for raw_mode in mode_values:
            try:
                mode = SchedulingMode(raw_mode)
            except ValueError:
                print(f"Warning: Unknown scheduling mode '{raw_mode}' in variants. Skipping this entry.")
                continue

            if mode in seen_modes:
                continue
            seen_modes.add(mode)

            cfg = deepcopy(base_config)
            cfg.scheduling_mode = mode
            cfg.name = mode.value
            configs.append(cfg)

        return configs
