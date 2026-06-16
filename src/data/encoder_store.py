import numpy as np

from src.intensity.config import IntensityMoment
from .enums import NetworkType, EnergyOrigin
import src.data.configuration as cfg
from src.intensity.multiplicaton import create_energy_intensity
from src.intensity.config import TemporalGroup

class EncoderConfig:

    def __init__(self, name: str, bit_rate: float, p_dec: float, p_enc: float):
        self.bit_rate = bit_rate
        self.p_dec = p_dec
        self.p_enc = p_enc
        self.name = name

class EncoderStore:

    def __init__(self, enc_config: EncoderConfig, config: cfg.Configuration) -> None:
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

    def calculate_energy_components(self, device_count: int, intensities: dict[TemporalGroup, float] | None = None) -> list[float]:
        # Calculate energies for User Terminals (UT's)
        # First line: The energy used by the devices for receiving a video
        # Second line: The energy used by the devices for transmitting a video
        # Third line: The energy used by devices both sending and receiving a video
        E_UT = (device_count * self.c.UT_Rx_count * self.c.time_Rx * (self.c.p_UT_0 + self.c.p_UT_Rx) +
                device_count * self.c.UT_Tx_count * self.c.time_Tx * (self.c.p_UT_0 + self.c.p_UT_Tx) +
                device_count * self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx * (self.c.p_UT_0 + self.c.p_UT_Tx + self.c.p_UT_Rx)) / 3600
        E_UT = np.sum(E_UT)

        # VP calculations
        VP_Tx_count = np.sum(device_count * self.c.UT_Rx_count)
        # E_VP_Tx: The energy used by the video provider for sending the video to consumers
        E_VP_Tx = self.c.eta_VP * VP_Tx_count * self.B_r * self.c.e_VP_Rx

        # E_NW_UT: the energy usage for the network nodes dealing with user requests (in kWh)
        # First line: The amount of devices multiplied with the array of devices receiving, transmitting and doing both, multiplied with the time this is done for
        # Second line: The network power usage as a linear, E = ax + b, function, where x is the bit rate, and a and b are customizable parameters based on the type of network used
        E_NW_UT = np.sum(device_count * (self.c.UT_Rx_count * self.c.time_Rx + self.c.UT_Tx_count * self.c.time_Tx + self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx) *
                        (self.c.p_NW_UT_0[self.c.network_type] + self.c.p_NW_UT_r[self.c.network_type] * self.bit_rate)) / 3600

        # If intensities is not None, we're calculating emissions, and need to multiply these values!
        if intensities is not None:
            E_UT *= intensities[TemporalGroup.REAL_TIME]
            E_VP_Tx *= intensities[TemporalGroup.REAL_TIME]
            E_NW_UT *= intensities[TemporalGroup.REAL_TIME]

        # Calculate the total energy usage of the Network (NW) part
        E_NW = E_NW_UT + self.E_NW_VP

        # Calculate the total energy usage of the Video Provider (VP) part
        # It sums up all individual parts on the Video provider side that consume energy
        E_VP = self.c.E_VP_0 + E_VP_Tx + self.E_VP_Rx + self.E_VP_copy + \
                self.E_VP_dec + self.E_VP_enc + self.E_VP_store

        # Calculate the total energy usage through the individual parts
        # E_total: float = np.sum(E_UT) + E_VP + E_NW

        origin_list: list[float] = list()
        origin_list.insert(EnergyOrigin.USER_TERMINAL, E_UT)
        origin_list.insert(EnergyOrigin.VIDEO_PROVIDER, E_VP)
        origin_list.insert(EnergyOrigin.NETWORK, E_NW)

        return origin_list

    def multiply_emissions(self, intensities: dict[TemporalGroup, float]) -> None:
        """
        Multiply the energy usage of each component with the energy intensity of the corresponding temporal group, to get the carbon emissions for each component.
        """
        self.E_VP_Rx    *= intensities[TemporalGroup.REAL_TIME]

        self.E_VP_copy  *= intensities[TemporalGroup.DISTRIBUTION]
        self.E_NW_VP    *= intensities[TemporalGroup.DISTRIBUTION]

        self.E_VP_dec   *= intensities[TemporalGroup.PRE_PROCESSED]
        self.E_VP_enc   *= intensities[TemporalGroup.PRE_PROCESSED]

        self.E_VP_store *= intensities[TemporalGroup.CONTINOUS]
        return

    def divide_emissions(self, intensities: dict[TemporalGroup, float]) -> None:
        """
        Divide the emissions values by the energy intensity of the corresponding temporal group, to get back the energy usage for each component.
        """
        self.E_VP_Rx    = self.E_VP_Rx / intensities[TemporalGroup.REAL_TIME]

        self.E_VP_copy  = self.E_VP_copy / intensities[TemporalGroup.DISTRIBUTION]
        self.E_NW_VP    = self.E_NW_VP / intensities[TemporalGroup.DISTRIBUTION]

        self.E_VP_dec   = self.E_VP_dec / intensities[TemporalGroup.PRE_PROCESSED]
        self.E_VP_enc   = self.E_VP_enc / intensities[TemporalGroup.PRE_PROCESSED]

        self.E_VP_store = self.E_VP_store / intensities[TemporalGroup.CONTINOUS]

        return


    def calculate_energy_usage(self, device_count: int) -> float:
        components = self.calculate_energy_components(device_count)
        return sum(components)

    def calculate_emissions(self, device_count: int, moment: IntensityMoment) -> float:
        # Turn calculated energy usages into emissions values
        # Setup intensities for the functions to use
        intensities = {
            TemporalGroup.REAL_TIME: create_energy_intensity(TemporalGroup.REAL_TIME, moment),
            TemporalGroup.PRE_PROCESSED: create_energy_intensity(TemporalGroup.PRE_PROCESSED, moment),
            TemporalGroup.DISTRIBUTION: create_energy_intensity(TemporalGroup.DISTRIBUTION  , moment),
            TemporalGroup.CONTINOUS: create_energy_intensity(TemporalGroup.CONTINOUS, moment)
        }

        # Actually calculate the emissions
        self.multiply_emissions(intensities)
        emissions = self.calculate_energy_components(device_count, intensities)

        # Divide the emissions back to get the energy usage, to keep the state of this object consistent for future calculations
        self.divide_emissions(intensities)

        return sum(emissions)

    def __repr__(self) -> str:
        return f"<EncoderStore object with name: {self.name} and bit rate {self.enc_cfg.bit_rate:.2f} Mbps>"

    @property
    def name(self):
        return self.enc_cfg.name

class EncoderList:

    def __init__(self, cfgs: list[EncoderConfig], config: cfg.Configuration) -> None:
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

