import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from enum import IntEnum

NUM_DATAPOINTS = 16

## Enum definitions

class EncoderType(IntEnum):
    LOW_ENERGY = 0
    HIGH_ENERGY = 1

class NetworkType(IntEnum):
    FIXED_NETWORK = 0
    MOBILE_NETWORK = 1

class UserTerminalType(IntEnum):
    SMARTPHONE = 0
    TABLET = 1
    LAPTOP = 2
    TV = 3
    DESKTOP_PC = 4


def calculate_datapoints(x_axis):
    # Initialize list to store energy results
    E_showAll = [[] for _ in EncoderType]

    # Video parameters
    time_Rx = 2 * 3600
    time_Tx = 2 * 3600
    time_Tx_Rx = 0

    ## UT parameters

    # UT parameters: how many devices of device type = index
    # are receiving, sending or sending and receiving
    UT_Rx_count = np.array([0, 0, 0, 1, 0])
    UT_Tx_count = np.array([0, 0, 0, 0, 1])
    UT_Tx_Rx_count = np.array([0, 0, 0, 0, 0])

    # Energy parameters for User Terminals (UT's)
    # List contains power usage info for the following device types:
    # Smartphone, Tablet, Laptop, TV, Desktop PC
    p_UT_0 = np.array([0.805, 10, 20, 100, 100])  # in W
    p_UT_Rx = np.array([1.524, 0, 0, 0, 0])       # in W
    p_UT_Tx = np.array([1.809, 0, 0, 0, 0])       # in W

    ## VP parameters
    # VP server parameters
    eta_VP = 1.08
    server_count = 1
    VP_trans_count = 1
    VP_Rx_count = VP_trans_count
    VP_copy_count = VP_trans_count * (server_count - 1) * 0.5
    VP_store_count = VP_copy_count + VP_trans_count

    # VP encoding/decoding power parameters
    p_VP_enc = np.array([0.2, 90000])    # in W
    p_VP_dec = np.array([0.719, 24.42])  # in W

    # VP energy usage rates parameters
    e_VP_store = 0.59   # Wh per MB
    e_VP_Rx = 0.624e-3  # Wh per MB
    e_VP_Tx = 0.624e-3  # Wh per MB
    E_VP_0 = 0 # TODO: this seems to nullify the calculation later below...
    # E_VP_0 = 5.57e6 # Commented in original MATLAB file...
    E_VP_0 = eta_VP * server_count * E_VP_0

    ## Network parameters

    # Power parameters for fixed networks (index 0) and mobile networks (index 1)
    p_NW_UT_0 = np.array([1.5, 0.2])    # Idle power usage in W
    p_NW_UT_r = np.array([0.03, 0.03])  # Power usage in W/Mbps
    network_type = NetworkType.FIXED_NETWORK

    # Iteration parameters
    iter_total = len(x_axis) * len(list(EncoderType))
    iter_nr = 0

    # Loop over encoder types
    for enc_type in EncoderType:
        # Select the correct bit-rate for this encoder type
        bit_rate = (2 * 4 * 10) if enc_type == EncoderType.LOW_ENERGY else (2 * 4 * 4)  # Mbps

        B_r = bit_rate * time_Rx / 8 # TODO: Seems to be how many bytes are received

        # TODO: figure out what's being calculated here
        E_VP_Rx = eta_VP * VP_Rx_count * bit_rate * time_Tx / 8 * e_VP_Tx
        E_VP_copy = eta_VP * VP_copy_count * B_r * e_VP_Tx
        E_VP_dec = eta_VP * VP_trans_count * time_Tx * p_VP_dec / 3600
        E_VP_enc = eta_VP * VP_trans_count * p_VP_enc / 3600 * time_Tx
        E_VP_store = eta_VP * VP_store_count * B_r / 8 * e_VP_store

        # We assume fixed networks between data centers
        fixed = NetworkType.FIXED_NETWORK
        E_NW_VP = VP_copy_count * time_Rx * (p_NW_UT_0[fixed] + p_NW_UT_r[fixed] * bit_rate) / 3600

        for N_D in x_axis:

            # Calculate energies for User Terminals (UT's)
            E_UT = (N_D * UT_Rx_count * time_Rx * (p_UT_0 + p_UT_Rx) +
                    N_D * UT_Tx_count * time_Tx * (p_UT_0 + p_UT_Tx) +
                    N_D * UT_Tx_Rx_count * time_Tx_Rx * (p_UT_0 + p_UT_Tx + p_UT_Rx)) / 3600

            # VP calculations
            VP_Tx_count = np.sum(N_D * UT_Rx_count)
            # TODO: figure out what's calculated here
            E_VP_Tx = eta_VP * VP_Tx_count * B_r * e_VP_Rx

            E_NW_UT = np.sum(N_D * (UT_Rx_count * time_Rx + UT_Tx_count * time_Tx + UT_Tx_Rx_count * time_Tx_Rx) *
                            (p_NW_UT_0[network_type] + p_NW_UT_r[network_type] * bit_rate)) / 3600

            # Calculate the total energy usage of the Network (NW) part
            E_NW = E_NW_UT + E_NW_VP

            # Calculate the total energy usage of the Video Provider (VP) part
            E_VP = E_VP_0 + E_VP_Tx + E_VP_Rx + E_VP_copy + \
                    E_VP_dec[enc_type] + E_VP_enc[enc_type] + E_VP_store

            # Calculate the total energy usage through the individual parts
            E_total = np.sum(E_UT) + E_VP + E_NW

            E_together = np.concatenate(([E_total], E_UT,
                                         [E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
                                          E_VP_dec[enc_type], E_VP_enc[enc_type], E_VP_store,
                                         E_NW_UT, E_NW_VP]))

            E_showAll[enc_type].append(E_together)

            iter_nr += 1
            print(f"[{"#"*iter_nr}{" "*(iter_total-iter_nr)}] {iter_nr}/{iter_total}", flush=True, end="\r")

    # Move to the next line, to continue after the iteration counter
    print()

    # Convert the python lists to np arrays
    E_showAll = list(map(lambda x: np.array(x), E_showAll))

    return E_showAll

def plot_results(E_showAll, x_axis):
    # Plot results
    fig = plt.figure(figsize=(8, 6))
    ax = fig.subplots(1)

    # Plot the two lines for the high and low energy encoding
    ax.loglog(x_axis, E_showAll[EncoderType.HIGH_ENERGY][:, 0], label='High Energy Encoder', linewidth=1.5)
    ax.loglog(x_axis, E_showAll[EncoderType.LOW_ENERGY][:, 0], label='Low Energy Encoder', linewidth=1.5)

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
    fig.savefig('../images/energy_consumption_plot.png')


# TODO: This function contains a bug: index -1 is 10m clicks, not 1m clicks
# However, the authors have made the same error, so changing it will make
# the two not match up anymore. Somehow we should handle this
def scenario_analysis(E_showAll):
    # Scenario analysis
    perVid_1click_highEnergyEnc = E_showAll[EncoderType.HIGH_ENERGY][0, 0]
    perVid_1Mioclick_highEnergyEnc = E_showAll[EncoderType.HIGH_ENERGY][-1, 0]

    perVid_1click_lowEnergyEnc = E_showAll[EncoderType.LOW_ENERGY][0, 0]
    perVid_1Mioclick_lowEnergyEnc = E_showAll[EncoderType.LOW_ENERGY][-1, 0]

    n1clicks = 49990
    n1Mioclicks = 10

    E_highEnc = n1clicks * perVid_1click_highEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc
    E_lowEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_lowEnergyEnc
    E_optEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc

    print("Energy if all high-energy encoder:", E_highEnc)
    print("Energy if all low-energy encoder:", E_lowEnc)
    print("Energy if optimized encoder:", E_optEnc)

# Script entry point
if __name__ == "__main__":
    x_axis = np.logspace(0, 7, num=NUM_DATAPOINTS)
    E_showAll = calculate_datapoints(x_axis)
    plot_results(E_showAll, x_axis)
    scenario_analysis(E_showAll)
