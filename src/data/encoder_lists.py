from typing import Iterator

from .encoder_store import EncoderStore, EncoderConfig, EncoderEmissions, EncoderMeasurement
from src.intensity.config import IntensityConfig
from src.data.parameter_config import ParameterConfig

class GenericList[T]:
    def __init__(self, items: list[T]) -> None:
        self.items: list[T] = items

    def __getitem__(self, key: int | str) -> T:
        # Simple integer indexing
        if isinstance(key, int):
            return self.items[key]
        # Indexing by name is also possible
        elif isinstance(key, str):
            item = [x for x in self.items if getattr(x, "name", "") == key]
            return item[0]
        raise ValueError

    # Would've been nice to have had in __getitem__(), but dealing
    # with two separate return types is annoying so yeah, separate function it is lol
    def get_slice(self, slice: slice) -> list[T]:
        return self.items[slice]

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

class EncoderList(GenericList[EncoderStore]):
    def __init__(self, cfgs: list[EncoderConfig], config: ParameterConfig) -> None:
        encoders = list(map(lambda cfg: EncoderStore(cfg, config), cfgs))
        super().__init__(encoders)

class EmissionsList(GenericList[EncoderEmissions]):
    def __init__(self, encoders: EncoderList, config: IntensityConfig | int) -> None:
        emissions_list = [EncoderEmissions(enc, config) for enc in encoders]
        super().__init__(emissions_list)

class MeasurementList(GenericList[EncoderMeasurement]):
    def __init__(self, measurements: list[dict], config: ParameterConfig, view_config: int | IntensityConfig | None = None) -> None:
        measurements_list = [EncoderMeasurement(m, config, view_config) for m in measurements]
        super().__init__(measurements_list)
