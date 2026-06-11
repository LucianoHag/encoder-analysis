from .fetch import IntensityResponse, fetch_intensity, fetch_intensity_for_date
from datetime import date, datetime, timedelta
from ..parsing.toml_config import TomlConfig
from functools import lru_cache
from .config import IntensityConfig, TemporalGroup

# TODO:
# Allow for multiplication of energy usage with carbon intensity to get emissions values.
# We want the intensity to be dependent on the country & time of day.
# --> This should be specified in the configuration file, with different times & countries possible for the different temporal groups
# Probably good to do some caching to avoid making many API calls, but not important for now
# Should also the amount of time different operations take, as things taking more than an hour are not represented by a single intensity value,
# but rather a range of values that should then be averaged over the time range of the operation. (something to worry about later I guess)

# General implementation idea
# 1. Add a class EnergyIntensity that implements multiplication with energy usage to get emissions
# 2. Add a function to create an EnergyIntensity object from a given temporal group
# --> This function will fetch the intensity data for the specified country and time range based on the configuration & return an EnergyIntensity object
# 3. Add an Enum to represent the different temporal groups, and pass this as parameter to the function that creates the EnergyIntensity object

class EnergyIntensity:

    # def __init__(self, country: str, time_range: tuple[datetime, datetime]):
    def __init__(self, country: str, intensity_data: IntensityResponse):
        self.country = country
        self.intensity_data = intensity_data

    def __mul__(self, energy_usage: float) -> float:
        # TODO: Implement the actual multiplication logic, which will depend on how the intensity data is structured and how we want to average it over the time range
        intensity = self.intensity_data.data[0].intensity
        return energy_usage * intensity

    def __rmul__(self, energy_usage: float) -> float:
        return self.__mul__(energy_usage)

    def __imul__(self, energy_usage: float) -> float:
        return self.__mul__(energy_usage)

    def __truediv__(self, other: float) -> float:
        intensity = self.intensity_data.data[0].intensity
        return intensity / other

    def __itruediv__(self, other: float) -> float:
        return self.__truediv__(other)

    def __rtruediv__(self, other: float) -> float:
        intensity = self.intensity_data.data[0].intensity
        return other / intensity

@lru_cache(maxsize=None)
# def create_energy_intensity(temporal_group: TemporalGroup, config: IntensityConfig | None = None) -> EnergyIntensity:
def create_energy_intensity(temporal_group: TemporalGroup, config: IntensityConfig | None = None) -> float:

    if config is None:
        config = IntensityConfig.get_default_config()
    start_date = date(config.date.year, config.date.month, config.date.day)

    intensity = fetch_intensity_for_date(config.country, start_date)
    hour = config.hours[temporal_group.value]

    # intensity_pt2 = fetch_intensity_for_date(config.country, start_date + timedelta(days=1))
    # print(f"Fetched intensity data for {config.country} on {start_date}")
    # print(f"Intensity data: {intensity.data}")
    # intensity = intensity_pt1 + intensity_pt2
    # intensity = intensity.get_slice(datetime.combine(start_date, config.hours[temporal_group]))
    # intensity_data = fetch_intensity(config.country, start_date, end_date)

    return intensity[hour].intensity # TODO: this is a hack to get the intensity for the specific hour, should be replaced with a proper implementation that averages over the time range of the operation

def get_length(temporal_group: TemporalGroup) -> int:
    config = TomlConfig.toml_config

    if temporal_group == TemporalGroup.REAL_TIME:
        return config.get("video", {}).get("time_Rx", 0)
    elif temporal_group == TemporalGroup.PRE_PROCESSED:
        return config.get("video", {}).get("time_Rx", 0)
    elif temporal_group == TemporalGroup.DISTRIBUTION:
        return config.get("video", {}).get("time_Tx", 0)
    else:  ## temporal_group == TemporalGroup.CONTINOUS
        return 86400 # 24 hours in seconds


