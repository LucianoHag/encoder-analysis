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

class DataClass:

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
        if self.enc_type is not None and not self.enc_type == enc_type:
            # Nothing to update
            return

        # Indicate for which encoder type we're currently storing data
        self.enc_type = enc_type

        self.bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps
        # TODO: store all date from the outer loop in here, everything
        # that's commented out below:

        # B_r = bit_rate * d.time_Rx / 8 # TODO: Seems to be how many bytes are received

        # TODO: figure out what's being calculated here
        # E_VP_Rx = d.eta_VP * d.VP_Rx_count * bit_rate * d.time_Tx / 8 * d.e_VP_Tx
        # E_VP_copy = d.eta_VP * d.VP_copy_count * B_r * d.e_VP_Tx
        # E_VP_dec = d.eta_VP * d.VP_trans_count * d.time_Tx * d.p_VP_dec / 3600
        # E_VP_enc = d.eta_VP * d.VP_trans_count * d.p_VP_enc / 3600 * d.time_Tx
        # E_VP_store = d.eta_VP * d.VP_store_count * B_r / 8 * d.e_VP_store

        # # We assume fixed networks between data centers
        # fixed = NetworkType.FIXED_NETWORK
        # E_NW_VP = d.VP_copy_count * d.time_Rx * (d.p_NW_UT_0[fixed] + d.p_NW_UT_r[fixed] * bit_rate) / 3600

    def calculate_energy_usage(self, num_requests: int) -> float:
        # TODO: maybe calculate the energy usage here instead of in
        # `encoding_analysis.py`? This class already has all data lol
        ...
