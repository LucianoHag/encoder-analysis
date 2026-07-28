from enum import Enum
import numpy as np
from typing import Callable

from src.intensity.config import IntensityConfig, IntensityMoment
from src.demand.demand_curve import DemandCurve
from .enums import NetworkType, EnergyOrigin
import src.data.parameter_config as cfg
from src.intensity.multiplicaton import create_energy_intensity
from src.intensity.config import TemporalGroup

class EncoderConfig:

    def __init__(self, name: str, bit_rate: float, p_dec: float, p_enc: float):
        self.bit_rate = bit_rate
        self.p_dec = p_dec
        self.p_enc = p_enc
        self.name = name

class EncoderStore:

    def __init__(self, enc_config: EncoderConfig, config: cfg.ParameterConfig) -> None:
        # Indicate for which encoder type we're currently storing data
        self.enc_cfg = enc_config
        # Just to keep a pointer to the configuration, in a short variable name
        self.c = config

        # Store the bit-rate of this config
        self.bit_rate = enc_config.bit_rate

        # Calculate the total number of megabytes sent for the amount of time watched
        self.B_r = self.bit_rate * config.time_Rx / 8

        # E_VP_Rx: the energy used by the video provider by receiving out the given video for Tx amount of time
        self.E_VP_Rx = config.eta_VP * config.VP_Rx_count * self.bit_rate * config.time_Tx / 8 * config.e_VP_Tx
        # E_VP_copy: the energy used by the video provider to send copies to surrogate servers
        self.E_VP_copy = config.eta_VP * config.VP_copy_count * self.B_r * config.e_VP_Tx
        # E_VP_dec: the energy used by the video provider to decode videos (in kWh)
        self.E_VP_dec = config.eta_VP * config.VP_trans_count * config.time_Tx * enc_config.p_dec / 3600
        # E_VP_enc: the energy used by the video provider to encode video's (in kWh)
        self.E_VP_enc = config.eta_VP * config.VP_trans_count * enc_config.p_enc / 3600 * config.time_Tx
        # E_VP_store: the energy used by the video stream provider to store the video for 1 year
        self.E_VP_store = config.eta_VP * config.VP_store_count * self.B_r / 8 * config.e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        self.E_NW_VP = config.VP_copy_count * config.time_Rx * (config.p_NW_UT_0[fixed] + config.p_NW_UT_r[fixed] * self.bit_rate) / 3600

    def calculate_energy_components(self, device_count: int) -> list[float]:
        # Calculate energies for User Terminals (UT's)
        E_UT = self._calc_E_UT(device_count)

        # VP calculations
        E_VP_Tx = self._calc_E_VP_Tx(device_count)

        # E_NW_UT: the energy usage for the network nodes dealing with user requests (in kWh)
        E_NW_UT = self._calc_E_NW_UT(device_count)

        # Calculate the total energy usage of the Network (NW) part
        E_NW = E_NW_UT + self.E_NW_VP

        # Calculate the total energy usage of the Video Provider (VP) part
        # It sums up all individual parts on the Video provider side that consume energy
        E_VP = self.c.E_VP_0 + E_VP_Tx + self.E_VP_Rx + self.E_VP_copy + \
                self.E_VP_dec + self.E_VP_enc + self.E_VP_store

        origin_list: list[float] = list()
        origin_list.insert(EnergyOrigin.USER_TERMINAL, E_UT)
        origin_list.insert(EnergyOrigin.VIDEO_PROVIDER, E_VP)
        origin_list.insert(EnergyOrigin.NETWORK, E_NW)

        return origin_list

    def _calc_E_UT(self, device_count: int) -> float:
        # Calculate energies for User Terminals (UT's)
        # First line: The energy used by the devices for receiving a video
        # Second line: The energy used by the devices for transmitting a video
        # Third line: The energy used by devices both sending and receiving a video
        E_UT = (device_count * self.c.UT_Rx_count * self.c.time_Rx * (self.c.p_UT_0 + self.c.p_UT_Rx) +
                device_count * self.c.UT_Tx_count * self.c.time_Tx * (self.c.p_UT_0 + self.c.p_UT_Tx) +
                device_count * self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx * (self.c.p_UT_0 + self.c.p_UT_Tx + self.c.p_UT_Rx)) / 3600
        return np.sum(E_UT)

    def _calc_E_VP_Tx(self, device_count: int) -> float:
        VP_Tx_count = np.sum(device_count * self.c.UT_Rx_count)
        # E_VP_Tx: The energy used by the video provider for sending the video to consumers
        E_VP_Tx = self.c.eta_VP * VP_Tx_count * self.B_r * self.c.e_VP_Rx
        return E_VP_Tx

    def _calc_E_NW_UT(self, device_count: int) -> float:
        # E_NW_UT: the energy usage for the network nodes dealing with user requests (in kWh)
        # First line: The amount of devices multiplied with the array of devices receiving, transmitting and doing both, multiplied with the time this is done for
        # Second line: The network power usage as a linear, E = ax + b, function, where x is the bit rate, and a and b are customizable parameters based on the type of network used
        E_NW_UT = np.sum(device_count * (self.c.UT_Rx_count * self.c.time_Rx + self.c.UT_Tx_count * self.c.time_Tx + self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx) *
                        (self.c.p_NW_UT_0[self.c.network_type] + self.c.p_NW_UT_r[self.c.network_type] * self.bit_rate)) / 3600
        return E_NW_UT


    def calculate_energy_usage(self, device_count: int) -> float:
        components = self.calculate_energy_components(device_count)
        return sum(components)

    def __repr__(self) -> str:
        return f"<EncoderStore object with name: {self.name} and bit rate {self.enc_cfg.bit_rate:.2f} Mbps>"

    @property
    def name(self):
        return self.enc_cfg.name

    @property
    def config(self):
        return self.c

