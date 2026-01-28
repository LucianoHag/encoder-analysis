import numpy as np
import numpy.typing as npt

from src.data.configuration import Configuration
from src.data.encoder_store import EncoderList
from src.data.enums import EncoderType
from src.data.scenario import Scenario
from src.parsing.toml_config import TomlConfig

def scenario_analysis(encoders: EncoderList) -> None:
    # Scenario analysis
    scenario = Scenario(TomlConfig.toml_config)
    energy_list: list[npt.NDArray[np.float64]] = []

    for enc_store in encoders:
        energy_values: list[float] = []

        for device_count in scenario.click_counts:
            energy_values.append(enc_store.calculate_energy_usage(device_count))

        energy_list.append(np.array(energy_values))

    # Energy list is a 2d array where the value at index [i, j] represents the following
    # i: which encoder this energy usage represents
    # j: index corresponding to the video count and request number list defined above
    energy_array: npt.NDArray[np.float64] = np.array(energy_list)

    # Calculate the highest energy use and the lowest energy use (using only a single encoder)
    E_highest = np.sum(energy_array[0] * scenario.video_counts)
    E_lowest = np.sum(energy_array[0] * scenario.video_counts)
    for arr in energy_array[1:]:
        val = np.sum(arr * scenario.video_counts)
        E_highest = max(val, E_highest)
        E_lowest = min(val, E_lowest)

    # Get optimal configuration:
    E_optimal = 0
    for i, count in enumerate(scenario.video_counts):
        lowest_energy = np.min(energy_array[:, i])
        E_optimal += lowest_energy * count

    print("Energy if all high-energy encoder:", E_highest)
    print("Energy if all low-energy encoder:", E_lowest)
    print("Energy if optimized encoder:", E_optimal)
