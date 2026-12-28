from collections.abc import Iterator
from typing import Any, Self

from src.data.parameter_config import ParameterConfig
from src.intensity.config import IntensityConfig

from .encoder_store import (
    EncoderData,
    EncoderEmissions,
    EncoderMeasurement,
    EncoderStore,
)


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
            if len(item) == 0:
                raise KeyError(f"No item found with name '{key}'")
            return item[0]

        raise ValueError(f"Invalid key type: {type(key)}, with value: {key}")

    # Would've been nice to have had in __getitem__(), but dealing
    # with two separate return types is annoying so yeah, separate function it is lol
    def get_slice(self, slice: slice) -> list[T]:
        return self.items[slice]

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


class EncoderList(GenericList[EncoderStore]):
    def __init__(self, cfgs: list[EncoderData], config: ParameterConfig) -> None:
        encoders = list(map(lambda cfg: EncoderStore(cfg, config), cfgs))
        super().__init__(encoders)

    @classmethod
    def from_raw_config(cls, raw_config: dict[str, Any], config: ParameterConfig) -> Self:

        encoders: list[dict] = raw_config["encoders"]
        mapped_encoders = list(map(lambda x: EncoderData(x["name"], x["bit_rate"], x["power_dec"], x["power_enc"]), encoders))

        if raw_config["meta"]["fixed_encoders"]:
            # If we want to append the fixed encoders to the mapped encoders, we can do that here:
            # encoder_cfgs: list[EncoderData] = cls._fixed_encoder_configs()
            # encoder_cfgs.extend(mapped_encoders)
            # If we don't want to append, but instead only have the fixed encoders:
            return cls.get_fixed_encoders(config)
        else:
            encoder_cfgs = mapped_encoders

        return cls(encoder_cfgs, config)

    @classmethod
    def get_fixed_encoders(cls, config: ParameterConfig) -> Self:
        encoder_cfgs = cls._fixed_encoder_configs()
        return cls(encoder_cfgs, config)

    @classmethod
    def _fixed_encoder_configs(cls) -> list[EncoderData]:
        return [
            EncoderData("High Energy Encoder", 32, 24.42, 90_000),
            EncoderData("Low Energy Encoder", 80, 0.719, 0.2),
        ]


class EmissionsList(GenericList[EncoderEmissions]):
    def __init__(self, encoders: EncoderList, config: IntensityConfig | int) -> None:
        emissions_list = [EncoderEmissions(enc, config) for enc in encoders]
        super().__init__(emissions_list)


class MeasurementList(GenericList[EncoderMeasurement]):
    def __init__(
        self,
        measurements: list[dict],
        config: ParameterConfig,
        view_config: int | IntensityConfig | None = None,
    ) -> None:
        measurements_list = [
            EncoderMeasurement(m, config, view_config) for m in measurements
        ]
        super().__init__(measurements_list)


def get_encoder_value(
    list: EncoderList | EmissionsList | MeasurementList,
    selector: str | int | tuple[int, int] | None,
) -> EncoderStore | EncoderEmissions:
    # Encoder to be selected, specified in one of three ways:
    # 1. Name of the encoder, from the encoders array;
    # 2. Index of the encoder in the encoders array (0-indexed);
    # 3. An array of 2 numbers; number 1 signifies the index of the encoder in the measurements array (0-indexed),
    #    and number 2 specifies the exact measurement to be used from this array of measurements (0-indexed)

    if selector is None:
        raise ValueError("Encoder selector cannot be None")

    if isinstance(selector, tuple) and isinstance(list, MeasurementList):
        if len(selector) != 2:
            raise ValueError(
                f"Encoder selector as a tuple must have exactly 2 elements. Got: {selector}"
            )

        measurement_index, measurement_subindex = selector
        if not (0 <= measurement_index < len(list)):
            raise IndexError(
                f"Measurement index {measurement_index} is out of bounds for the measurements list of length {len(list)}."
            )
        measurement = list[measurement_index]

        if not (0 <= measurement_subindex < len(measurement)):
            raise IndexError(
                f"Measurement subindex {measurement_subindex} is out of bounds for the measurements in the selected measurement."
            )
        return measurement[(False, measurement_subindex)]

    elif isinstance(selector, int | str) and isinstance(
        list, (EncoderList, EmissionsList)
    ):
        return list[selector]

    raise ValueError(f"Invalid encoder selector: {selector}")
