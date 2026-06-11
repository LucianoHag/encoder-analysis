from datetime import date
from enum import IntEnum
from typing import Self

class TemporalGroup(IntEnum):
    REAL_TIME = 0
    PRE_PROCESSED = 1
    DISTRIBUTION = 2
    CONTINOUS = 3

class IntensityConfig:
    def __init__(self, date: date, country: str, hours: list[int])-> None:
        if len(hours) != len(TemporalGroup):
            raise ValueError(f"Length of hours list must be equal to the number of temporal groups ({len(TemporalGroup)}), but got {len(hours)}")
        self.date = date
        self.country = country
        self.hours = hours

    @classmethod
    def get_default_config(cls) -> Self:
        # TODO: get this from the TOML configuration instead
        return cls(date(2026, 6, 1), "NL", [12, 12, 12, 12])
