from datetime import date
from math import ceil, sqrt
from typing import Any, Callable

import numpy as np
import numpy.typing as npt
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path
from src.data.enums import EnergyOrigin
from src.data.encoder_lists import EncoderList, EmissionsList, MeasurementList, get_encoder_value
from src.data.encoder_store import EncoderData, EncoderStore, Metric, EncoderEmissions
from src.data.parameter_config import ParameterConfig
from src.demand.demand_curve import DemandCurve
from src.intensity.cache import get_daily_intensity
from src.intensity.config import IntensityConfigList, IntensityMoment, TemporalGroup
from src.parsing.toml_config import TomlConfig
from src.analysis.calculate_data import calculate_datapoints, calculate_data_lists, calculate_emission_data_diurnal, calculate_emission_data_geographical, calculate_temporal_reduction_potential
from src.intensity.fetch import get_countries, get_country_name


# Wow such a good name, nicely done man!
def plot_new_plots(encoder_list: EncoderList, store_dir: Path) -> None:
    intensity_config = IntensityConfigList().get_base_config()
    emissions_list = EmissionsList(encoder_list, intensity_config)

    raw_config: list[dict[str, Any]] = TomlConfig.toml_config.get("measurements", [])
    param_config = ParameterConfig.get_instance()
    measurement_list = MeasurementList(
        raw_config, param_config, view_config=intensity_config
    )
    if isinstance(intensity_config.encoder_selector, tuple):
        emission_store = get_encoder_value(
            measurement_list, intensity_config.encoder_selector
        )
    else:
        emission_store = get_encoder_value(
            emissions_list, intensity_config.encoder_selector
        )

    if not isinstance(emission_store, EncoderEmissions):
        raise TypeError(f"Expected EncoderEmissions, got {type(emission_store)}")

    print("Chosen emission_store: ", emission_store.name)

    plot_basic_emissions(store_dir)
    plot_hourly_emissions(emission_store, store_dir)
    plot_hourly_emissions_countries(emission_store, store_dir)
    plot_geo_emissions(emission_store, store_dir)
    plot_reduction_potential(emission_store, store_dir)
    plot_reduction_potential_box(emission_store, store_dir)
    plot_scheduling_comparison(emission_store, store_dir)
    plot_scheduling_comparison(emission_store, store_dir, True)
    plot_scheduling_comparison_box(emission_store, store_dir, True)

    plot_vmaf_emissions(measurement_list, store_dir)

def plot_results(x_axis: npt.NDArray[np.float64],
                 path: Path,
                 encoders: EncoderList,
                 vlines: npt.NDArray[np.uint] = np.array([])) -> None:
    # Calculate the datapoints required for this graph
    E_showAll = calculate_datapoints(x_axis, encoders)

    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    for line in vlines:
        if line > 0:
            ax.axvline(line)

    # Plot the lines for different encodings
    for i, y_values in enumerate(E_showAll):
        ax.loglog(x_axis, y_values, label=encoders[i].name, linewidth=1.5)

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
    # ax.set_title('Energy Consumption vs Number of Requests')

    # Save the figure to the file system
    fig.savefig(f"{path}/energy_consumption_plot.png")


def bar_chart_results(x_axis: npt.NDArray[np.float64], path: Path, encoders: EncoderList) -> None:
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
    values_full = calculate_data_lists(x_axis, encoders)

    # Create a matplotlib figure for plotting
    fig_width = 4 + 4*len(encoders)
    fig = plt.figure(figsize=(fig_width, 6))
    axs = fig.subplots(1, len(values_full))
    # fig_height = 4 + 4*len(encoders)
    # fig = plt.figure(figsize=(6, fig_height))
    # axs = fig.subplots(len(values_full), 1)

    diff = np.diff(x_axis)
    # We trim the x axis to throw away the last value,
    # this is because the bar chart has n-1 spaces to fill
    trimmed_x = x_axis[:-1]

    # Loop through the values_full array, each entry
    # in this full list represents the energy usages
    # for different encoders
    for i, vals in enumerate(values_full):
        values = np.array(vals)
        axl = axs[i] if len(values_full) > 1 else axs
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
        # axl.set_title(f"Energy of {encoders[i].name}")


    fig.tight_layout()
    fig.savefig(f"{path}/energy_bar_graph.png")

def plot_time(time_intensity: npt.NDArray[np.float64], request_distr: npt.NDArray[np.float64], path: Path) -> None:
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
    # axl.set_title('Time-plot')

    # Save the figure to the file system
    fig.savefig(f"{path}/time_plot.png")