class EncoderList:
    # TODO: maybe extract the ..List classes into an abstract base class, with each a unique constructor? Then I don't need to copy over all the dunder methods

    def __init__(self, cfgs: list[EncoderConfig], config: cfg.ParameterConfig) -> None:
        self.encoders = list(map(lambda cfg: EncoderStore(cfg, config), cfgs))

    def __getitem__(self, key: int | str) -> EncoderStore:
        # Simple integer indexing
        if isinstance(key, int):
            return self.encoders[key]
        # Indexing by name is also possible
        elif isinstance(key, str):
            item = [x for x in self.encoders if x.name == key]
            return item[0]
        raise ValueError

    # Would've been nice to have had in __getitem__(), but dealing
    # with two separate return types is annoying so yeah, separate function it is lol
    def get_slice(self, slice: slice) -> list[EncoderStore]:
        return self.encoders[slice]

    def __iter__(self):
        return iter(self.encoders)

    def __len__(self):
        return len(self.encoders)

class EncoderEmissions:

    def __init__(self, store: EncoderStore, view_config: int | IntensityConfig) -> None:
        # TODO: determine how to initialize this class, it kind of makes sense to have a instantiated EncoderStore object passed in, but maybe then it's best to not extend the class?
        # Have to figure something out...
        self.store = store

        if isinstance(view_config, IntensityConfig):
            max_view_count: int = view_config.max_view_count
        else:
            max_view_count: int = view_config

        demand_curve = DemandCurve()
        view_counts = [demand_curve.from_max(max_view_count, i) for i in range(24)]

        self.E_UT: list[float] = [store._calc_E_UT(view_count) for view_count in view_counts]
        self.E_VP_Tx: list[float] = [store._calc_E_VP_Tx(view_count) for view_count in view_counts]
        self.E_NW_UT: list[float] = [store._calc_E_NW_UT(view_count) for view_count in view_counts]

    def get_emissions(self, intensities: dict[TemporalGroup, float], real_time_hour: int) -> list[float]:
        """
        Multiply the energy usage of each component with the energy intensity of the corresponding temporal group, to get the carbon emissions for each component.
        """
        assert self.E_NW_UT is not None, "Energy components have not been stored yet. Should have been calculated during instantiation of the class!"
        assert self.E_UT is not None, "Energy components have not been stored yet. Should have been calculated during instantiation of the class!"
        assert self.E_VP_Tx is not None, "Energy components have not been stored yet. Should have been calculated during instantiation of the class!"
        assert 0 <= real_time_hour <= 23, "Real time hour must be between 0 and 23"

        # Shorthand for the store object, just to increase readability of the code below
        store = self.store

        C_VP_Rx    = store.E_VP_Rx * intensities[TemporalGroup.REAL_TIME]

        C_VP_copy  = store.E_VP_copy * intensities[TemporalGroup.DISTRIBUTION]
        C_NW_VP    = store.E_NW_VP * intensities[TemporalGroup.DISTRIBUTION]

        C_VP_dec   = store.E_VP_dec * intensities[TemporalGroup.PRE_PROCESSED]
        C_VP_enc   = store.E_VP_enc * intensities[TemporalGroup.PRE_PROCESSED]

        C_VP_store = store.E_VP_store * intensities[TemporalGroup.CONTINOUS]
        C_VP_0     = store.c.E_VP_0 * intensities[TemporalGroup.REAL_TIME]

        C_UT       = self.E_UT[real_time_hour] * intensities[TemporalGroup.REAL_TIME]
        C_VP_Tx    = self.E_VP_Tx[real_time_hour] * intensities[TemporalGroup.REAL_TIME]
        C_NW_UT    = self.E_NW_UT[real_time_hour] * intensities[TemporalGroup.REAL_TIME]

        C_VP = C_VP_0 + C_VP_Tx + C_VP_Rx + C_VP_copy + C_VP_dec + C_VP_enc + C_VP_store

        origin_list: list[float] = list()
        origin_list.insert(EnergyOrigin.USER_TERMINAL, C_UT)
        origin_list.insert(EnergyOrigin.VIDEO_PROVIDER, C_VP)
        origin_list.insert(EnergyOrigin.NETWORK, C_NW_UT + C_NW_VP)

        return origin_list

    def calculate_emissions(self, moment: IntensityMoment) -> float:

        intensities = self.calculate_intensities(moment)
        emissions = self.get_emissions(intensities, moment.hours[TemporalGroup.REAL_TIME])

        return sum(emissions)

    @classmethod
    def calculate_intensities(cls, moment: IntensityMoment) -> dict[TemporalGroup, float]:
        intensities = {
            TemporalGroup.REAL_TIME: create_energy_intensity(TemporalGroup.REAL_TIME, moment),
            TemporalGroup.PRE_PROCESSED: create_energy_intensity(TemporalGroup.PRE_PROCESSED, moment),
            TemporalGroup.DISTRIBUTION: create_energy_intensity(TemporalGroup.DISTRIBUTION  , moment),
            TemporalGroup.CONTINOUS: create_energy_intensity(TemporalGroup.CONTINOUS, moment)
        }
        return intensities

    @property
    def name(self):
        return self.store.name

