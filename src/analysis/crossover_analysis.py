import numpy as np

from src.data.configuration import Configuration
from src.data.encoder_store import FixedEncoderStore
from src.data.enums import EncoderType
from src.parsing.toml_config import TomlConfig

def crossover_analysis(enc_type_a: EncoderType, enc_type_b: EncoderType) -> int:
    """
    Find the exact crossover point from encoding a being better than
    encoding b through a binary search.
    """
    toml_config = TomlConfig.toml_config

    min_val: int = 10 ** toml_config["meta"]["views"]["min_e"]
    max_val: int = 10 ** toml_config["meta"]["views"]["max_e"]

    config = Configuration(toml_config)

    enc_a = FixedEncoderStore(enc_type_a, config)
    a_vals = np.array([enc_a.calculate_energy_usage(min_val), enc_a.calculate_energy_usage(max_val)])

    enc_b = FixedEncoderStore(enc_type_b, config)
    b_vals = np.array([enc_b.calculate_energy_usage(min_val), enc_b.calculate_energy_usage(max_val)])

    signs = np.sign(a_vals - b_vals)

    # Check some early return conditions:
    # No overlap present, or overlap at
    # the highest or lowest value
    if signs[0] == signs[1]:
        # Either no or infinite overlap, return error value
        return -1
    elif signs[0] == 0:
        return min_val
    elif signs[1] == 0:
        return max_val

    average: int = round((min_val + max_val) / 2)
    while min_val <= max_val:
        average = round((min_val + max_val) / 2)

        energy_a = enc_a.calculate_energy_usage(average)
        energy_b = enc_b.calculate_energy_usage(average)

        sign = np.sign(energy_a - energy_b)
        # print(f"({sign}, {average}) ", end="")
        if sign == 0:
            # Energies are exactly equal, return current value!
            return average
        elif sign == signs[0]:
            # move to the right, there's been no cross on the left side
            min_val = average+1
        elif sign == signs[1]:
            # move to the left, there's been no cross on the right side
            max_val = average-1
        else:
            assert False, "No if-statement triggered, this cannot happen!"
    # print("")
    return average
