from .fetch import IntensityResponse
from .cache import get_daily_intensity
from datetime import timedelta
from ..parsing.toml_config import TomlConfig
# from functools import lru_cache
from .config import IntensityMoment, TemporalGroup
from math import ceil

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

# @lru_cache(maxsize=None)
# Lmao, 0 cache hits; forget about it
def create_energy_intensity(temporal_group: TemporalGroup, moment: IntensityMoment | None = None) -> float:
    """
    Gathers the intensity for this temporal group at the given IntensityMoment
    """
    if moment is None:
        moment = IntensityMoment.get_default_moment()
    fetch_date = moment.date

    if temporal_group == TemporalGroup.PRE_PROCESSED or temporal_group == TemporalGroup.DISTRIBUTION:
        # Ensure preprocessed & distribution moments happen before real-time streaming
        difference = moment.hours[temporal_group.value] - moment.hours[TemporalGroup.REAL_TIME.value]
        if difference > 0: # Difference > 0 means pre-processed or distribution happens _before_ real-time streaming, which is impossible, so we fix it
            days_difference = ceil(difference / 24)
            fetch_date -= timedelta(days=days_difference)

    # Correct for negative or >24 hour values in the temporal times, by adjusting the fetched date accordingly
    hour = moment.hours[temporal_group.value] if temporal_group != TemporalGroup.CONTINOUS else 0
    days_offset = 0
    while hour > 23:
        hour -= 24
        days_offset += 1
    while hour < 0:
        hour += 24
        days_offset -= 1
    fetch_date += timedelta(days=days_offset)

    intensity_result = get_daily_intensity(moment.country, fetch_date)

    intensity: float
    if temporal_group == TemporalGroup.CONTINOUS:
        # For continuous operations, we want to average the intensity over the entire day
        intensity = sum(data_point.intensity for data_point in intensity_result) / len(intensity_result)
    else:
        # TODO: this is a hack to get the intensity for the specific hour, should be replaced
        # with a proper implementation that averages over the time range of the operation
        intensity = intensity_result[hour].intensity

    return intensity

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