def plot_emissions(x_axis: npt.NDArray[np.float64], time_intensity: npt.NDArray[np.float64], request_distr: npt.NDArray[np.float64], path: Path, encoders: EncoderList) -> None:
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    sum_distr = np.sum(request_distr)
    # print(f"Distr sum {sum_distr}")
    # Normalize the request distribution
    request_distr = request_distr / sum_distr
    avg_emissions = sum(request_distr * time_intensity)

    print(f"Avg emissions: {avg_emissions} gCO2eq")

    points = calculate_datapoints(x_axis, encoders)
    for i, _arr in enumerate(points):
        points[i] *= avg_emissions

    # Plot the lines for the different encodings
    for i, y_values in enumerate(points):
        ax.loglog(x_axis, y_values, label=encoders[i].name, linewidth=1.5)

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
    # ax.set_title('Emissions vs Number of Requests')

    # Save the figure to the file system
    fig.savefig(f"{path}/emissions_plot.png")

def plot_inverted(config: ParameterConfig, path: Path, encoders: EncoderList) -> None:
    """
    This function plots an inverted graph compared to the "normal"
    graph that plots total energy usage against the number of views,
    with distinct lines for distinct encoders.

    The inverted graphs plots the total energy use against the energy use of
    the encoder, with distinct lines for different amounts of video views.
    """

    num_pts = 32
    enc_p_min = min(map(lambda enc: enc.enc_cfg.p_enc, encoders))
    enc_p_max = max(map(lambda enc: enc.enc_cfg.p_enc, encoders))
    dec_p_min = min(map(lambda enc: enc.enc_cfg.p_dec, encoders))
    dec_p_max = max(map(lambda enc: enc.enc_cfg.p_dec, encoders))
    # min_enc_power = map(lambda enc: enc., encoders)
    enc_powers = np.geomspace(enc_p_min, enc_p_max, num=num_pts)
    dec_powers = np.geomspace(dec_p_min, dec_p_max, num=num_pts)
    # Bit rates min/max values taken from: https://support.google.com/youtube/answer/2853702?hl=en
    # For a 4k60 video, which is what the authors assume in their paper
    bit_rates = np.geomspace(40, 10, num=num_pts)

    enc_stores: list[EncoderStore] = []
    for i, enc_power in enumerate(enc_powers):
        cfg = EncoderData(name=f"{enc_power:.2f}", bit_rate=bit_rates[i], p_dec=dec_powers[i], p_enc=enc_power)
        store = EncoderStore(enc_config=cfg, config=config)
        enc_stores.append(store)

    # From 10_000 onwards, there's no effect anymore...
    # So we limit the video views to 1000 maximum
    video_views = np.logspace(0, 3, base=10, num=4) # Max = 1000
    # video_views = np.logspace(0, 2, base=10, num=3) # Max = 100, good for non-log graph


    # For each video_view in the video_views list, create a list of energy usage values
    # by mapping over the list of enc_stores and calculating the energy usage for this number
    # of video views.

    # y_values turns out to be a 2d list, where the first dimension is the number of video views,
    # and has the same length as the video_views list, and the second dimension is the same length
    # as the enc_stores list, storing the energy usage for that encoder with that many views
    y_values = list(map(lambda x: list(map(lambda y: y.calculate_energy_usage(x), enc_stores)), video_views))

    # Plot results
    fig = plt.figure(figsize=(12, 6))
    axes = fig.subplots(1, 2)

    # Plot each list of y values in two separate plots
    for i, y_axis in enumerate(y_values):
        axes[0].loglog(enc_powers, y_axis, label=f"{video_views[i]:.0f}")
        axes[1].semilogx(enc_powers, y_axis, label=f"{video_views[i]:.0f}")

    # Add labels and format the axes for both graphs
    for ax in axes:
        # Format the ticks on both the x and y axis
        ax.yaxis.set_major_formatter(mticker.EngFormatter("Wh"))
        ax.xaxis.set_major_formatter(mticker.EngFormatter("W"))

        # Set the labels for both axes
        ax.set_xlabel('Encoder power use')
        ax.set_ylabel('Total energy use')

        # Set the grid lines on both axes, but remove the minor
        # grid lines for the x axis
        ax.grid(True, which='both')
        ax.grid(False, which="minor", axis="x")

        # Set a legend and a title
        ax.legend(loc='upper left')

    # Give both graphs a unique title
    # axes[0].set_title('Loglog Inverted graph')
    # axes[1].set_title('Semi-log (x) Inverted graph')

    # Save the figure to the file system
    fig.savefig(f"{path}/inverted_graph.png")


