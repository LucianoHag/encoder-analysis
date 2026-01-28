import numpy as np
import numpy.typing as npt

from src.data.configuration import Configuration
from src.data.encoder_store import FixedEncoderStore
from src.data.enums import EncoderType
from src.parsing.toml_config import TomlConfig


def calculate_datapoints(x_axis: npt.NDArray[np.float64]) -> list[npt.NDArray[np.float64]]:
    # Initialize list to store energy results
    E_showAll: list[npt.NDArray[np.float64]] = []

    # Store the configuration variables from the toml config
    config = Configuration(TomlConfig.toml_config)

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        enc_store = FixedEncoderStore(enc_type, config)

        # Create an empty list for the energy values calculated in loop below
        energy_values: list[float] = list()

        for device_count in x_axis:
            energy_values.append(enc_store.calculate_energy_usage(device_count))

            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(enc_type, np.array(energy_values, dtype=np.float64))

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll

def calculate_data_lists(x_axis: npt.NDArray[np.float64]) -> list[list[list[float]]]:
    """
    The return type seems a little odd, but I'll explain each list here.

    ```
    i = 0 -> EncoderType(0) -> EncoderType(i)
    j = 0 -> x_axis[0] -> x_axis[j]
    k = 0 -> EnergyOrigin(0) -> EnergyOrigin(k)
    return_val = calculate_data_dicts(x_axis)
    component = return_val[i][j][k]
    ```
    So, `i` represents a list of values of encoder types,
    `j` represents which value on the x_axis this list is for,
    and `k` represents which EnergyOrigin this value represents.

    """
    # Initialize list to store energy results
    E_showAll: list[list[list[float]]] = []

    # Store the configuration from the toml config
    config = Configuration(TomlConfig.toml_config)

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        enc_store = FixedEncoderStore(enc_type, config)

        # Create an empty list for the energy values calculated in loop below
        energy_values: list[list[float]] = list()

        for device_count in x_axis:
            energy_values.append(enc_store.calculate_energy_components(device_count))

            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(enc_type, energy_values)

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll