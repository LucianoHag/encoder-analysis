import numpy as np
import numpy.typing as npt
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path
from data_class import Configuration, EncoderType, Scenario, EnergyOrigin
from config_parsing import TomlConfig

def calculate_energy_usage(num_requests: float, enc_type: EncoderType) -> tuple[float, np.ndarray | None]:
    """
    TODO #3: Move this to a newly made EncoderState class or similar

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

    # TODO #3: Receive a Configuration instance which should define a "enc_type"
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

    # Define as `d`, as it's nice and short haha
    d = Configuration(TomlConfig.toml_config)

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        d.store_encoder_type(enc_type)

        # Create an empty list for the energy values calculated in loop below
        energy_values: list[list[float]] = list()

        for device_count in x_axis:
            energy_values.append(d.calculate_energy_components(device_count))

            iter_nr += 1
            iter_percentage = int(iter_nr/iter_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(enc_type, energy_values)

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
        if line > 0:
            ax.axvline(line)

    # Plot the two lines for the high and low energy encoding
    ax.loglog(x_axis, E_showAll[EncoderType.HIGH_ENERGY], label='High Energy Encoder', linewidth=1.5)
    ax.loglog(x_axis, E_showAll[EncoderType.LOW_ENERGY], label='Low Energy Encoder', linewidth=1.5)

    # Set the grid lines on both axes, but remove the minor
    # grid lines for the x axis
    ax.grid(True, which='both')
    ax.grid(False, which="minor", axis="x")

    # Limit the view on the x axis
    min_lim = 10 ** TomlConfig.toml_config["meta"]["views"]["min_e"]
    max_lim = 10 ** TomlConfig.toml_config["meta"]["views"]["max_e"]
    ax.set_xlim(min_lim, max_lim)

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


def bar_chart_results(x_axis: npt.NDArray[np.float64], path: Path) -> None:
    """
    This function plots a bar graph for the given values on the x axis.

    It divides the energy usage up into three parts, what we consider to be the
    main origins of energy usage:

    1. User terminals/User devices
    2. Video providers/data centers
    3. Network

    The bar chart shows how much % of the total energy use comes from
    a given origin. This is because the other graph is a log-log graph,
    but that is infeasible for a stacked bar chart, as the lower parts
    will look over-represented, and the upper parts will look under-
    represented.
    """
    # The original graph is a log-log graph, which is needed
    # to ensure it's readable and somewhat logical
    # However, a log axis in a stacked bar graph is not-done.
    #
    # Instead, we'll make the bar graph represent percentages of the
    # value at a given number of streams. All (stacked) bars will be
    # the same length, but will (hopefully) show a trend of which parts
    # dominate the energy usage as the views increase.

    # Get the energy usage statistics for this X axis
    values_full = calculate_data_lists(x_axis)

    # Create a matplotlib figure for plotting
    fig_width = 4 + 4*len(EncoderType)
    fig = plt.figure(figsize=(fig_width, 6))
    axs = fig.subplots(1, len(values_full))
    # fig_height = 4 + 4*len(EncoderType)
    # fig = plt.figure(figsize=(6, fig_height))
    # axs = fig.subplots(len(values_full), 1)

    diff = np.diff(x_axis)
    # We trim the x axis to throw away the last value,
    # this is because the bar chart has n-1 spaces to fill
    trimmed_x = x_axis[:-1]

    # Loop through the values_full array, each entry
    # in this full list represents the energy usages
    # for different EncoderType's
    for i, vals in enumerate(values_full):
        values = np.array(vals)
        axl = axs[i]
        axr = axl.twinx()


        # Transmute the list to have 3 lists of energy values
        # for the given number of requests on the x axis
        values_swapped = np.swapaxes(values, 0, 1)

        # Sum the total energy for each value on the x axis
        tot_energy = np.sum(values_swapped, axis=0)

        # Plot the energy usage on the right side of the plot
        axr.semilogy(x_axis, tot_energy, linewidth=1.5, c='tab:red')
        axr.set_ylim(10 ** 3, 10 ** 10)
        axr.tick_params(axis='y', labelcolor="tab:red")
        axr.set_ylabel("Energy usage (Wh)", c="tab:red")

        # Trim the total energy so it can fit in the bar-chart properly
        tot_energy = tot_energy[:-1]

        bottom = np.zeros(len(values)-1, dtype=np.float64)

        for num, arr in enumerate(values_swapped):
            scaled_values = (arr[:-1] / tot_energy) * 100
            axl.bar(x=trimmed_x, height=scaled_values, width=diff, label=EnergyOrigin(num).name, bottom=bottom, align="edge")
            bottom += scaled_values

        axl.set_xscale("log") # Make sure the x axis is a log scale
        axl.xaxis.set_major_formatter(mticker.EngFormatter("")) # Use the same ticks as the other graph

        axl.grid(True, which="major", axis="y") # Add a grid to the y axis
        axl.set_axisbelow(True) # Make sure grid is behind the bars of the bar graph

        axl.set_ylabel("Distribution of energy origin (%)")
        axl.legend(loc="lower right")
        axl.set_title(f"Energy of Encoding {EncoderType(i).name}")


    fig.tight_layout()
    fig.savefig(f"{path}/energy_bar_graph.png")

def plot_time(time_intensity: npt.NDArray[np.float64], request_distr: npt.NDArray[np.float64], path: Path):
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    axl = fig.subplots(1)

    axis_length = len(time_intensity)
    x_axis = np.arange(axis_length) + 1

    # Normalize the request distribution into a percentage for each hour
    sum_distr = np.sum(request_distr)
    request_distr = request_distr / sum_distr * 100

    # Plot the time intensity on the left side of the graph
    axl.plot(x_axis, time_intensity, label='Time Intensity', linewidth=1.5, color="tab:blue")
    axl.set_ylabel("Carbon intensity (gCO2eq/kWh)", color="tab:blue")
    axl.tick_params(axis='y', labelcolor="tab:blue")

    # Create the right y-axis
    axr = axl.twinx()

    axr.plot(x_axis, request_distr, label='Request Distribution', linewidth=1.5, color="tab:red")
    axr.set_ylabel('Distribution of requests over time (%)', color="tab:red")
    axr.tick_params(axis='y', labelcolor="tab:red")

    # Set the grid lines on both axes, but remove the minor
    # grid lines for the x axis
    axl.grid(True, which='major', axis="x")

    # Set the labels for both axes
    axl.set_xlabel('Hour of the day')

    # Set a title
    axl.set_title('Time-plot')

    # Save the figure to the file system
    fig.savefig(f"{path}/time_plot.png")

def plot_emissions(x_axis: npt.NDArray[np.float64], time_intensity: npt.NDArray[np.float64], request_distr: npt.NDArray[np.float64], path: Path):
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    sum_distr = np.sum(request_distr)
    # print(f"Distr sum {sum_distr}")
    # Normalize the request distribution
    request_distr = request_distr / sum_distr
    avg_emissions = sum(request_distr * time_intensity)

    print(f"Avg emissions: {avg_emissions} gCO2eq")

    points = calculate_datapoints(x_axis)
    for i, _arr in enumerate(points):
        points[i] *= avg_emissions

    # Plot the two lines for the high and low energy encoding
    ax.loglog(x_axis, points[EncoderType.HIGH_ENERGY], label='High Energy Encoder', linewidth=1.5)
    ax.loglog(x_axis, points[EncoderType.LOW_ENERGY], label='Low Energy Encoder', linewidth=1.5)

    # Set the grid lines on both axes, but remove the minor
    # grid lines for the x axis
    ax.grid(True, which='both')
    ax.grid(False, which="minor", axis="x")

    # Limit the view on the x axis
    min_lim = 10 ** TomlConfig.toml_config["meta"]["views"]["min_e"]
    max_lim = 10 ** TomlConfig.toml_config["meta"]["views"]["max_e"]
    ax.set_xlim(min_lim, max_lim)

    # Ensure the y-axis is fixed for fair comparisons
    # Otherwise, the y-axis will just shift, making comparisons difficult
    min_lim = 10 ** 5
    max_lim = 5 * 10 ** 12
    ax.set_ylim(min_lim, max_lim)

    # Format the ticks on both the x and y axis
    ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))
    ax.xaxis.set_major_formatter(mticker.EngFormatter(""))

    # Set the labels for both axes
    ax.set_xlabel('Number of requests')
    ax.set_ylabel('Yearly carbon emissions')

    # Set a legend and a title
    ax.legend(loc='upper left')
    ax.set_title('Emissions vs Number of Requests')

    # Save the figure to the file system
    fig.savefig(f"{path}/emissions_plot.png")

def scenario_analysis() -> None:
    # Scenario analysis
    scenario = Scenario(TomlConfig.toml_config)
    # request_number_list = np.array([1, 10e6])
    # video_count = np.array([49990, 10])
    energy_list: list[npt.NDArray[np.float64]] = []

    d = Configuration(TomlConfig.toml_config)
    for enc_type in EncoderType:
        d.store_encoder_type(enc_type)
        energy_values: list[float] = []

        for device_count in scenario.click_counts:
            energy_values.append(d.calculate_energy_usage(device_count))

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
