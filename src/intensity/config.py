from datetime import date
from enum import IntEnum
from typing import Any, Self
from copy import deepcopy

class TemporalGroup(IntEnum):
    REAL_TIME = 0
    PRE_PROCESSED = 1
    DISTRIBUTION = 2
    # Special case: Not bound to a specific hour
    CONTINOUS = 3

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

        # TODO: Handle None case for this dict & combine parsing with the parsing of the
        # temporal offset & fixed dicts, as they're mostly the same thing...
        # When doing so: make sure there's always data for each temporal group in the enum (except Continuous ofc)!!!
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

        offset_dict: dict[str, int] | None = em_cfg.get("temporal_offset") ## type: ignore
        fixed_dict: dict[str, int] | None  = em_cfg.get("temporal_fixed")  ## type: ignore
        self.use_temporal_offset: bool | None = em_cfg.get("use_temporal_offset", None)

        if self.use_temporal_offset == None:
            print("Warning: 'use_temporal_offset' is not configured. Inferring from defined dicts in configuration file...")
            if fixed_dict is not None:
                if offset_dict is not None:
                    print("Warning: Both 'temporal_offset' and 'temporal_fixed' are defined in the configuration. Cannot infer 'use_temporal_offset'. Defaulting to False.")
                    self.temporal_offset = {TemporalGroup.PRE_PROCESSED: offset_dict.get("pre_processed", 0), TemporalGroup.DISTRIBUTION: offset_dict.get("distribution", 0)}
                self.use_temporal_offset = False
                self.temporal_fixed = {TemporalGroup.PRE_PROCESSED: fixed_dict.get("pre_processed", self.__default_hour), TemporalGroup.DISTRIBUTION: fixed_dict.get("distribution", self.__default_hour)}
            elif offset_dict is not None:
                self.use_temporal_offset = True
                self.temporal_offset = {TemporalGroup.PRE_PROCESSED: offset_dict.get("pre_processed", 0), TemporalGroup.DISTRIBUTION: offset_dict.get("distribution", 0)}
            else:
                print("Warning: Could not infer 'use_temporal_offset' from configuration. Defaulting to False.")
                self.use_temporal_offset = False
                self.temporal_fixed = {TemporalGroup.DISTRIBUTION: self.__default_hour, TemporalGroup.PRE_PROCESSED: self.__default_hour}
        else:

            if self.use_temporal_offset and offset_dict is None:
                print("Warning: 'use_temporal_offset' is set to True, but 'temporal_offset' is not defined in the configuration. Defaulting to 0 for all variable temporal groups.")
                self.temporal_offset = {TemporalGroup.PRE_PROCESSED: 0, TemporalGroup.DISTRIBUTION: 0}
            if not self.use_temporal_offset and fixed_dict is None:
                print("Warning: 'use_temporal_offset' is set to False, but 'temporal_fixed' is not defined in the configuration. Defaulting to default hour for all variable temporal groups.")
                self.temporal_fixed = {TemporalGroup.PRE_PROCESSED: self.__default_hour, TemporalGroup.DISTRIBUTION: self.__default_hour}

            if offset_dict is not None:
                self.temporal_offset = {TemporalGroup.PRE_PROCESSED: offset_dict.get("pre_processed", 0), TemporalGroup.DISTRIBUTION: offset_dict.get("distribution", 0)}
            if fixed_dict is not None:
                self.temporal_fixed = {TemporalGroup.PRE_PROCESSED: fixed_dict.get("pre_processed", self.__default_hour), TemporalGroup.DISTRIBUTION: fixed_dict.get("distribution", self.__default_hour)}

        self.view_count = em_cfg.get("view_count", self.__default_view_count)
        self.name = em_cfg.get("name", "default")

    # def _set_temporal_hours(self, )

    def __convert_raw_temporal_times(self, raw_times: dict[str, int]) -> dict[TemporalGroup, int]:
        """
        Convert a raw dictionary of temporal times from the configuration file into a dictionary
        with TemporalGroup keys and integer hour values.
        """
        converted_times: dict[TemporalGroup, int] = {tg: self.__default_hour for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS}
        for k, v in raw_times.items():
            if k == "real_time":
                converted_times[TemporalGroup.REAL_TIME] = v
            elif k == "pre_processed":
                converted_times[TemporalGroup.PRE_PROCESSED] = v
            elif k == "distribution":
                converted_times[TemporalGroup.DISTRIBUTION] = v
            else:
                print(f"Warning: Unknown temporal group '{k}' in bar_temporal_times configuration. Skipping this entry.")
        return converted_times

    def filter_countries(self, countries: list[str]) -> list[str]:
        if not self.country_filter:
            return countries
        else:
            # return [country for country in countries if country in self.country_filter]
            return [country for country in self.country_filter if country in countries]

    def get_temporal_times(self, hour: int) -> list[int]:
        # TODO: (optional) ensure that the returned hours for the pre-processed & distribution groups are lower than the real-time hour,
        # since you'll always need to distribute & process _before_ a user can watch the video of course.
        # This can be done by subtracting 24 from the pre-processed & distribution hours until they are lower than the real-time hour,
        # since fetching intensity can already work with negative hours (it'll fetch days before if the hours are negative)
        if self.use_temporal_offset:
            return [hour, hour + self.temporal_offset[TemporalGroup.PRE_PROCESSED], hour + self.temporal_offset[TemporalGroup.DISTRIBUTION]]
        else:
            return [hour, self.temporal_fixed[TemporalGroup.PRE_PROCESSED], self.temporal_fixed[TemporalGroup.DISTRIBUTION]]

    def get_bar_temporal_times(self) -> list[int]:
        return [self._bar_temporal_times[tg] for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS]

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

        variants = em_cfg.get("variants", {})

        raw_date_options: list[dict[str, int]] = variants.get("dates", [])
        self._date_options: list[date] = [self._base_config.date]  # Always include the base date as the first option
        for date_option in raw_date_options:
            if isinstance(date_option, dict) and all(k in date_option for k in ("year", "month", "day")):
                self._date_options.append(date(date_option["year"], date_option["month"], date_option["day"]))
            else:
                print(f"Warning: Invalid date option '{date_option}' in configuration. Skipping this entry.")

        self._country_options: list[str] = [self._base_config.country] + variants.get("line_countries", [])

        self._hour_options: list[int] = [self._base_config.get_bar_temporal_times()[TemporalGroup.REAL_TIME]] + variants.get("hours", [])
        self._offset_hours = variants.get("offset_hours", True)

    def get_default_moment(self) -> IntensityMoment:
        return self._base_config.get_default_moment()

    def get_base_config(self) -> IntensityConfig:
        return self._base_config

    def get_date_options(self, include_default: bool = True) -> list[IntensityConfig]:
        """
        Get a few different date options for the line chart mainly? Maybe even bar chart tho? whatever works ig
        """
        # Filter out the default if requested, it should be the first option in the option list
        options = self._date_options if include_default else self._date_options[1:]

        # Make a copy of the base configuration for every date option in the configuration
        result = [(deepcopy(self._base_config), opt) for opt in options]

        # Then, change the date for every configuration in the list to the accompanying date option
        for config, new_date in result:
            config.date = new_date
            config.name = f"date_{new_date.isoformat()}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_country_options(self, include_default: bool = True) -> list[IntensityConfig]:
        """
        Made for the line chart, so there isn't just a single country for which the emissions are calculated
        """
        # Filter out the default if requested, it should be the first option in the option list
        options = self._country_options if include_default else self._country_options[1:]

        # Make a copy of the base configuration for every country option in the configuration
        result = [(deepcopy(self._base_config), opt) for opt in options]

        # Then, change the country for every configuration in the list to the accompanying country option
        for config, new_country in result:
            config.country = new_country
            config.name = f"country_{new_country}"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_hour_options(self, include_default: bool = True, override_hours: list[int] | None = None) -> list[IntensityConfig]:
        """
        Made for the bar chart, so each country can have a few different hours for the real-time temporal group!
        """
        # Filter out the default if requested, it should be the first option in the option list
        hour_options = self._hour_options if include_default else self._hour_options[1:]

        # Override the TOML configured hours if needed
        hour_options = override_hours if override_hours is not None else hour_options

        # Make a copy of the base configuration for every hour option in the configuration
        result = [(deepcopy(self._base_config), opt) for opt in hour_options]

        # Then, change the hours for every configuration in the list to the accompanying hour option
        for config, new_hour in result:
            if self._offset_hours:
                current_hours = config.get_bar_temporal_times()
                # By subtracting `update_value` from all hours, we ensure the original time is removed,
                # and the new hour is set as the new value, while keeping al relative differences for the
                # non-real time temporal groups!
                update_value = current_hours[TemporalGroup.REAL_TIME] - new_hour
                config._bar_temporal_times = {TemporalGroup(tg): (hour - update_value) for tg, hour in enumerate(current_hours)}
                config.name = f"hour_{new_hour}_offset"
            else:
                # Keep the other temporal gropus equal, as we're using fixed hours!
                config._bar_temporal_times[TemporalGroup.REAL_TIME] = new_hour
                config.name = f"hour_{new_hour}_fixed"

        # Finally, return only the list of configurations
        return [config for config, _ in result]

    def get_offset_options(self) -> list[IntensityConfig]:
        """
        Get three options: One config with an offset of 0 (aka, on-demand encoding),
        one config with some offset hours, one with fixed hours,
        Can be used to show the effectiveness of "smart scheduling".
        The no-offset config is the very first config returned
        """

        result = [deepcopy(self._base_config) for _ in range(3)]
        # We have three scenario's:
        # 1. No scheduling: no offset, no fixed hours (aka, on-demand encoding)
        # 2. Offset scheduling: some offset, no fixed hours (aka, smart scheduling)
        # 3. Fixed scheduling: no offset, but fixed hours (aka, dumb scheduling)
        # We need to represent this in the three configs in the result list, somehow...

        result[0].name = "no_scheduling"
        result[0].use_temporal_offset = True
        result[0].temporal_offset = {TemporalGroup.PRE_PROCESSED: 0, TemporalGroup.DISTRIBUTION: 0}

        result[1].name = "offset_scheduling"
        result[1].use_temporal_offset = True
        if result[1].temporal_offset is None:
            print("Warning: 'temporal_offset' is not defined in the configuration for the offset scheduling scenario. Defaulting to -3 for both temporal groups.")
            result[1].temporal_offset = {TemporalGroup.PRE_PROCESSED: -3, TemporalGroup.DISTRIBUTION: -3}

        result[2].name = "fixed_scheduling"
        result[2].use_temporal_offset = False
        if result[2].temporal_fixed is None:
            print("Warning: 'temporal_fixed' is not defined in the configuration for the fixed scheduling scenario. Defaulting to 12 for both temporal groups.")
            result[2].temporal_fixed = {TemporalGroup.PRE_PROCESSED: 12, TemporalGroup.DISTRIBUTION: 12}

        return result

