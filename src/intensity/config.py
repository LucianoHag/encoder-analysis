from src.intensity.fetch import get_country_name
from copy import deepcopy
from datetime import date
from enum import IntEnum, StrEnum
from typing import Any, Self

from src.intensity.hour_resolvers import (
    resolve_forecast_times,
    resolve_historical_times,
    resolve_optimal_times,
)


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


class IntensityMoment:
    def __init__(self, date: date, country: str, hours: list[int]) -> None:
        if len(hours) != len(TemporalGroup) - 1:
            raise ValueError(
                f"Length of hours list must be equal to the number of variable temporal groups: ({len(TemporalGroup) - 1}), but got {len(hours)}"
            )
        self.date = date
        self.country = country
        self.hours = hours

    @classmethod
    def get_default_moment(cls) -> Self:
        moment = IntensityConfigList().get_default_moment()
        return cls(
            moment.date, moment.country, moment.hours
        )  # IDK why I need to do this, but otherwise it complains about the return type so yeah... ¯\_(ツ)_/¯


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
            print(
                f"Emission date configuration is incomplete. Expected keys: 'year', 'month', 'day'. Got: {date_dict}"
            )
            default_date = self.__default_date
            print(f"Using default date: {default_date}")
            self.date = default_date
        else:
            self.date: date = date(
                date_dict["year"], date_dict["month"], date_dict["day"]
            )

        self.country_filter = em_cfg.get("countries", [])
        self.country: str = em_cfg.get(
            "country", self.__default_country
        )  # Set to default if not specified

        temp_times_dict: dict[str, int] = em_cfg.get("temporal_times", {})
        self._bar_temporal_times: dict[TemporalGroup, int] = {
            tg: self.__default_hour
            for tg in TemporalGroup
            if tg != TemporalGroup.CONTINOUS
        }  # Default to default_hour for all variable temporal groups
        for k, v in temp_times_dict.items():
            if k == "real_time":
                self._bar_temporal_times[TemporalGroup.REAL_TIME] = v
            elif k == "pre_processed":
                self._bar_temporal_times[TemporalGroup.PRE_PROCESSED] = v
            elif k == "distribution":
                self._bar_temporal_times[TemporalGroup.DISTRIBUTION] = v
            else:
                print(
                    f"Warning: Unknown temporal group '{k}' in bar_temporal_times configuration. Skipping this entry."
                )

        # Keep compatibility with legacy config keys, but ignore them.
        if "temporal_offset" in em_cfg or "use_temporal_offset" in em_cfg:
            print(
                "Warning: 'temporal_offset' and 'use_temporal_offset' are deprecated and ignored."
            )

        raw_mode = em_cfg.get("scheduling_mode", SchedulingMode.MANUAL.value)
        try:
            self.scheduling_mode = SchedulingMode(raw_mode)
        except ValueError:
            print(
                f"Warning: Unknown scheduling mode '{raw_mode}'. Defaulting to '{SchedulingMode.MANUAL.value}'."
            )
            self.scheduling_mode = SchedulingMode.MANUAL

        manual_dict: dict[str, int] | None = em_cfg.get("temporal_manual")
        if manual_dict is None:
            print(
                "Warning: 'temporal_manual' is not defined in the configuration. Defaulting to default hour for all variable temporal groups."
            )
            self.temporal_manual = {
                TemporalGroup.PRE_PROCESSED: self.__default_hour,
                TemporalGroup.DISTRIBUTION: self.__default_hour,
            }
        else:
            self.temporal_manual = {
                TemporalGroup.PRE_PROCESSED: manual_dict.get(
                    "pre_processed", self.__default_hour
                ),
                TemporalGroup.DISTRIBUTION: manual_dict.get(
                    "distribution", self.__default_hour
                ),
            }

        self.max_view_count = em_cfg.get("max_view_count", self.__default_view_count)
        self.name = em_cfg.get("name", "default")

        self.awake_hours = em_cfg.get("awake_hours", None)
        if self.awake_hours is not None and (
            not isinstance(self.awake_hours, list) or len(self.awake_hours) != 2
        ):
            print(
                f"Warning: 'awake_hours' should be a list of two integers. Got: {self.awake_hours}. Ignoring this configuration."
            )
            self.awake_hours = None

        # Encoder to use for emissions calculation, specified in one of three ways:
        # 1. Name of the encoder, from the encoders array;
        # 2. Index of the encoder in the encoders array (0-indexed);
        # 3. An array of 2 numbers; number 1 signifies the index of the encoder in the measurements array (0-indexed),
        #    and number 2 specifies the exact measurement to be used from this array of measurements (0-indexed)
        # TODO: figure out how we can get an encoder here... :thinking:
        selector: str | int | list[int] | None = em_cfg.get("encoder", None)
        if (
            isinstance(selector, list)
            and len(selector) == 2
            and all(isinstance(i, int) for i in selector)
        ):
            self.encoder_selector = (selector[0], selector[1])
        elif isinstance(selector, (str, int)):
            self.encoder_selector = selector
        else:
            print(
                f"Warning: 'encoder' should be a string, an integer, or a list of two integers. Got: {selector}. Ignoring this configuration."
            )
            self.encoder_selector = None

    def filter_countries(self, countries: list[str]) -> list[str]:
        if not self.country_filter:
            return countries
        else:
            return [country for country in self.country_filter if country in countries]

    def get_temporal_times(self, hour: int) -> list[int]:
        match self.scheduling_mode:
            case SchedulingMode.ON_DEMAND:
                return self._resolve_on_demand_times(hour)
            case SchedulingMode.MANUAL:
                return self._resolve_manual_times(hour)
            case SchedulingMode.OPTIMAL:
                return resolve_optimal_times(hour, self.date, self.country)
            case SchedulingMode.HISTORICAL:
                return resolve_historical_times(hour, self.date, self.country)
            case SchedulingMode.FORECAST:
                return resolve_forecast_times(hour, self.date, self.country)
            case _:
                raise ValueError(f"Unknown scheduling mode: {self.scheduling_mode}")

    def _resolve_on_demand_times(self, hour: int) -> list[int]:
        return [hour, hour, hour]

    def _resolve_manual_times(self, hour: int) -> list[int]:
        return [
            hour,
            self.temporal_manual[TemporalGroup.PRE_PROCESSED],
            self.temporal_manual[TemporalGroup.DISTRIBUTION],
        ]

    def get_bar_temporal_times(self) -> list[int]:
        return [
            self._bar_temporal_times[tg]
            for tg in TemporalGroup
            if tg != TemporalGroup.CONTINOUS
        ]

    def get_awake_hours(self) -> slice:
        if self.awake_hours is None:
            return slice(
                0, 24
            )  # Default to the full range of hours if awake_hours is not defined
        else:
            start, end = self.awake_hours
            if not (0 <= start < end <= 23):
                print(
                    f"Warning: 'awake_hours' values are out of bounds or in incorrect order. Got: {self.awake_hours}. Ignoring this configuration."
                )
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
        assert self._instance is not None, (
            "Singleton instance can never be None (apparently...)"
        )
        is_instantiated = getattr(self._instance, "_base_config", None) is not None

        if raw_config is None and not is_instantiated:
            raise ValueError(
                "Raw configuration dictionary must be provided to initialize IntensityConfigList"
            )
        elif is_instantiated:
            # This means the singleton instance is already returned from the __new__ method, so we can just return
            return

        assert raw_config is not None, (
            "Raw configuration not being None should logically be covered by the checks before this assertion"
        )

        em_cfg: dict[str, Any] = raw_config.get("scenario", {}).get("emission", {})
        if em_cfg is None:
            raise ValueError(
                "Emission configuration is missing in the TOML file under [scenario.emission]"
            )
        em_cfg["name"] = "default"  # Give the base configuration a default name

        self._base_config: IntensityConfig = IntensityConfig(em_cfg)

        variants: dict[str, Any] = em_cfg.get("variants", {})

        raw_date_options: list[dict[str, int]] = variants.get("dates", [])
        self._date_options: list[date] = [
            self._base_config.date
        ]  # Always include the base date as the first option
        for date_option in raw_date_options:
            if isinstance(date_option, dict) and all(
                k in date_option for k in ("year", "month", "day")
            ):
                self._date_options.append(
                    date(date_option["year"], date_option["month"], date_option["day"])
                )
            else:
                print(
                    f"Warning: Invalid date option '{date_option}' in configuration. Skipping this entry."
                )

        self._country_options: list[str] = [self._base_config.country] + variants.get(
            "line_countries", []
        )

        self._hour_options: list[int] = [
            self._base_config.get_bar_temporal_times()[TemporalGroup.REAL_TIME]
        ] + variants.get("hours", [])
        raw_modes = variants.get("scheduling_modes", [])
        if not raw_modes:
            print(
                "Warning: No scheduling modes defined in the configuration. Defaulting to ['on_demand', 'manual', 'optimal']."
            )
            raw_modes = [
                SchedulingMode.ON_DEMAND.value,
                SchedulingMode.MANUAL.value,
                SchedulingMode.OPTIMAL.value,
            ]
        if raw_modes[-1] != SchedulingMode.OPTIMAL.value:
            print(
                f"Warning: The last scheduling mode in the configuration is not 'optimal'. It is recommended to have 'optimal' as the last option. Got: {raw_modes[-1]}"
            )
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
            raise AttributeError(
                f"Base config does not have an attribute named '{attribute}'"
            )
        return getattr(self._base_config, attribute)

    def get_raw_country_options(self) -> list[str]:
        return self._country_options

    def get_date_options(
        self, include_default: bool = True, base_config: IntensityConfig | None = None
    ) -> list[IntensityConfig]:
        """
        Get a few different date options for the line chart mainly? Maybe even bar chart tho? whatever works ig
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        # Filter out the default if requested, it should be the first option in the option list
        options = self._date_options if include_default else self._date_options[1:]

        # Make a copy of the base configuration for every date option in the configuration
        result = [(deepcopy(base_config), opt) for opt in options]

        # Then, change the date for every configuration in the list to the accompanying date option
        for config, new_date in result:
            config.date = new_date
            config.name = f"{new_date.isoformat()}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_country_options(
        self, include_default: bool = True, base_config: IntensityConfig | None = None
    ) -> list[IntensityConfig]:
        """
        Made for the line chart, so there isn't just a single country for which the emissions are calculated
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        # Filter out the default if requested, it should be the first option in the option list
        options = (
            self._country_options if include_default else self._country_options[1:]
        )

        # Make a copy of the base configuration for every country option in the configuration
        result = [(deepcopy(base_config), opt) for opt in options]

        # Then, change the country for every configuration in the list to the accompanying country option
        for config, new_country in result:
            config.country = new_country
            config.name = f"{get_country_name(new_country)}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_hour_options(
        self,
        include_default: bool = True,
        override_hours: list[int] | None = None,
        base_config: IntensityConfig | None = None,
    ) -> list[IntensityConfig]:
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
        for config, new_hour in result:
            config._bar_temporal_times[TemporalGroup.REAL_TIME] = new_hour
            config.name = f"{new_hour:02d}:00"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_scheduling_options(
        self, base_config: IntensityConfig | None = None
    ) -> list[IntensityConfig]:
        """
        Get scheduling strategy variants to compare in analysis plots.
        """
        # Allow for base config to be overridden if desired
        base_config = base_config if base_config is not None else self._base_config

        seen_modes: set[SchedulingMode] = set()
        # mode_values = [self._base_config.scheduling_mode.value] + self._scheduling_mode_options
        mode_values = self._scheduling_mode_options

        assert mode_values[-1] == SchedulingMode.OPTIMAL.value, (
            "The last scheduling mode in the configuration should be 'optimal' for proper comparison."
        )

        configs: list[IntensityConfig] = []
        for raw_mode in mode_values:
            try:
                mode = SchedulingMode(raw_mode)
            except ValueError:
                print(
                    f"Warning: Unknown scheduling mode '{raw_mode}' in variants. Skipping this entry."
                )
                continue

            if mode in seen_modes:
                continue
            seen_modes.add(mode)

            cfg = deepcopy(base_config)
            cfg.scheduling_mode = mode
            cfg.name = mode.value
            configs.append(cfg)

        return configs
