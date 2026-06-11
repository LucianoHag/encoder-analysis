from datetime import date

import numpy as np
import numpy.typing as npt

from src.data.encoder_store import EncoderList, EncoderStore
from src.intensity.config import IntensityConfig
from src.intensity.fetch import fetch_intensity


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

def calculate_emission_data_diurnal(x_axis: npt.NDArray[np.float64], date: date, country: str, encoder: EncoderStore) -> npt.NDArray[np.float64]:
    # What do I need to have?
    # 1. X-axis: the different hours you want to plot this for
    # 2. A start date, which is used as x = 0.
    # 3. A country, for which we want to have this emission data
    # 4. An EncoderStore object, that does the calculations of energy usage & emissions for a given device count


    # end_date = start_date + timedelta(hours=len(x_axis))

    # intensities = fetch_intensity(country, start_date, end_date)

    # for i, intensity in enumerate(intensities):
    #     print(f"intensity at {intensity.timestamp} = {intensity.intensity}")

    hour_lists = [[i, i, i, 23] for i, _ in enumerate(x_axis)]

    emissions = np.zeros_like(x_axis)

    iter_nr = 0
    iter_total = len(hour_lists)

    for i, hours in enumerate(hour_lists):
        config = IntensityConfig(date, country, hours)
        emissions[i] = encoder.calculate_emissions(1000, config)

        iter_nr += 1
        iter_percentage = int(iter_nr/iter_total * 100)
        print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

    print() # Flush buffer
    return emissions

def calculate_emission_data_geographical(countries: list[str], date: date, encoder: EncoderStore) -> npt.NDArray[np.float64]:
    # What do I need to have?
    # 1. A list of countries, which we want to compare the emissions for
    # 2. A date, which is used as the date for which we want to calculate the emissions

    iter_nr = 0
    iter_total = len(countries)

    emissions = np.zeros(len(countries))
    for i, country in enumerate(countries):
        config = IntensityConfig(date, country, [12, 12, 12, 23])
        emissions[i] = encoder.calculate_emissions(1000, config)

        iter_nr += 1
        iter_percentage = int(iter_nr/iter_total * 100)
        print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

    print() # Flush buffer
    return emissions
