import numpy as np
import numpy.typing as npt
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path
from data_class import DataClass, EncoderType, NetworkType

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

    # TODO: Receive a DataClass instance which should define a "enc_type"
    # function of sorts, that calculates and stores the right values for
    # the given "enc_type" (optionally just redo those calculations every time in this function)
    # Then, this function only calculates the last few values, and combines
    # them into a single, total energy value.
    return (0, None)


def calculate_datapoints(x_axis: npt.NDArray[np.float64]) -> list[npt.NDArray[np.float64]]:
    # Initialize list to store energy results
    E_showAll: list[npt.NDArray[np.float64]] = []

    # Define as `d`, as it's nice and short haha
    d = DataClass()

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        # Select the correct bit-rate for this encoder type
        bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps

        B_r = bit_rate * d.time_Rx / 8 # TODO: Seems to be how many bytes are received

        # TODO: figure out what's being calculated here
        E_VP_Rx = d.eta_VP * d.VP_Rx_count * bit_rate * d.time_Tx / 8 * d.e_VP_Tx
        E_VP_copy = d.eta_VP * d.VP_copy_count * B_r * d.e_VP_Tx
        E_VP_dec = d.eta_VP * d.VP_trans_count * d.time_Tx * d.p_VP_dec / 3600
        E_VP_enc = d.eta_VP * d.VP_trans_count * d.p_VP_enc / 3600 * d.time_Tx
        E_VP_store = d.eta_VP * d.VP_store_count * B_r / 8 * d.e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        E_NW_VP = d.VP_copy_count * d.time_Rx * (d.p_NW_UT_0[fixed] + d.p_NW_UT_r[fixed] * bit_rate) / 3600

        # Create an empty list for the energy values calculated in loop below
        energy_values: list[float] = list()

        for device_count in x_axis:

            # Calculate energies for User Terminals (UT's)
            E_UT = (device_count * d.UT_Rx_count * d.time_Rx * (d.p_UT_0 + d.p_UT_Rx) +
                    device_count * d.UT_Tx_count * d.time_Tx * (d.p_UT_0 + d.p_UT_Tx) +
                    device_count * d.UT_Tx_Rx_count * d.time_Tx_Rx * (d.p_UT_0 + d.p_UT_Tx + d.p_UT_Rx)) / 3600

            # if device_count == 1 and enc_type == EncoderType.LOW_ENERGY:
            #     print(f"E_UT: {E_UT}")

            # VP calculations
            VP_Tx_count = np.sum(device_count * d.UT_Rx_count)
            # TODO: figure out what's calculated here
            E_VP_Tx = d.eta_VP * VP_Tx_count * B_r * d.e_VP_Rx

            E_NW_UT = np.sum(device_count * (d.UT_Rx_count * d.time_Rx + d.UT_Tx_count * d.time_Tx + d.UT_Tx_Rx_count * d.time_Tx_Rx) *
                            (d.p_NW_UT_0[d.network_type] + d.p_NW_UT_r[d.network_type] * bit_rate)) / 3600

            # Calculate the total energy usage of the Network (NW) part
            E_NW = E_NW_UT + E_NW_VP

            # Calculate the total energy usage of the Video Provider (VP) part
            E_VP = d.E_VP_0 + E_VP_Tx + E_VP_Rx + E_VP_copy + \
                    E_VP_dec[enc_type] + E_VP_enc[enc_type] + E_VP_store

            # Calculate the total energy usage through the individual parts
            E_total: float = np.sum(E_UT) + E_VP + E_NW

            # What the E_together array represents:
            # E_showAll[row] = E_together = [
            #   total_energy,
            #   E_UT_Rx, E_UT_Tx, E_UT_TxRx,
            #   E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
            #   E_VP_dec, E_VP_enc, E_VP_store,
            #   E_NW_UT, E_NW_VP
            # ]

            # This way of putting everything together is quite shitty.
            # This should be improved, but we don't use it atm, so no hurry
            # TODO: improve when we want to use this again.
            _E_together = np.concatenate(([E_total], E_UT,
                                          [d.E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
                                           E_VP_dec[enc_type], E_VP_enc[enc_type], E_VP_store,
                                           E_NW_UT, E_NW_VP]))

            energy_values.append(E_total)

            # TODO: we want to end up with the statement below being
            # all that's needed to be called in this loop.
            # energy_values.append(calculate_energy_usage(device_count, enc_type))

            iter_nr += 1
            print(f"[{"#"*iter_nr}{"."*(iter_total-iter_nr)}] {iter_nr}/{iter_total}", flush=True, end="\r")

        E_showAll.insert(enc_type, np.array(energy_values, dtype=np.float64))

    # Move to the next line, to continue after the iteration counter
    print()

    return E_showAll

def plot_results(E_showAll: list[npt.NDArray[np.float64]], x_axis: npt.NDArray[np.float64], path: Path):
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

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
def scenario_analysis(E_showAll: list[npt.NDArray[np.float64]]):
    # Scenario analysis
    perVid_1click_highEnergyEnc = E_showAll[EncoderType.HIGH_ENERGY][0]
    perVid_1Mioclick_highEnergyEnc = E_showAll[EncoderType.HIGH_ENERGY][-1]

    perVid_1click_lowEnergyEnc = E_showAll[EncoderType.LOW_ENERGY][0]
    perVid_1Mioclick_lowEnergyEnc = E_showAll[EncoderType.LOW_ENERGY][-1]

    n1clicks = 49990
    n1Mioclicks = 10

    E_highEnc = n1clicks * perVid_1click_highEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc
    E_lowEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_lowEnergyEnc
    E_optEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc

    print("Energy if all high-energy encoder:", E_highEnc)
    print("Energy if all low-energy encoder:", E_lowEnc)
    print("Energy if optimized encoder:", E_optEnc)
