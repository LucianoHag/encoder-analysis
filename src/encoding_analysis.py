import numpy as np
import numpy.typing as npt
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path
from data_class import Configuration, EncoderType, Scenario
from config_parsing import TomlConfig

def calculate_energy_usage(num_requests: float, enc_type: EncoderType) -> tuple[float, np.ndarray | None]:
    """
    TODO!

    Calculate the energy usage of the video streaming chain based on which encoding is used,
    and the number of requests made for this specific video.

    Can be used to fix the bug in `scenario_analysis()`, though it requires
    the configuration to be separated out from the double for loop in
    `calculate_datapoints()` first!

    ## Return value
    The float in the tuple represents the total energy usage of a video with
    this numer of request and this encoding type.
    The ndarray can represent different sub-parts of this total energy figure,
    and is optional as it might not be needed
    """

    # TODO: Receive a Configuration instance which should define a "enc_type"
    # function of sorts, that calculates and stores the right values for
    # the given "enc_type" (optionally just redo those calculations every time in this function)
    # Then, this function only calculates the last few values, and combines
    # them into a single, total energy value.
    return (0, None)


def calculate_datapoints(x_axis: npt.NDArray[np.float64]) -> list[npt.NDArray[np.float64]]:
    # Initialize list to store energy results
    E_showAll: list[npt.NDArray[np.float64]] = []

    # Define as `d`, as it's nice and short haha
    d = Configuration(TomlConfig.toml_config)

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        d.store_encoder_type(enc_type)

        # Create an empty list for the energy values calculated in loop below
        energy_values: list[float] = list()

        for device_count in x_axis:
            energy_values.append(d.calculate_energy_usage(device_count))

            iter_nr += 1
            print(f"[{"#"*iter_nr}{"."*(iter_total-iter_nr)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(enc_type, np.array(energy_values, dtype=np.float64))

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll

def plot_results(E_showAll: list[npt.NDArray[np.float64]],
                 x_axis: npt.NDArray[np.float64],
                 path: Path,
                 vlines: npt.NDArray[np.uint] = np.array([])):
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    for line in vlines:
        ax.axvline(line)

    # Plot the two lines for the high and low energy encoding
    ax.loglog(x_axis, E_showAll[EncoderType.HIGH_ENERGY], label='High Energy Encoder', linewidth=1.5)
    ax.loglog(x_axis, E_showAll[EncoderType.LOW_ENERGY], label='Low Energy Encoder', linewidth=1.5)

    # Set the grid lines on both axes, but remove the minor
    # grid lines for the x axis
    ax.grid(True, which='both')
    ax.grid(False, which="minor", axis="x")

    # Limit the view on the x axis
    ax.set_xlim(10 ** 0, 10 ** 7)

    # Format the ticks on both the x and y axis
    ax.yaxis.set_major_formatter(mticker.EngFormatter("Wh"))
    ax.xaxis.set_major_formatter(mticker.EngFormatter(""))

    # Set the labels for both axes
    ax.set_xlabel('Number of requests')
    ax.set_ylabel('Yearly energy consumption')

    # Set a legend and a title
    ax.legend(loc='upper left')
    ax.set_title('Energy Consumption vs Number of Requests')

    # Save the figure to the file system
    fig.savefig(f"{path}/energy_consumption_plot.png")


# TODO: This function contains a bug: index -1 is 10m clicks, not 1m clicks
# However, the authors have made the same error, so changing it will make
# the two not match up anymore. Somehow we should handle this
#
# The current plan for fixing this is to make this function independent of
# the `E_showAll` array, instead relying on `calculate_energy_usage` with a
# direct number of views and an encoder type.
#
# With the above plan, it also allows for creating more complex scenarios
# with many encoding types and many video popularities. Instead of hard-coding
# the optimal solution, we can instead find it through analysis.
def scenario_analysis():
    # Scenario analysis
    scenario = Scenario(TomlConfig.toml_config)
    # request_number_list = np.array([1, 10e6])
    # video_count = np.array([49990, 10])
    energy_list = []

    d = Configuration(TomlConfig.toml_config)
    for enc_type in EncoderType:
        d.store_encoder_type(enc_type)
        energy_values = []

        for device_count in scenario.click_counts:
            energy_values.append(d.calculate_energy_usage(device_count))

        energy_list.append(np.array(energy_values))

    # Energy list is a 2d array where the value at index [i, j] represents the following
    # i: which encoder this energy usage represents
    # j: index corresponding to the video count and request number list defined above
    energy_list = np.array(energy_list)

    E_onlyHigh = np.sum(energy_list[EncoderType.HIGH_ENERGY] * scenario.video_counts)
    E_onlyLow = np.sum(energy_list[EncoderType.LOW_ENERGY] * scenario.video_counts)

    # Get optimal configuration:
    E_optimal = 0
    for i, count in enumerate(scenario.video_counts):
        lowest_energy = np.min(energy_list[:, i])
        E_optimal += lowest_energy * count



    # E_highEnc = n1clicks * perVid_1click_highEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc
    # E_lowEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_lowEnergyEnc
    # E_optEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc

    print("Energy if all high-energy encoder:", E_onlyHigh)
    print("Energy if all low-energy encoder:", E_onlyLow)
    print("Energy if optimized encoder:", E_optimal)


def crossover_analysis(enc_type_a: EncoderType, enc_type_b: EncoderType) -> int:
    """
    Find the exact crossover point from encoding a being better than
    encoding b through a binary search.
    """
    config = TomlConfig.toml_config

    min_val: int = 10 ** config["meta"]["views"]["min_e"]
    max_val: int = 10 ** config["meta"]["views"]["max_e"]

    # Short variable name is easiest...
    d = Configuration(config)

    d.store_encoder_type(enc_type_a)
    a_vals = np.array([d.calculate_energy_usage(min_val), d.calculate_energy_usage(max_val)])

    d.store_encoder_type(enc_type_b)
    b_vals = np.array([d.calculate_energy_usage(min_val), d.calculate_energy_usage(max_val)])

    signs = np.sign(a_vals - b_vals)

    if signs[0] == signs[1]:
        # Either no or infinite overlap, return error value
        return -1

    if signs[0] == 0:
        return min_val
    elif signs[1] == 0:
        return max_val

    average: int = int((min_val + max_val) / 2)
    while min_val < max_val:
        average = int((min_val + max_val) / 2)
        d.store_encoder_type(enc_type_a)
        energy_a = d.calculate_energy_usage(average)

        d.store_encoder_type(enc_type_b)
        energy_b = d.calculate_energy_usage(average)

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
