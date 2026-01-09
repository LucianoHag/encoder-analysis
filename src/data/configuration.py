import numpy as np
from typing import Any
from src.data.enums import NetworkType

class Configuration:

    def __init__(self, config: dict[str, Any]):
        """
        Turn the given config into a Configuration class
        """
        assert len(config) > 0, "config must not be empty"

        # Video parameters
        video = config["video"]
        self.time_Rx = video["time_Rx"]
        self.time_Tx = video["time_Tx"]
        self.time_Tx_Rx = video["time_Tx_Rx"]

        ## UT parameters

        # UT parameters: how many devices of device type = index
        # are receiving, sending or sending and receiving
        ut = config["ut"]
        self.UT_Rx_count = np.array(ut["Rx_count"], dtype=np.uint64)
        self.UT_Tx_count = np.array(ut["Tx_count"], dtype=np.uint64)
        self.UT_Tx_Rx_count = np.array(ut["Tx_Rx_count"], dtype=np.uint64)

        # Energy parameters for User Terminals (UT's)
        # List contains power usage info for the following device types:
        # Smartphone, Tablet, Laptop, TV, Desktop PC
        p_ut = ut["power"]
        self.p_UT_0 = np.array(p_ut["idle"], dtype=np.float64)  # in W
        self.p_UT_Rx = np.array(p_ut["Rx"], dtype=np.float64)   # in W
        self.p_UT_Tx = np.array(p_ut["Rx"], dtype=np.float64)   # in W

        ## VP parameters
        # VP server parameters
        vp = config["vp"]
        self.eta_VP = vp["eta"]
        self.server_count = vp["server_count"]
        self.VP_trans_count = vp["trans_count"]
        self.VP_Rx_count = self.VP_trans_count
        self.VP_copy_count = self.VP_trans_count * (self.server_count - 1) * 0.5
        self.VP_store_count = self.VP_copy_count + self.VP_trans_count

        # VP encoding/decoding power parameters
        self.p_VP_enc = np.array(vp["power"]["enc"], dtype=np.float64)  # in W
        self.p_VP_dec = np.array(vp["power"]["dec"], dtype=np.float64)  # in W

        # VP energy usage rates parameters
        vp_energy = vp["energy"]
        self.e_VP_store = vp_energy["store"]  # Wh per MB
        self.e_VP_Rx = vp_energy["Rx"]        # Wh per MB
        self.e_VP_Tx = vp_energy["Tx"]        # Wh per MB

        self.E_VP_0 = 0.0 # TODO #4: this seems to nullify the calculation later below...
        # E_VP_0 = 5.57e6 # Commented in original MATLAB file...
        self.E_VP_0 = self.eta_VP * self.server_count * self.E_VP_0

        ## Network parameters

        # Power parameters for fixed networks (index 0) and mobile networks (index 1)
        nw_ut_power = config["nw"]["ut"]["power"]
        self.p_NW_UT_0 = np.array(nw_ut_power["idle"], dtype=np.float64)  # Idle power usage in W
        self.p_NW_UT_r = np.array(nw_ut_power["rate"], dtype=np.float64)  # Power usage in W/Mbps
        self.network_type = NetworkType.FIXED_NETWORK