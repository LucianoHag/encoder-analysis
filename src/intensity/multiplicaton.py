from .cache import get_daily_intensity
from datetime import timedelta
from ..parsing.toml_config import TomlConfig
from .config import IntensityMoment, TemporalGroup
from math import ceil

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


