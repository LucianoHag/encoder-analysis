import numpy as np
import numpy.typing as npt

from src.data.configuration import Configuration
from src.data.encoder_store import FixedEncoderStore
from src.data.enums import EncoderType
from src.data.scenario import Scenario
from src.parsing.toml_config import TomlConfig

def scenario_analysis() -> None:
    # Scenario analysis
    scenario = Scenario(TomlConfig.toml_config)
    # request_number_list = np.array([1, 10e6])
    # video_count = np.array([49990, 10])
    energy_list: list[npt.NDArray[np.float64]] = []

    config = Configuration(TomlConfig.toml_config)

    for enc_type in EncoderType:
        enc_store = FixedEncoderStore(enc_type, config)
        energy_values: list[float] = []

        for device_count in scenario.click_counts:
            energy_values.append(enc_store.calculate_energy_usage(device_count))

        energy_list.append(np.array(energy_values))

    # Energy list is a 2d array where the value at index [i, j] represents the following
    # i: which encoder this energy usage represents
    # j: index corresponding to the video count and request number list defined above
    energy_array: npt.NDArray[np.float64] = np.array(energy_list)

    E_onlyHigh = np.sum(energy_array[EncoderType.HIGH_ENERGY] * scenario.video_counts)
    E_onlyLow = np.sum(energy_array[EncoderType.LOW_ENERGY] * scenario.video_counts)

    # Get optimal configuration:
    E_optimal = 0
    for i, count in enumerate(scenario.video_counts):
        lowest_energy = np.min(energy_array[:, i])
        E_optimal += lowest_energy * count

    # E_highEnc = n1clicks * perVid_1click_highEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc
    # E_lowEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_lowEnergyEnc
    # E_optEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc

    print("Energy if all high-energy encoder:", E_onlyHigh)
    print("Energy if all low-energy encoder:", E_onlyLow)
    print("Energy if optimized encoder:", E_optimal)
