from pathlib import Path
from toml import load
from typing import Any
import pandas as pd
from pandas import DataFrame
import numpy as np
from datetime import datetime
from enum import IntEnum

class TomlConfig:

    toml_config: dict[str, Any] = {}

    @classmethod
    def load_config(cls, toml_path: Path):
        config = load(toml_path)
        cls.toml_config = config

        # global toml_config
        # print(f"global config: {toml_config}")
        # toml_config = config
        # print(f"global config: {toml_config}")
        # for key, val in config.items():
        #     toml_config[key] = val

        return config

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> bool:
        """
        TODO #1: Make sure the config is valid & contains at least the parameters we need.

        This is the first step into converting the TOML config into a Python class, for later use.
        """
        return False

class IntensityType(IntEnum):
    DIRECT = 0
    LIFE_CYCLE = 1

class IntensityConfig:

    def __init__(self, path: Path, direct_intensity: bool = True):
        config = pd.read_csv(path, parse_dates=[0], usecols=[0,4,5,6,7], index_col=0)
        self.time_config: DataFrame = config
        self.intensity_type = IntensityType.DIRECT if direct_intensity else IntensityType.LIFE_CYCLE

    def get_intensity(self, time: datetime) -> float:
        assert time.year == 2024, "Date must be in 2024!"
        if time.minute != 0:
            print("Minutes will be truncated!")
        if time.second != 0:
            print("Seconds will be truncated")
        if time.microsecond != 0:
            print("Microseconds will be truncated")

        truncated_time: np.datetime64 = np.datetime64(time, 'h')


        val: float = self.time_config.loc[truncated_time].iloc[self.intensity_type]

        print(f"Dataframe value: {val}")
        return val

    def get_intensity_range(self, start_time: datetime, end_time: datetime):
        assert start_time.year == 2024, "Time range must start in 2024!"
        assert end_time.year == 2024, "Time range must end in 2024!"
        start_trunc = np.datetime64(start_time)
        end_trunc = np.datetime64(end_time)

        # First get the range of dates
        series = self.time_config.loc[start_trunc:end_trunc]

        # Then, get either the direct or life cycle intensity column using iloc
        # Truncate the last value (using [:-1]), as the range end is included in the `.loc[]` call above.
        series = series.iloc[:-1, self.intensity_type].to_numpy()

        return series

    # Kept for documentation purposes for now...
    # def parse_energy_usages(self, path: Path):
    #     # TODO #11
    #     # Parse the energy usages .csv file from electricity maps using the pandas library:
    #     frame = pd.read_csv(path, parse_dates=[0], usecols=[0,4,5,6,7], index_col=0)
    #     self.intensity = frame
    #     # (maybe switch out usecols to names as opposed to indices...)
    #     # Then, do something with it... Dunno what exactly though

    #     # For example, index as such:
    #     sub_frame = frame[np.datetime64('2024-01-01'):np.datetime64('2024-01-02')]
    #     print(sub_frame)
    #     # Then filter out the last value (range is inclusive on both sides!!)
    #     # sub_frame = sub_frame.iloc[:-1, :] OR sub_frame.truncate(after=np.datetime('2024-01-02'))

    #     # With this dataframe, you can index a specific date tin the following manner:
    #     # row = sub_frame.loc[np.datetime64('2024-01-01 13:30:15', 'h')]
    #     # Here, the 'h' in the np.datetime64 constructor ensures the time is rounded down to the nearest hour,
    #     # to ensure there's an entry present in the dataframe for that hour.


