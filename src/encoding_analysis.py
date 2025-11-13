import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# Initialize list to store energy results
E_showAll = []

# Loop over encoder types (1: high energy, 2: low energy)
for enc_type in range(1, 3):
    for i in range(8):  # i = 0 to 7
        # Video parameters
        t_Rx = 2 * 3600
        t_Tx = 2 * 3600
        t_Tx_Rx = 0

        if enc_type == 1:
            b_r = 2 * 4 * 4  # Mbps
            indTransc = 2  # SW
        else:
            b_r = 2 * 4 * 10  # Mbps
            indTransc = 1  # HW

        # UT parameters
        N_D = 10 ** i
        N_UT_Rx = np.array([0, 0, 0, 1, 0])
        N_UT_Tx = np.array([0, 0, 0, 0, 1])
        N_UT_Tx_Rx = np.array([0, 0, 0, 0, 0])
        indNW = 1  # fixed network

        # VP parameters
        N_servers = 1
        N_VP_Tx = np.sum(N_D * N_UT_Rx)
        N_VP_trans = 1
        N_VP_Rx = N_VP_trans
        N_VP_copy = N_VP_trans * (N_servers - 1) * 0.5
        N_VP_store = N_VP_copy + N_VP_trans

        # Energy parameters
        p_UT_0 = np.array([0.805, 10, 20, 100, 100])
        p_UT_Rx = np.array([1.524, 0, 0, 0, 0])
        p_UT_Tx = np.array([1.809, 0, 0, 0, 0])

        eta_VP = 1.08
        p_VP_enc = np.array([0.2, 90000])
        p_VP_dec = np.array([0.719, 24.42])
        e_VP_store = 0.59
        e_VP_Rx = 0.624e-3
        e_VP_Tx = 0.624e-3
        E_VP_0 = 0

        p_NW_UT_0 = np.array([1.5, 0.2])
        p_NW_UT_r = np.array([0.03, 0.03])

        # Calculate energies
        E_UT = (N_D * N_UT_Rx * t_Rx * (p_UT_0 + p_UT_Rx) +
                N_D * N_UT_Tx * t_Tx * (p_UT_0 + p_UT_Tx) +
                N_D * N_UT_Tx_Rx * t_Tx_Rx * (p_UT_0 + p_UT_Tx + p_UT_Rx)) / 3600

        B_r = b_r * t_Rx / 8
        E_VP_0 = eta_VP * N_servers * E_VP_0
        E_VP_Tx = eta_VP * N_VP_Tx * B_r * e_VP_Rx
        E_VP_Rx = eta_VP * N_VP_Rx * b_r * t_Tx / 8 * e_VP_Tx
        E_VP_copy = eta_VP * N_VP_copy * B_r * e_VP_Tx
        E_VP_dec = eta_VP * N_VP_trans * t_Tx * p_VP_dec / 3600
        E_VP_enc = eta_VP * N_VP_trans * p_VP_enc / 3600 * t_Tx
        E_VP_store = eta_VP * N_VP_store * B_r / 8 * e_VP_store

        E_NW_UT = np.sum(N_D * (N_UT_Rx * t_Rx + N_UT_Tx * t_Tx + N_UT_Tx_Rx * t_Tx_Rx) *
                         (p_NW_UT_0[indNW - 1] + p_NW_UT_r[indNW - 1] * b_r)) / 3600
        E_NW_VP = N_VP_copy * t_Rx * (p_NW_UT_0[0] + p_NW_UT_r[0] * b_r) / 3600

        E_together = np.concatenate(([np.sum(E_UT) + E_VP_0 + E_VP_Tx + E_VP_Rx + E_VP_copy +
                                       E_VP_dec[indTransc - 1] + E_VP_enc[indTransc - 1] + E_VP_store +
                                       E_NW_UT + E_NW_VP],
                                      E_UT, [E_VP_0, E_VP_Tx, E_VP_Rx, E_VP_copy,
                                             E_VP_dec[indTransc - 1], E_VP_enc[indTransc - 1], E_VP_store,
                                             E_NW_UT, E_NW_VP]))

        E_showAll.append(E_together)

E_showAll = np.array(E_showAll)

# Plot results
fig = plt.figure(figsize=(8, 6))
ax = fig.subplots(1)

x_axis = np.logspace(0, 7, num=8)

# Plot the two lines for the high and low energy encoding
ax.loglog(x_axis, E_showAll[0:8, 0], label='High Energy Encoder', linewidth=1.5)
ax.loglog(x_axis, E_showAll[8:16, 0], label='Low Energy Encoder', linewidth=1.5)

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

# Scenario analysis
perVid_1click_highEnergyEnc = E_showAll[0, 0]
perVid_1Mioclick_highEnergyEnc = E_showAll[7, 0]
perVid_1click_lowEnergyEnc = E_showAll[8, 0]
perVid_1Mioclick_lowEnergyEnc = E_showAll[15, 0]

n1clicks = 49990
n1Mioclicks = 10

E_highEnc = n1clicks * perVid_1click_highEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc
E_lowEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_lowEnergyEnc
E_optEnc = n1clicks * perVid_1click_lowEnergyEnc + n1Mioclicks * perVid_1Mioclick_highEnergyEnc

print("Energy if all high-energy encoder:", E_highEnc)
print("Energy if all low-energy encoder:", E_lowEnc)
print("Energy if optimized encoder:", E_optEnc)