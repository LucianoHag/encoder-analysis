from datetime import date
from enum import IntEnum
from typing import Any, Self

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
        moment = IntensityConfig().get_default_moment()
        return cls(moment.date, moment.country, moment.hours) # IDK why I need to do this, but otherwise it complains about the return type so yeah... ¯\_(ツ)_/¯

class IntensityConfig:
    """
    A Python class representation of all configuration elements related to 'live' (API-based) carbon intensity data,
    as defined in the TOML configuration file.
    """

    config: Self | None = None
    # Default fallbacks if the configuration is not properly defined in the TOML file
    default_date = date(2024, 6, 1)
    default_country = "NL"
    default_hour = 12

    def __new__(cls, *args, **kwargs) -> Self:
        if cls.config is not None:
            return cls.config
        instance = super().__new__(cls)
        cls.config = instance
        return instance

    def __init__(self, raw_config: dict[str, Any] | None = None) -> None:
        # if IntensityConfig.config is not None:
        #     self = IntensityConfig.config
        #     return

        if raw_config is None and IntensityConfig.config is None:
            raise ValueError("Raw configuration dictionary must be provided to initialize IntensityConfig")
        elif raw_config is None:
            # This means the singleton instance is already returned from the __new__ method, so we can just return
            return

        em_cfg: dict[str, Any] = raw_config.get("scenario", {}).get("emission", {})
        if em_cfg is None:
            raise ValueError("Emission configuration is missing in the TOML file under [scenario.emission]")

        # Store the date for which to fetch the intensity data. If the date is not properly configured, use a default date and print a warning.
        date_dict = em_cfg.get("date", {})
        if not all(k in date_dict for k in ("year", "month", "day")):
            print(f"Emission date configuration is incomplete. Expected keys: 'year', 'month', 'day'. Got: {date_dict}")
            default_date = self.default_date
            print(f"Using default date: {default_date}")
            self.date = default_date
        else:
            self.date: date = date(date_dict["year"], date_dict["month"], date_dict["day"])

        self.country_filter = em_cfg.get("countries", [])
        self.country = em_cfg.get("country", self.default_country)  # Set to default if not specified

        temp_times_dict: dict[str, int] = em_cfg.get("temporal_times", {})
        self.__bar_temporal_times: dict[TemporalGroup, int] = {tg: self.default_hour for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS}  # Default to default_hour for all variable temporal groups
        for k, v in temp_times_dict.items():
            if k == "real_time":
                self.__bar_temporal_times[TemporalGroup.REAL_TIME] = v
            elif k == "pre_processed":
                self.__bar_temporal_times[TemporalGroup.PRE_PROCESSED] = v
            elif k == "distribution":
                self.__bar_temporal_times[TemporalGroup.DISTRIBUTION] = v
            else:
                print(f"Warning: Unknown temporal group '{k}' in bar_temporal_times configuration. Skipping this entry.")

        if em_cfg.get("use_temporal_offset") == None:
            print("Warning: 'use_temporal_offset' is not configured. Inferring from defined dicts in configuration file...")
            offset_dict: dict[str, int] | None = em_cfg.get("temporal_offset") ## type: ignore
            fixed_dict: dict[str, int] | None  = em_cfg.get("temporal_fixed")  ## type: ignore
            if offset_dict is not None and fixed_dict is not None:
                print("Warning: Both 'temporal_offset' and 'temporal_fixed' are defined in the configuration. Cannot infer 'use_temporal_offset'. Defaulting to False.")
                self.use_temporal_offset = False
                self.temporal_fixed = {TemporalGroup.DISTRIBUTION: self.default_hour, TemporalGroup.PRE_PROCESSED: self.default_hour}
            elif offset_dict is not None and fixed_dict is None:
                self.use_temporal_offset = True
                self.temporal_offset = {TemporalGroup.PRE_PROCESSED: offset_dict.get("pre_processed", 0), TemporalGroup.DISTRIBUTION: offset_dict.get("distribution", 0)}
            elif offset_dict is None and fixed_dict is not None:
                self.use_temporal_offset = False
                self.temporal_fixed = {TemporalGroup.PRE_PROCESSED: fixed_dict.get("pre_processed", self.default_hour), TemporalGroup.DISTRIBUTION: fixed_dict.get("distribution", self.default_hour)}
            else:
                print("Warning: Could not infer 'use_temporal_offset' from configuration. Defaulting to False.")
                self.use_temporal_offset = False
                self.temporal_fixed = {TemporalGroup.DISTRIBUTION: self.default_hour, TemporalGroup.PRE_PROCESSED: self.default_hour}
        else:
            self.use_temporal_offset = em_cfg.get("use_temporal_offset", False)
            if self.use_temporal_offset:
                offset_dict: dict[str, int] = em_cfg.get("temporal_offset", {})
                self.temporal_offset = {TemporalGroup.PRE_PROCESSED: offset_dict.get("pre_processed", 0), TemporalGroup.DISTRIBUTION: offset_dict.get("distribution", 0)}
            else:
                fixed_dict: dict[str, int] = em_cfg.get("temporal_fixed", {})
                self.temporal_fixed = {TemporalGroup.PRE_PROCESSED: fixed_dict.get("pre_processed", self.default_hour), TemporalGroup.DISTRIBUTION: fixed_dict.get("distribution", self.default_hour)}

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
        return [self.__bar_temporal_times[tg] for tg in TemporalGroup if tg != TemporalGroup.CONTINOUS]

    def get_default_moment(self) -> IntensityMoment:
        return IntensityMoment(self.date, self.country, self.get_bar_temporal_times())
