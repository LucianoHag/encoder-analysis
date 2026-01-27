import numpy as np
import numpy.typing as npt
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path
from src.data.enums import EncoderType, EnergyOrigin
from src.data.encoder_store import EncoderConfig, EncoderStore
from src.data.configuration import Configuration
from src.parsing.toml_config import TomlConfig
from src.analysis.calculate_data import calculate_datapoints, calculate_data_lists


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

def plot_inverted(config: Configuration, path: Path):

    # Somehow we need to do the following:
    # Make an X axis of encoding energies
    # Make different Y-axes of the energy usage for different view counts
    # Plot those Y-axes against the encoding energy X-axes
    # Hope to see something interesting

    num_pts = 32
    # TODO: this list somehow contains only inf's???
    enc_powers = np.geomspace(0.2, 90_000, num=num_pts)
    dec_powers = np.geomspace(0.72, 24.5, num=num_pts)
    bit_rates = np.linspace(10, 40, num=num_pts)

    enc_types: list[EncoderStore] = []
    for i, enc_power in enumerate(enc_powers):
        cfg = EncoderConfig(name=str(enc_power), bit_rate=bit_rates[i], p_VP_dec=dec_powers[i], p_VP_enc=enc_power)
        store = EncoderStore(enc_config=cfg, config=config)
        enc_types.append(store)

    video_views = np.logspace(0, 7, base=10, num=8)

    y_axes = list(map(lambda x: list(map(lambda y: y.calculate_energy_usage(x), enc_types)), video_views))

    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    for i, y_axis in enumerate(y_axes):
        ax.loglog(enc_powers, y_axis, label=str(video_views[i]))

    # Format the ticks on both the x and y axis
    ax.yaxis.set_major_formatter(mticker.EngFormatter("Wh"))
    ax.xaxis.set_major_formatter(mticker.EngFormatter("W"))

    # Set the labels for both axes
    ax.set_xlabel('Encoder power use')
    ax.set_ylabel('Total energy use')

    # Set a legend and a title
    ax.legend(loc='upper left')
    ax.set_title('Inverted graph')

    # Save the figure to the file system
    fig.savefig(f"{path}/inverted_graph.png")