def plot_basic_emissions(path: Path) -> None:
    x_axis = np.arange(24, dtype=np.int_)

    base_config_list = IntensityConfigList()
    options = base_config_list.get_country_options()
    # options = base_config_list.get_date_options(False)

    # Get the actual carbon intensities for all of the different countries
    emissions = [get_daily_intensity(country=config.country, day=config.date) for config in options]

    # Plot the actual emissions data
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    for i, emissions in enumerate(emissions):
        ax.plot(x_axis, list(emissions.get_raw_data()), label=f"{options[i].name}", linewidth=1.5)

    ax.set_xlabel("Hour of the day")
    ax.set_ylabel("Carbon intensity (gCO2eq/kWh)")
    # TODO: figure out which formatter to use
    # ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e/kWh"))

    # ax.set_title(f"Carbon Intensities on {base_config_list.get_base_value('date')}")
    # ax.set_title(f"Carbon Intensities in {base_config_list.get_base_value('country')}")
    ax.grid(True, which='major', axis="both")
    ax.legend(loc="upper center")
    # ax.legend(loc="upper left")

    fig.savefig(f"{path}/carbon_intensities.png")

def plot_hourly_emissions(emission_store: EncoderEmissions, path: Path, add_correlation: bool = False) -> None:
    x_axis = np.arange(24, dtype=np.int_)

    base_config_list = IntensityConfigList()
    configs = base_config_list.get_date_options(False)
    intensities = [calculate_emission_data_diurnal(x_axis, config, emission_store) for config in configs]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    for i, intensity in enumerate(intensities):
        ax.plot(x_axis, intensity, label=f"{configs[i].name}", linewidth=1.5)


    if add_correlation:
        direct_emissions = [get_daily_intensity(config.country, config.date) for config in configs]
        ax2 = ax.twinx()

        for i, direct_emission in enumerate(direct_emissions):
            ax2.plot(x_axis, list(direct_emission.get_raw_data()), label=f"{configs[i].name} (direct)", linewidth=1.5, linestyle="--")

        ax2.set_ylabel("Carbon intensity (gCO2eq/kWh)")
        ax2.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e/kWh"))
        ax2.set_ylim(0, 500)

        for i, intensity in enumerate(intensities):
            # TODO: what to do with the fact that it's all directly correlated... :/
            # covariance = np.cov(intensity, list(direct_emissions[i].get_raw_data()))
            # print(f"Covariance for {configs[i].name}:\n{covariance}")
            pearson = np.corrcoef(intensity, list(direct_emissions[i].get_raw_data()))
            print(f"Correlation for {configs[i].name}: {pearson[0, 1]}")
            demand_curve = DemandCurve()
            demand_data = demand_curve.request_percentages
            pearson = np.corrcoef(intensity, demand_data)
            print(f"Correlation for {configs[i].name} with demand curve: {pearson[0, 1]}")
            # factors = np.array(intensities) / np.array(list(direct_emissions[i].get_raw_data()))
            # print(f"Correlation factors for {configs[i].name}: {factors}")
            # ax.plot(x_axis, intensity, label=f"{configs[i].name}", linewidth=1.5)



    ax.set_xlabel("Hour of the day")
    ax.set_ylabel("Emissions (gCO2eq)")
    ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))

    # ax.set_title(f"Emissions")
    ax.grid(True, which='major', axis="x")
    ax.legend(loc="upper left")

    fig.savefig(f"{path}/hourly_emissions{'' if not add_correlation else '_correl'}.png")

def plot_hourly_emissions_countries(emission_store: EncoderEmissions, path: Path) -> None:
    x_axis = np.arange(24, dtype=np.int_)

    base_config_list = IntensityConfigList()
    configs = base_config_list.get_country_options()
    intensities = [calculate_emission_data_diurnal(x_axis, config, emission_store) for config in configs]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    for i, intensity in enumerate(intensities):
        ax.plot(x_axis, intensity, label=f"{configs[i].name}", linewidth=1.5)

    ax.set_xlabel("Hour of the day")
    ax.set_ylabel("Emissions (gCO2eq)")
    ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))

    # ax.set_title(f"Emissions")
    ax.grid(True, which='major', axis="x")
    ax.legend(loc="upper left")

    fig.savefig(f"{path}/hourly_emissions_countries.png")

