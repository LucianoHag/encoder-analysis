import numpy as np
from enum import IntEnum

## Enum definitions

class EncoderType(IntEnum):
    LOW_ENERGY = 0
    HIGH_ENERGY = 1

class NetworkType(IntEnum):
    FIXED_NETWORK = 0
    MOBILE_NETWORK = 1

class UserTerminalType(IntEnum):
    SMARTPHONE = 0
    TABLET = 1
    LAPTOP = 2
    TV = 3
    DESKTOP_PC = 4


# TODO: split up the DataStore into Configuration (e.g. independent of either encoding
# or request count values) and EncoderVariables (or smth)
class DataStore:

    def __init__(self):
        # Video parameters
        self.time_Rx = 2 * 3600
        self.time_Tx = 2 * 3600
        self.time_Tx_Rx = 0

        ## UT parameters

        # UT parameters: how many devices of device type = index
        # are receiving, sending or sending and receiving
        self.UT_Rx_count = np.array([0, 0, 0, 1, 0], dtype=np.uint32)
        self.UT_Tx_count = np.array([0, 0, 0, 0, 1], dtype=np.uint32)
        self.UT_Tx_Rx_count = np.array([0, 0, 0, 0, 0], dtype=np.uint32)

        # Energy parameters for User Terminals (UT's)
        # List contains power usage info for the following device types:
        # Smartphone, Tablet, Laptop, TV, Desktop PC
        self.p_UT_0 = np.array([0.805, 10, 20, 100, 100], dtype=np.float64)  # in W
        self.p_UT_Rx = np.array([1.524, 0, 0, 0, 0], dtype=np.float64)       # in W
        self.p_UT_Tx = np.array([1.809, 0, 0, 0, 0], dtype=np.float64)       # in W

        ## VP parameters
        # VP server parameters
        self.eta_VP = 1.08
        self.server_count = 1
        self.VP_trans_count = 1
        self.VP_Rx_count = self.VP_trans_count
        self.VP_copy_count = self.VP_trans_count * (self.server_count - 1) * 0.5
        self.VP_store_count = self.VP_copy_count + self.VP_trans_count

        # VP encoding/decoding power parameters
        self.p_VP_enc = np.array([0.2, 90000], dtype=np.float64)    # in W
        self.p_VP_dec = np.array([0.719, 24.42], dtype=np.float64)  # in W

        # VP energy usage rates parameters
        self.e_VP_store = 0.59   # Wh per MB
        self.e_VP_Rx = 0.624e-3  # Wh per MB
        self.e_VP_Tx = 0.624e-3  # Wh per MB
        self.E_VP_0 = 0.0 # TODO: this seems to nullify the calculation later below...
        # E_VP_0 = 5.57e6 # Commented in original MATLAB file...
        self.E_VP_0 = self.eta_VP * self.server_count * self.E_VP_0

        ## Network parameters

        # Power parameters for fixed networks (index 0) and mobile networks (index 1)
        self.p_NW_UT_0 = np.array([1.5, 0.2], dtype=np.float64)    # Idle power usage in W
        self.p_NW_UT_r = np.array([0.03, 0.03], dtype=np.float64)  # Power usage in W/Mbps
        self.network_type = NetworkType.FIXED_NETWORK

        self.enc_type = None

    def store_encoder_type(self, enc_type: EncoderType):
        # update condition: either no enc tpye stored yet or different one stored
        # self.enc_type is None or self.enc_type != enc_type
        # early return condition: apply DeMorgan's laws to invert condition
        # self.enc_type is not None and self.enc_type == enc_type
        if self.enc_type is not None and self.enc_type == enc_type:
            # Nothing to update
            print(f"Nothing to update! Stored enc_type: {self.enc_type}, new enc_type: {enc_type}")
            return

        # Indicate for which encoder type we're currently storing data
        self.enc_type = enc_type

        self.bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps
        # TODO: store all date from the outer loop in here, everything
        # that's commented out below:

        self.B_r = self.bit_rate * self.time_Rx / 8 # TODO: Seems to be how many bytes are received

        # TODO: figure out what's being calculated here
        self.E_VP_Rx = self.eta_VP * self.VP_Rx_count * self.bit_rate * self.time_Tx / 8 * self.e_VP_Tx
        self.E_VP_copy = self.eta_VP * self.VP_copy_count * self.B_r * self.e_VP_Tx
        self.E_VP_dec = self.eta_VP * self.VP_trans_count * self.time_Tx * self.p_VP_dec / 3600
        self.E_VP_enc = self.eta_VP * self.VP_trans_count * self.p_VP_enc / 3600 * self.time_Tx
        self.E_VP_store = self.eta_VP * self.VP_store_count * self.B_r / 8 * self.e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        self.E_NW_VP = self.VP_copy_count * self.time_Rx * (self.p_NW_UT_0[fixed] + self.p_NW_UT_r[fixed] * self.bit_rate) / 3600

    def calculate_energy_usage(self, device_count: int) -> float:
        # TODO: maybe calculate the energy usage here instead of in
        # `encoding_analysis.py`? This class already has all data lol

        # enc_type must be configured when calling this function!
        assert self.enc_type is not None, "enc_type must not be none"

        # Calculate energies for User Terminals (UT's)
        E_UT = (device_count * self.UT_Rx_count * self.time_Rx * (self.p_UT_0 + self.p_UT_Rx) +
                device_count * self.UT_Tx_count * self.time_Tx * (self.p_UT_0 + self.p_UT_Tx) +
                device_count * self.UT_Tx_Rx_count * self.time_Tx_Rx * (self.p_UT_0 + self.p_UT_Tx + self.p_UT_Rx)) / 3600

        # VP calculations
        VP_Tx_count = np.sum(device_count * self.UT_Rx_count)
        # TODO: figure out what's calculated here
        E_VP_Tx = self.eta_VP * VP_Tx_count * self.B_r * self.e_VP_Rx

        E_NW_UT = np.sum(device_count * (self.UT_Rx_count * self.time_Rx + self.UT_Tx_count * self.time_Tx + self.UT_Tx_Rx_count * self.time_Tx_Rx) *
                        (self.p_NW_UT_0[self.network_type] + self.p_NW_UT_r[self.network_type] * self.bit_rate)) / 3600

        # Calculate the total energy usage of the Network (NW) part
        E_NW = E_NW_UT + self.E_NW_VP

        # Calculate the total energy usage of the Video Provider (VP) part
        E_VP = self.E_VP_0 + E_VP_Tx + self.E_VP_Rx + self.E_VP_copy + \
                self.E_VP_dec[self.enc_type] + self.E_VP_enc[self.enc_type] + self.E_VP_store

        # Calculate the total energy usage through the individual parts
        E_total: float = np.sum(E_UT) + E_VP + E_NW

        # What the E_together array represents:
        # E_together = [
        #   total_energy,
        #   E_UT_Rx, E_UT_Tx, E_UT_TxRx,
        #   E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
        #   E_VP_dec, E_VP_enc, E_VP_store,
        #   E_NW_UT, E_NW_VP
        # ]

        # This way of putting everything together is quite shitty.
        # This should be improved, but we don't use it atm, so no hurry
        # TODO: improve when we want to use this again.
        # _E_together = np.concatenate(([E_total], E_UT,
        #                                 [self.E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
        #                                 E_VP_dec[enc_type], E_VP_enc[enc_type], E_VP_store,
        #                                 E_NW_UT, E_NW_VP]))

        return E_total