class EmissionsList:

    def __init__(self, encoders: EncoderList, config: IntensityConfig | int) -> None:
        self.encoders = list(map(lambda enc: EncoderEmissions(enc, config), encoders))

    def __getitem__(self, key: int | str) -> EncoderEmissions:
        # Simple integer indexing
        if isinstance(key, int):
            return self.encoders[key]
        # Indexing by name is also possible
        elif isinstance(key, str):
            item = [x for x in self.encoders if x.name == key]
            return item[0]
        raise ValueError

    # Would've been nice to have had in __getitem__(), but dealing
    # with two separate return types is annoying so yeah, separate function it is lol
    def get_slice(self, slice: slice) -> list[EncoderEmissions]:
        return self.encoders[slice]

    def __iter__(self):
        return iter(self.encoders)

    def __len__(self):
        return len(self.encoders)


class Metric(Enum):
    ENERGY = 1
    EMISSIONS = 2
    VMAF = 3
    BIT_RATE = 4

class EncoderMeasurement:

    def __init__(self, information: dict, config: cfg.ParameterConfig, view_config: int | IntensityConfig | None = None) -> None:
        self.base_name = information.get("base_name", "")

        names = information.get("names", [])
        bit_rates = information.get("bit_rates", [])

        power_encs = information.get("power_encs", [])
        power_decs = information.get("power_decs", [])

        # Store the configs for easy data retrieval, and the stores for easy energy/emissions calculations
        self.configs = [EncoderConfig(f"{self.base_name}_{name}", bit_rate, p_dec, p_enc) for name, bit_rate, p_dec, p_enc in zip(names, bit_rates, power_decs, power_encs)]
        self.stores = [EncoderStore(cfg, config) for cfg in self.configs]

        if view_config is not None:
            self.emissions = [EncoderEmissions(store, view_config) for store in self.stores]

        self.vmafs = information.get("vmafs", [])


        length = len(self.stores)
        if not all(len(lst) == length for lst in [self.configs, self.vmafs]):
            raise ValueError("All lists in the encoder measurement must have the same length.")

    def get_encoder(self, metric: Metric, get_best: bool = True, filter: Callable[[int | float], bool] | None = None) -> EncoderStore | None:
        metric_lst = enumerate(self.get_metric(metric))

        filtered_list = list(metric_lst) if filter is None else [val for val in metric_lst if filter(val[1])]

        if len(filtered_list) == 0:
            return None

        func = max if get_best else min
        index, value = func(filtered_list, key=lambda x: x[1])

        return self.stores[index]

    def get_emissions(self, metric: Metric, get_best: bool = True, filter: Callable[[int | float], bool] | None = None) -> EncoderEmissions | None:
        metric_lst = enumerate(self.get_metric(metric))

        filtered_list = list(metric_lst) if filter is None else [val for val in metric_lst if filter(val[1])]

        if len(filtered_list) == 0:
            return None

        func = max if get_best else min
        index, value = func(filtered_list, key=lambda x: x[1])

        return self.emissions[index]

    def get_metric(self, metric: Metric) -> list[float]:
        if metric == Metric.ENERGY:
            raise NotImplementedError("Energy metric is not implemented yet.")
        elif metric == Metric.EMISSIONS:
            raise NotImplementedError("Emissions metric is not implemented yet.")
        elif metric == Metric.VMAF:
            return self.vmafs
        elif metric == Metric.BIT_RATE:
            return [config.bit_rate for config in self.configs]
        else:
            raise ValueError(f"Unknown metric: {metric}")

class MeasurementList:

    def __init__(self, measurements: list[dict], config: cfg.ParameterConfig, view_config: int | IntensityConfig | None = None) -> None:
        self.measurements = list(map(lambda m: EncoderMeasurement(m, config, view_config), measurements))

    def __getitem__(self, key: int | str) -> EncoderMeasurement:
        # Simple integer indexing
        if isinstance(key, int):
            return self.measurements[key]
        # Indexing by name is also possible
        elif isinstance(key, str):
            item = [x for x in self.measurements if x.base_name == key]
            return item[0]
        raise ValueError

    # Would've been nice to have had in __getitem__(), but dealing
    # with two separate return types is annoying so yeah, separate function it is lol
    def get_slice(self, slice: slice) -> list[EncoderMeasurement]:
        return self.measurements[slice]

    def __iter__(self):
        return iter(self.measurements)

    def __len__(self):
        return len(self.measurements)
