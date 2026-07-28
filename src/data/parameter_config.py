import numpy as np
from typing import Any, Self
from .enums import NetworkType
import src.data.encoder_store as es
import src.data.encoder_lists as el

class ParameterConfig:

    __instance: Self | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:
        if cls.__instance is None:
            cls.__instance = super().__new__(cls)
        return cls.__instance

    def __init__(self, config: dict[str, Any]):
        """
        Turn the given, raw, config into a more structured Configuration class
        """
        assert len(config) > 0, "config must not be empty"

        # Video parameters
        video = config["video"]
        # time_Rx: the time for which the video that's received by users is received for (in seconds)
        self.time_Rx = video["time_Rx"]
        # time_Rx: the time for which the video that's transmitted by users is transmitted for (in seconds)
        self.time_Tx = video["time_Tx"]
        # time_Rx: the time for which the video that are both transmitted and received by users is streamed for (in seconds)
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
        self.p_UT_Tx = np.array(p_ut["Tx"], dtype=np.float64)   # in W

        ## VP parameters
        # VP server parameters
        vp = config["vp"]
        # eta_VP: (average) Power Usage Effectiveness of the servers hosting the video
        self.eta_VP = vp["eta"]
        # server_count: the number of servers used to provide the analysed video streaming service
        self.server_count = vp["server_count"]
        # trans_count: The amount of servers used for transcoding videos of this streaming service
        self.VP_trans_count = vp["trans_count"]
        # VP_Rx_count: the amount of servers receiving video's
        self.VP_Rx_count = self.VP_trans_count
        # VP_copy_count: the amount of servers that store copies of the video's from a main server
        self.VP_copy_count = self.VP_trans_count * (self.server_count - 1) * 0.5
        # VP_store_count: The total amount of servers that store videos for this video streaming service
        self.VP_store_count = self.VP_copy_count + self.VP_trans_count

        # VP energy usage rates parameters
        vp_energy = vp["energy"]
        self.e_VP_store = vp_energy["store"]  # Wh per MB
        self.e_VP_Rx = vp_energy["Rx"]        # Wh per MB
        self.e_VP_Tx = vp_energy["Tx"]        # Wh per MB

        # E_VP_0: the idle energy of all servers to provide this video streaming service
        # Note: the authors have chosen to igore this value in their original calculation.
        # This is probably due to the fact that this factor would dominate the energy usage for
        # videos with little views. Even with the high energy encoder, they only take ~200 kWh to
        # stream, and this factor would add at least 5.5 MWh to that figure...
        # This would mean that the energy use for both encoders (high & low energy) would be very close
        # to the 5.5 MWh that's added here, making the results meaningless.
        # self.E_VP_0 = 5.57e6 # Commented in original MATLAB file, ~5.5 MWh as mentioned in the original paper.
        self.E_VP_0 = 0.0
        self.E_VP_0 = self.eta_VP * self.server_count * self.E_VP_0

        ## Network parameters

        # Power parameters for fixed networks and mobile networks
        nw_ut_power = config["nw"]["ut"]["power"]
        self.p_NW_UT_0 = np.array(nw_ut_power["idle"], dtype=np.float64)  # Idle power usage in W
        self.p_NW_UT_r = np.array(nw_ut_power["rate"], dtype=np.float64)  # Power usage in W/Mbps
        self.network_type = NetworkType.FIXED_NETWORK if config["nw"]["is_fixed"] else NetworkType.MOBILE_NETWORK

        # Store the dynamically configurable encoders
        encoders = config["encoders"]
        encoder_cfgs: list[es.EncoderConfig] = list(map(lambda x: es.EncoderConfig(x["name"], x["bit_rate"], x["power_dec"], x["power_enc"]), encoders))
        self.encoders = el.EncoderList(encoder_cfgs, self)

        # Store the fixed encoders used in the original analysis
        fixed_encoder_cfgs = [es.EncoderConfig("LOW_ENERGY", 80, 0.719, 0.2), es.EncoderConfig("HIGH_ENERGY", 32, 24.42, 90_000)]
        self.fixed_encoders = el.EncoderList(fixed_encoder_cfgs, self)

    @classmethod
    def get_instance(cls) -> Self:
        assert cls.__instance is not None, "ParameterConfig instance has not been initialized yet"
        return cls.__instance