def plot_geo_emissions(emission_store: EncoderEmissions, path: Path, relative_emissions: bool = False):
    x_axis = get_countries(True)

    config_list = IntensityConfigList()
    configs = config_list.get_hour_options(False)
    intensities = [calculate_emission_data_geographical(x_axis, config, emission_store) for config in configs]

    ticks = [get_country_name(country) for country in get_countries(True)]

    if relative_emissions:
        min_intensity = min([min(intensity) for intensity in intensities])
        intensities = [intensity / min_intensity for intensity in intensities]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    ax.grouped_bar(intensities, tick_labels=ticks, labels=[f"{config.name}" for config in configs])
    ax.set_xlabel("Country")
    if relative_emissions:
        ax.set_ylabel("Emissions increase (relative to lowest)")
    else:
        ax.set_ylabel("Emissions (gCO2eq)")

    # title = f"{"Relative e" if relative_emissions else "E"}missions over different countries on {config_list.get_base_value('date')}"

    # ax.set_title(title)
    ax.grid(True, which='major', axis="y")
    ax.legend(loc="upper left")

    fig.savefig(f"{path}/country_emissions.png")

def plot_reduction_potential(emission_store: EncoderEmissions, path: Path, relative: bool = True) -> None:
    # This function plots the reduction potential within a given country as a bar-chart
    # Meaning, there'll be a (normalized) bar for each country, showing how much % of emissions
    # can be saved by streaming at a more optimal time of day (and maybe even another encoder? ...)
    base_config_list = IntensityConfigList()
    configs = base_config_list.get_country_options()

    reduction_potential = [calculate_temporal_reduction_potential(config, emission_store, relative) for config in configs]
    countries = [get_country_name(config.country) for config in configs]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    ax.bar(countries, reduction_potential)

    ax.set_xlabel("Country")
    ax.set_ylabel(f"Reduction potential {'(%)' if relative else '(gCO2eq)'}")
    ax.set_ylim(0, 100)
    if not relative:
        ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))

    date_str = str(base_config_list.get_base_value('date'))
    awake_range = base_config_list.get_base_value('get_awake_hours')()
    # ax.set_title(f"Reduction Potential on {date_str} {awake_range.start:02d}:00h-{awake_range.stop:02d}:00")
    ax.grid(True, which='major', axis="y")

    fig.savefig(f"{path}/reduction_potential.png")

