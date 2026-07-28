from datetime import date

import numpy as np
import numpy.typing as npt

from src.data.encoder_lists import EncoderList
from src.data.encoder_store import EncoderEmissions
from src.intensity.config import IntensityConfig, IntensityMoment


def calculate_datapoints(x_axis: npt.NDArray[np.float64], encoders: EncoderList) -> list[npt.NDArray[np.float64]]:
    # Initialize list to store energy results
    E_showAll: list[npt.NDArray[np.float64]] = []

    # Iteration parameters
    iter_total = len(x_axis) * len(encoders)
    iter_nr = 0

    # Loop over encoder types
    for i, enc_store in enumerate(encoders):
        # Create an empty list for the energy values calculated in loop below
        energy_values: list[float] = list()

        for device_count in x_axis:
            energy_values.append(enc_store.calculate_energy_usage(device_count))

            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(i, np.array(energy_values, dtype=np.float64))

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll

def calculate_data_lists(x_axis: npt.NDArray[np.float64], encoders: EncoderList) -> list[list[list[float]]]:
    """
    The return type seems a little odd, but I'll explain each list here.

    ```
    i = 0 -> encoders[0] -> encoders[i]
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

    # Iteration parameters
    iter_total = len(x_axis) * len(encoders)
    iter_nr = 0

    # Loop over encoder types
    for i, enc_store in enumerate(encoders):
        # Create an empty list for the energy values calculated in loop below
        energy_values: list[list[float]] = list()

        for device_count in x_axis:
            energy_values.append(enc_store.calculate_energy_components(device_count))

            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(i, energy_values)

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll

def calculate_emission_data_diurnal(x_axis: npt.NDArray[np.int_], config: IntensityConfig, encoder: EncoderEmissions, print_progress: bool = True) -> npt.NDArray[np.float64]:
    # What do I need to have?
    # 1. X-axis: the different hours you want to plot this for
    # 2. A start date, which is used as x = 0.
    # 3. A country, for which we want to have this emission data
    # 4. An EncoderEmissions object, that does the calculations of energy usage & emissions for a given device count

    hour_lists = [config.get_temporal_times(int(val)) for val in x_axis]

    emissions = np.zeros_like(x_axis, dtype=np.float64)

    iter_nr = 0
    iter_total = len(hour_lists)

    for i, hours in enumerate(hour_lists):
        moment = IntensityMoment(config.date, config.country, hours)
        emissions[i] = encoder.calculate_emissions(moment)

        if print_progress:
            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

    if print_progress:
        print() # Flush buffer
    return emissions

def calculate_emission_data_geographical(countries: list[str], config: IntensityConfig, encoder: EncoderEmissions) -> npt.NDArray[np.float64]:
    # What do I need to have?
    # 1. A list of countries, which we want to compare the emissions for
    # 2. A date, which is used as the date for which we want to calculate the emissions

    iter_nr = 0
    iter_total = len(countries)

    temporal_times = config.get_bar_temporal_times()

    emissions = np.zeros(len(countries), dtype=np.float64)

    for i, country in enumerate(countries):
        moment = IntensityMoment(config.date, country, temporal_times)
        emissions[i] = encoder.calculate_emissions(moment)

        iter_nr += 1
        iter_percentage = int(iter_nr/iter_total * 100)
        print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

    print() # Flush buffer
    return emissions

def calculate_temporal_reduction_potential(config: IntensityConfig, encoder: EncoderEmissions, relative: bool = True) -> float:
    x_axis = np.arange(24, dtype=np.int_)

    intensity = calculate_emission_data_diurnal(x_axis, config, encoder, print_progress=False)
    intensity = intensity[config.get_awake_hours()] # Only consider awake hours for the potential reduction
    minimum = np.min(intensity)
    maximum = np.max(intensity)

    difference = abs(maximum - minimum)

    if relative:
        return difference / maximum * 100
    else:
        return difference
