import numpy as np
from src.data.enums import EncoderType, NetworkType, EnergyOrigin
from src.data.configuration import Configuration

class EncoderStore:

    def __init__(self, enc_type: EncoderType, config: Configuration):
        # Indicate for which encoder type we're currently storing data
        self.enc_type = enc_type
        # Just to keep a pointer to the configuration, in a short variable name
        self.c = config

        self.bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps

        self.B_r = self.bit_rate * config.time_Rx / 8 # TODO #4: Seems to be how many bytes are received

        # TODO #4: figure out what's being calculated here
        self.E_VP_Rx = config.eta_VP * config.VP_Rx_count * self.bit_rate * config.time_Tx / 8 * config.e_VP_Tx
        self.E_VP_copy = config.eta_VP * config.VP_copy_count * self.B_r * config.e_VP_Tx
        self.E_VP_dec = config.eta_VP * config.VP_trans_count * config.time_Tx * config.p_VP_dec / 3600
        self.E_VP_enc = config.eta_VP * config.VP_trans_count * config.p_VP_enc / 3600 * config.time_Tx
        self.E_VP_store = config.eta_VP * config.VP_store_count * self.B_r / 8 * config.e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        self.E_NW_VP = config.VP_copy_count * config.time_Rx * (config.p_NW_UT_0[fixed] + config.p_NW_UT_r[fixed] * self.bit_rate) / 3600

    def calculate_energy_components(self, device_count: int) -> list[float]:
        # enc_type must be configured when calling this function!
        assert self.enc_type is not None, "enc_type must not be none"

        # Calculate energies for User Terminals (UT's)
        E_UT = (device_count * self.c.UT_Rx_count * self.c.time_Rx * (self.c.p_UT_0 + self.c.p_UT_Rx) +
                device_count * self.c.UT_Tx_count * self.c.time_Tx * (self.c.p_UT_0 + self.c.p_UT_Tx) +
                device_count * self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx * (self.c.p_UT_0 + self.c.p_UT_Tx + self.c.p_UT_Rx)) / 3600

        # VP calculations
        VP_Tx_count = np.sum(device_count * self.c.UT_Rx_count)
        # TODO #4: figure out what's calculated here
        E_VP_Tx = self.c.eta_VP * VP_Tx_count * self.B_r * self.c.e_VP_Rx

        E_NW_UT = np.sum(device_count * (self.c.UT_Rx_count * self.c.time_Rx + self.c.UT_Tx_count * self.c.time_Tx + self.c.UT_Tx_Rx_count * self.c.time_Tx_Rx) *
                        (self.c.p_NW_UT_0[self.c.network_type] + self.c.p_NW_UT_r[self.c.network_type] * self.bit_rate)) / 3600

        # Calculate the total energy usage of the Network (NW) part
        E_NW = E_NW_UT + self.E_NW_VP

        # Calculate the total energy usage of the Video Provider (VP) part
        E_VP = self.c.E_VP_0 + E_VP_Tx + self.E_VP_Rx + self.E_VP_copy + \
                self.E_VP_dec[self.enc_type] + self.E_VP_enc[self.enc_type] + self.E_VP_store

        # Calculate the total energy usage through the individual parts
        # E_total: float = np.sum(E_UT) + E_VP + E_NW

        origin_list: list[float] = list()
        origin_list.insert(EnergyOrigin.USER_TERMINAL, np.sum(E_UT))
        origin_list.insert(EnergyOrigin.VIDEO_PROVIDER, E_VP)
        origin_list.insert(EnergyOrigin.NETWORK, E_NW)

        return origin_list

    def calculate_energy_usage(self, device_count: int) -> float:
        components = self.calculate_energy_components(device_count)
        return sum(components)

    def calculate_emissions(self, device_count: int, energy_intensity: float) -> float:
        energy = self.calculate_energy_usage(device_count)
        return energy * energy_intensity