def plot_reduction_potential_box(emission_store: EncoderEmissions, path: Path, relative: bool = True) -> None:
    # This function plots the reduction potential within a given country as a bar-chart
    # Meaning, there'll be a (normalized) bar for each country, showing how much % of emissions
    # can be saved by streaming at a more optimal time of day (and maybe even another encoder? ...)

    base_config_list = IntensityConfigList()
    configs = base_config_list.get_country_options()

    # mother_list = plot_over_month(base_config_list.get_base_value('date'), configs, lambda config: calculate_temporal_reduction_potential(config, encoders[0], relative))

    mother_list = []
    iteration_total = 31
    iter_nr = 0
    iter_percentage = 0
    base_date = base_config_list.get_base_value('date')

    for day in range(1, 32):
        # Test if we can set the date to this day, if not, we skip it. This is because some months don't have 31 days.
        try:
            base_date = base_date.replace(day=day)
        except ValueError:
            # This day doesn't exist for this month, so we skip it (and all days still remaining ofc)
            print(f"[{"#"*iter_percentage}{"-"*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
            break

        if base_date >= date.today():
            # This day is in the future, so we skip it (and all days still remaining ofc)
            print(f"[{"#"*iter_percentage}{"-"*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
            break

        for config in configs:
            config.date = config.date.replace(day=day)

        reduction_potential = [calculate_temporal_reduction_potential(config, emission_store, relative) for config in configs]

        mother_list.append(reduction_potential)

        iter_nr += 1
        iter_percentage = int(iter_nr/iteration_total * 100)
        print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
    print() # Move to the next line, to continue after the iteration counter

    transpose = np.array(mother_list)

    countries = [get_country_name(config.country) for config in configs]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    ax.boxplot(transpose, tick_labels=countries)

    base_date = base_config_list.get_base_value('date')
    date_str = base_date.strftime("%B %Y")
    awake_range = base_config_list.get_base_value('get_awake_hours')() # A little hacky, whoops
    ax.set_xlabel("Country")
    ax.set_ylabel("Reduction potential (%)")
    ax.set_ylim(0, 100)

    # ax.set_title(f"Reduction Potential in {date_str}, between {awake_range.start:02d}:00-{awake_range.stop:02d}:00")
    ax.grid(True, which='major', axis="y")

    fig.savefig(f"{path}/reduction_potential_box.png")

def plot_scheduling_comparison(emission_store: EncoderEmissions, path: Path, relative: bool = False) -> None:

    # This function plots the difference in emissions between scheduling strategies.

    config_list = IntensityConfigList()
    configs = config_list.get_scheduling_options()

    if len(configs) < 2:
        print("Warning: Not enough scheduling modes configured to compare scheduling strategies. Skipping scheduling plot.")
        return

    assert configs[-1].name == "optimal", "The last config should always be the optimal one, as it is the baseline for the comparison."

    x_axis = np.arange(24, dtype=np.int_)

    intensities = [calculate_emission_data_diurnal(x_axis, config, emission_store) for config in configs]

    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    base_intensity = intensities.pop()
    if relative:
        intensities = [(intensity - base_intensity) / base_intensity * 100 for intensity in intensities]
        ax.set_ylabel("Emissions difference (%)")
    else:
        ax.plot(x_axis, base_intensity, label=f"Baseline: {configs[-1].name}", linewidth=1.5, linestyle="--", color="black")
        ax.set_ylabel("Emissions increase (+ gCO2eq)")
        ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))

    for i, intensity in enumerate(intensities):
        ax.plot(x_axis, intensity, label=f"{configs[i].name}", linewidth=1.5)
        if not relative:
            intensity = intensity - base_intensity
        if np.any(intensity < 0):
            print(f"Warning: Negative intensity values found for strategy {configs[i].name} in country {configs[i].country}: {intensity[intensity < 0]}.")
            print(f"Indices of negative values: {np.where(intensity < 0)}")

    ax.set_xlabel("Hour of the day")
    if relative:
        ax.axhline(0, color="black", linewidth=1.5, linestyle="--", label=f"Baseline ({configs[-1].name})")

    base_config = configs[-1]

    # ax.set_title(f"Scheduling Strategy Emissions Difference on {base_config.date} in {base_config.country}")
    ax.grid(True, which='major', axis="both")
    ax.legend(loc="upper left")

    fig.savefig(f"{path}/scheduling_comparison{'_rel' if relative else '_abs'}.png")

