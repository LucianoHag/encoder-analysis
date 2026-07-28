
from typing import Self


class DemandCurve:
    """
    A class which has knowledge of when streaming is done, and allows calculations
    to be aware of this demand curve when calculating energy usages for streaming,
    happening at any given hour of the day.

    The demand curve class uses a simple model where the demand curve as a percentage
    doesn't change between different days, but is simply shifted up or down depending
    on the total number of views for that day.
    """

    __instance: Self | None = None

    def __new__(cls, *args, **kwargs):
        if cls.__instance is None:
            cls.__instance = super().__new__(cls)
        return cls.__instance

    def __init__(self, request_percentages: list[float] | None = None):
        assert self.__instance is not None, "Singleton instance can never be None (apparently...)"
        is_instantiated = getattr(self.__instance, 'request_percentages', None) is not None

        if request_percentages is None and not is_instantiated:
            raise ValueError("Request percentages must be provided for the first instantiation of DemandCurve.")
        elif is_instantiated:
            return

        assert request_percentages is not None, "Request percentages not being None should logically be covered by the checks before this assertion."

        if len(request_percentages) != 24:
            raise ValueError("Request percentages must be a list of 24 values, one for each hour of the day.")
        self.request_percentages = request_percentages

        self.max_hour = self.request_percentages.index(max(self.request_percentages))
        self.total_percentage = sum(self.request_percentages)

    def from_max(self, max_views: int, hour: int) -> int:
        """
        Given the maximum number of views for a given hour within the day,
        calculate the number of views for the requested hour, based on the demand curve.
        """
        assert 0 <= hour <= 23, "Hour must be between 0 and 23"

        return round(max_views * self.request_percentages[hour] / self.request_percentages[self.max_hour])

    def from_total(self, total_views: int, hour: int) -> int:
        """
        Given the total number of views for a given day, calculate the number of views
        for the requested hour, based on the demand curve.
        """
        assert 0 <= hour <= 23, "Hour must be between 0 and 23"

        return round(total_views * self.request_percentages[hour] / self.total_percentage)
