from .fetch import fetch_intensity
from datetime import datetime
from enum import Enum
from ..parsing.toml_config import TomlConfig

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

class TemporalGroup(Enum):
    REAL_TIME = "real_time"
    PRE_PROCESSED = "pre_processed"
    DISTRIBUTION = "distribution"
    CONTINOUS = "continuous"

class EnergyIntensity:

    def __init__(self, country: str, time_range: tuple[datetime, datetime]):
        self.country = country
        self.time_range = time_range
        self.intensity_data = fetch_intensity(country, time_range[0], time_range[1])

    def __mul__(self, energy_usage: float) -> float:
        # TODO: Implement the actual multiplication logic, which will depend on how the intensity data is structured and how we want to average it over the time range
        intensity = self.intensity_data.data[0].intensity
        return energy_usage * intensity

def create_energy_intensity(temporal_group: TemporalGroup) -> EnergyIntensity:
    # config = TomlConfig.toml_config

    # Hard-coded stuff for now...
    country = "NL"
    time_range = datetime(2026, 1, 1, 12), datetime(2026, 1, 2, 12)
    return EnergyIntensity(country, time_range)


def get_length(temporal_group: TemporalGroup) -> int:
    config = TomlConfig.toml_config

    if temporal_group == TemporalGroup.REAL_TIME:
        return config.get("video", {}).get("time_Rx", 0)
    elif temporal_group == TemporalGroup.PRE_PROCESSED:
        return config.get("video", {}).get("time_Rx", 0)
    elif temporal_group == TemporalGroup.DISTRIBUTION:
        return config.get("video", {}).get("time_Tx", 0)
    elif temporal_group == TemporalGroup.CONTINOUS:
        return 86400 # 24 hours in seconds




