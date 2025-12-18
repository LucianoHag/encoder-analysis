import numpy as np
from enum import IntEnum
from typing import Any

## Enum definitions

class EncoderType(IntEnum):
    # TODO #2: make generic through the enum functional API:
    # https://docs.python.org/3/howto/enum.html#functional-api
    LOW_ENERGY = 0
    HIGH_ENERGY = 1

class NetworkType(IntEnum):
    FIXED_NETWORK = 0
    MOBILE_NETWORK = 1

class UserTerminalType(IntEnum):
    # TODO #2: make configurable as well
    SMARTPHONE = 0
    TABLET = 1
    LAPTOP = 2
    TV = 3
    DESKTOP_PC = 4

class EnergyOrigin(IntEnum):
    USER_TERMINAL = 0
    VIDEO_PROVIDER = 1
    NETWORK = 2

# TODO #3: split up the DataStore into Configuration (e.g. independent of either encoding
# or request count values) and EncoderVariables (or smth)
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

        self.enc_type: None | EncoderType = None

    def store_encoder_type(self, enc_type: EncoderType):
        # update condition: either no enc type stored yet or different one stored
        # self.enc_type is None or self.enc_type != enc_type
        # early return condition: apply DeMorgan's laws to invert above condition
        # self.enc_type is not None and self.enc_type == enc_type
        if self.enc_type is not None and self.enc_type == enc_type:
            # Nothing to update
            return

        # Indicate for which encoder type we're currently storing data
        self.enc_type = enc_type

        self.bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps

        self.B_r = self.bit_rate * self.time_Rx / 8 # TODO #4: Seems to be how many bytes are received

        # TODO #4: figure out what's being calculated here
        self.E_VP_Rx = self.eta_VP * self.VP_Rx_count * self.bit_rate * self.time_Tx / 8 * self.e_VP_Tx
        self.E_VP_copy = self.eta_VP * self.VP_copy_count * self.B_r * self.e_VP_Tx
        self.E_VP_dec = self.eta_VP * self.VP_trans_count * self.time_Tx * self.p_VP_dec / 3600
        self.E_VP_enc = self.eta_VP * self.VP_trans_count * self.p_VP_enc / 3600 * self.time_Tx
        self.E_VP_store = self.eta_VP * self.VP_store_count * self.B_r / 8 * self.e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        self.E_NW_VP = self.VP_copy_count * self.time_Rx * (self.p_NW_UT_0[fixed] + self.p_NW_UT_r[fixed] * self.bit_rate) / 3600

    def calculate_energy_components(self, device_count: int) -> list[float]:
        # enc_type must be configured when calling this function!
        assert self.enc_type is not None, "enc_type must not be none"

        # Calculate energies for User Terminals (UT's)
        E_UT = (device_count * self.UT_Rx_count * self.time_Rx * (self.p_UT_0 + self.p_UT_Rx) +
                device_count * self.UT_Tx_count * self.time_Tx * (self.p_UT_0 + self.p_UT_Tx) +
                device_count * self.UT_Tx_Rx_count * self.time_Tx_Rx * (self.p_UT_0 + self.p_UT_Tx + self.p_UT_Rx)) / 3600

        # VP calculations
        VP_Tx_count = np.sum(device_count * self.UT_Rx_count)
        # TODO #4: figure out what's calculated here
        E_VP_Tx = self.eta_VP * VP_Tx_count * self.B_r * self.e_VP_Rx

        E_NW_UT = np.sum(device_count * (self.UT_Rx_count * self.time_Rx + self.UT_Tx_count * self.time_Tx + self.UT_Tx_Rx_count * self.time_Tx_Rx) *
                        (self.p_NW_UT_0[self.network_type] + self.p_NW_UT_r[self.network_type] * self.bit_rate)) / 3600

        # Calculate the total energy usage of the Network (NW) part
        E_NW = E_NW_UT + self.E_NW_VP

        # Calculate the total energy usage of the Video Provider (VP) part
        E_VP = self.E_VP_0 + E_VP_Tx + self.E_VP_Rx + self.E_VP_copy + \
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

    def parse_energy_usages(self):
        # TODO #11
        # Parse the energy usages .csv file from electricity maps using the pandas library:
        # frame = pd.read_csv("./data/NL_2024_hourly.csv", parse_dates=[0], usecols=[0,4,5,6,7], index_col=0)
        # (maybe switch out usecols to names as opposed to indices...)
        # Then, do something with it... Dunno what exactly though

        # For example, index as such:
        # sub_frame = frame[np.datetime64('2024-01-01'):np.datetime64('2024-01-02')]
        # Then filter out the last value (range is inclusive on both sides!!)
        # sub_frame = sub_frame.iloc[:-1, :] OR sub_frame.truncate(after=np.datetime('2024-01-02'))

        # With this dataframe, you can index a specific date tin the following manner:
        # row = sub_frame.loc[np.datetime64('2024-01-01 13:30:15', 'h')]
        # Here, the 'h' in the np.datetime64 constructor ensures the time is rounded down to the nearest hour,
        # to ensure there's an entry present in the dataframe for that hour.

        pass

class Scenario:

    def __init__(self, config: dict[str, Any]):
        videos = config["scenario"]["videos"]
        self.click_counts = np.array(list(map(lambda x: x["clicks"], videos)))
        self.video_counts = np.array(list(map(lambda x: x["amount"], videos)))