def plot_scheduling_comparison_box(emission_store: EncoderEmissions, path: Path, relative: bool = False) -> None:
    # This function plots the difference in emissions between scheduling strategies.

    config_list = IntensityConfigList()

    countries = config_list.get_raw_country_options()[:4]  # Limit to 4 countries for now, otherwise the graph looks awful
    data_dict = {}
    strategy_names = None

    for country in countries:
        base_config = config_list.get_base_config()
        base_config.country = country
        configs = config_list.get_scheduling_options(base_config=base_config)

        assert configs[-1].name == "optimal", "The last config should always be the optimal one, as it is the baseline for the comparison."

        if len(configs) < 2:
            print("Warning: Not enough scheduling modes configured to compare scheduling strategies. Skipping scheduling plot.")
            return

        if strategy_names is None:
            strategy_names = [config.name for config in configs[:-1]]  # We need this later, easy to calculate here already

        mother_list = []

        iteration_total = 31
        iter_nr = 0
        iter_percentage = 0
        base_date = base_config.date

        # General idea of the box-plot I want to create
        # I'd like to have a subplot for each strategy, and an x-axis for each country to consider
        # Then, the y-axis will show the percentage difference in emissions between the baseline and the given strategy
        # The percentage difference in emissions will be a box, which shows the distribution of the values over a full month
        # The daily aggregation method is to varied, but for now it's a simple average of all the hours in a day.

        for day in range(1, 32):
            # Test if we can set the date to this day, if not, we skip it. This is because some months don't have 31 days.
            try:
                base_date = base_date.replace(day=day)
            except ValueError:
                # This day doesn't exist for this month, so we skip it (and all days still remaining ofc)
                print(f"[{"#"*iter_percentage}{"-"*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
                break

            if base_date >= date.today():
                # This day is in the future, so we skip it (and all days still remaining ofc)
                print(f"[{"#"*iter_percentage}{"-"*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
                break

            for config in configs:
                config.date = config.date.replace(day=day)

            x_axis = np.arange(24, dtype=np.int_)
            intensity_diffs = [calculate_emission_data_diurnal(x_axis, config, emission_store, False) for config in configs]

            base_intensity = intensity_diffs.pop()
            intensity_diffs = [intensity - base_intensity for intensity in intensity_diffs]

            for i, intensity in enumerate(intensity_diffs):
                # Ignore small (presumably floating point) errors, but warn if there are any significant negative values
                # if np.any(intensity < -0.0001):
                if np.any(intensity < 0):
                    print(f"Warning: Negative intensity values found for day {day}, for strategy {configs[i].name} in country {configs[i].country}: {intensity[intensity < 0]}.")
                    print(f"Indices of negative values: {np.where(intensity < 0)}")

            if relative:
                intensity_diffs = [intensity / base_intensity * 100 for intensity in intensity_diffs]

            # TODO: method of reducing intensities to a single number, improve over just simply averaging if possible
            intensity_diffs = [np.mean(intensity) for intensity in intensity_diffs]
            # intensity_diffs = [np.min(intensity) for intensity in intensity_diffs]

            mother_list.append(intensity_diffs)

            iter_nr += 1
            iter_percentage = int(iter_nr/iteration_total * 100)
            print(f"[{"#"*iter_percentage}{"."*(100-iter_percentage)}] {iter_nr}/{iteration_total}", flush=True, end="\r")
        print() # Move to the next line, to continue after the iteration counter

        transpose = np.array(mother_list)
        data_dict[country] = transpose

    fig = plt.figure(figsize=(8, 6))
    dims = ceil(sqrt(len(data_dict)))
    for i, (country, data) in enumerate(data_dict.items()):
        ax = fig.add_subplot(dims, dims, i+1)

        ax.boxplot(data, tick_labels=strategy_names)
        ax.set_title(f"{get_country_name(country)}")
        # ax.set_xlabel("Strategy")
        ax.set_ylabel("Emissions difference (%)")
        ax.grid(True, which='major', axis="y")

    base_date = config_list.get_base_value('date')
    date_str = base_date.strftime("%B %Y")

    # fig.suptitle(f"Impact of scheduling strategies on emissions, in {date_str}")

    fig.savefig(f"{path}/scheduling_comparison_box.png")

def plot_vmaf_emissions(measurements: MeasurementList, path: Path, moment: IntensityMoment | None = None) -> None:
    # Start VMAF score at 80, which is the lowest you can go with good quality according to this source:
    # https://www.forasoft.com/learn/video-quality/articles-vqm/vmaf-explained
    x_axis = np.arange(80, 100, 1, dtype=np.int_)

    mother_list = []

    true_moment: IntensityMoment = moment if moment is not None else IntensityConfigList().get_default_moment()
    intensities = EncoderEmissions.calculate_intensities(true_moment)
    real_time_hour = true_moment.hours[TemporalGroup.REAL_TIME]

    for measurement in measurements:
        # For every measurement, get the emissions associated with the VMAF score being >x for every x in x_axis
        meas_emissions = []
        for val in x_axis:
            func: Callable[[float], bool] = lambda x: (x >= float(val))

            # TODO: this currently assumes lowest VMAF means lowest emissions, doesn't have to be the case!
            emission_store = measurement.get_emission_store(Metric.VMAF, False, func)
            if emission_store is None:
                meas_emissions.append(np.nan)
                continue
            emissions = sum(emission_store.get_emissions(intensities, real_time_hour))
            meas_emissions.append(emissions)

        mother_list.append(meas_emissions)


    # Now plot the calculated data!ñ
    # TODO: maybe plot the increase in emissions (as a percentage maybe?)
    # instead of direct emissions?
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1)

    for i, meas_emissions in enumerate(mother_list):
        ax.plot(x_axis, meas_emissions, label=f"{measurements[i].base_name}", linewidth=1.5)

    base_date = true_moment.date
    date_str = base_date.strftime("%d %B %Y")
    date_str = f"{date_str}, {real_time_hour:02d}:00"

    ax.set_xlabel("VMAF score")
    ax.set_ylabel("Associated emissions")
    ax.yaxis.set_major_formatter(mticker.EngFormatter("gCO2e"))

    ax.legend(loc="upper left")
    # ax.set_title(f"The impact of VMAF score on emissions, at {date_str}")
    ax.grid(True, which='major', axis="y")

    fig.savefig(f"{path}/VMAF_emissions.png")
