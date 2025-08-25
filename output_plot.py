#!/usr/bin/env python

# Copyright 2025 ETH Zurich
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
# http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


import os
import pickle
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns


def read_files_sizes_s(directory_path, topology_type, failure_type):
    data = {}
    data_au = {}
    data_uu = {}
    for s in topology_sizes:
        # print('topo s', s)
        data[s] = {}
        data_au[s] = {}
        data_uu[s] = {}
        for failure_s in failure_sizes:
            # print('failure s', failure_s)
            data[s][failure_s] = []
            data_au[s][failure_s] = []
            data_uu[s][failure_s] = []
            for iteration in iterations:
                filename = f"{s}_{iteration}_{duration}_{failure_s}_{failure_type}_k_means_{topology_type}.pkl"
                filepath = os.path.join(directory_path, filename)
                # print(filepath)
                # if os.path.exists(filepath):
                with open(filepath, 'rb') as f:
                    content = pickle.load(f)
                    value = content[1]
                    print(sum(value))
                    value_au = content[24]
                    value_uu = content[26]
                    data[s][failure_s].extend(value)
                    data_au[s][failure_s].extend(value_au)
                    data_uu[s][failure_s].extend(value_uu)

                    if iteration == 0 and s == size:
                        reach = content[20]
                        reach1 = content[21]
                        reach2 = content[22]

    # print(reach[20][1])
    return data, reach, reach1, reach2, data_au, data_uu


def read_files_sizes_g(directory_path, topology_type, failure_type):
    data = {}
    data_au = {}
    data_uu = {}
    for s in topology_sizes:
        # print('topo s', s)
        data[s] = {}
        data_au[s] = {}
        data_uu[s] = {}
        for typ in types:
            data[s][typ] = []
            data_au[s][typ] = []
            data_uu[s][typ] = []
            for iteration in iterations:
                filename = f"{s}_{iteration}_{duration}_{failure_s}_{failure_type}_{typ}_k_means_{topology_type}.pkl"
                print(filename)
                filepath = os.path.join(directory_path, filename)
                # print(filepath)
                # if os.path.exists(filepath):
                with open(filepath, 'rb') as f:
                    content = pickle.load(f)
                    value = content[0]
                    value_au = content[24]
                    value_uu = content[26]
                    data[s][typ].append(value)
                    data_au[s][typ].extend(value_au)
                    data_uu[s][typ].extend(value_uu)

    return data, data_au, data_uu


def plot_vs_topology(values):
    f_sizes = sorted(values[list(values.keys())[0]].keys())

    plt.figure(figsize=(12, 6))

    for f_size in f_sizes:
        medians = [np.median(values[s][f_size]) for s in sorted(values.keys())]
        plt.plot(sorted(values.keys()), medians, marker='o', label=f'Failure Size {f_size}')

    plt.title('Median vs Topology Size for Different Failure Sizes')
    plt.xlabel('Topology Size')
    plt.ylabel('Median Value')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()


def plot_median_vs_failure(values):
    t_sizes = sorted(values.keys())

    plt.figure(figsize=(12, 6))

    for s in t_sizes:
        medians = [np.median(values[s][f_size]) for f_size in sorted(values[s].keys())]
        plt.plot(sorted(values[s].keys()), medians, marker='o', label=f'Topology Size {s}')

    plt.title('Median vs Failure Size for Different Topology Sizes')
    plt.xlabel('Failure Size')
    plt.ylabel('Median Value')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()


def plot_reachability(reach):
    reach_2 = {}
    for i in reach:
        reach_2[round(i, 0)] = reach[i]
    x = list(reach_2.keys())
    y = list(reach_2.values())
    y = (y - np.min(y)) / (np.max(y) - np.min(y))
    plt.plot(x, y, linewidth=1.5)
    plt.xlabel('Time', fontsize=14, fontweight='bold')
    plt.ylabel('Reachability', fontsize=14, fontweight='bold')
    plt.xticks(fontsize=12)
    plt.yticks(fontsize=12)
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.tight_layout()
    # reachability
    title = 'Reachability'
    xlabel = 'Time (sec)'
    ylabel = 'Reachability'
    latex_content = r"""
    \begin{tikzpicture}
    \begin{axis}[
        %title={""" + title + r"""}, 
        xlabel={""" + xlabel + r"""}, 
        ylabel={""" + ylabel + r"""}, 
        grid=both,
        width=4cm,
        height=3cm,
    ]
    \addplot[blue,smooth] coordinates {
    """
    # Add data points to the LaTeX content
    for i in range(len(x)):
        latex_content += f"({x[i]}, {y[i]}) "

    # End the LaTeX document
    latex_content += r"""
    };
    \end{axis}
    \end{tikzpicture}
    """
    print(latex_content)


def main():
    directory_path = 'output/'
    filename = 'output/300_7_100_20_au_FR_k_means_2305.pkl'
    with open(filename, 'rb') as f:
        All = pickle.load(f)
    U = All[27]
    print(len(U))
    aux = "configs/300_7_100_20_au_FR_k_means_2305_country.pkl"
    with open(aux, 'rb') as f:
        country = pickle.load(f)
    print(country)
    print(country[-1])
    print(len(country)-1)
    m = 1

    for topology_type in topology_types:
        for failure_type in failure_types:
            if m == 1:
                data, reach, reach1, reach2, data_au, data_uu = read_files_sizes_s(directory_path, topology_type, failure_type)
                L_lower_whisker = []
                L_lower_quartile = []
                L_Median = []
                L_upper_quartile = []
                L_upper_whisker = []
                L_Mean = []
                for failure_s in failure_sizes:
                    values = data[size][failure_s]
                    if len(values) == 0:
                        values = [0]
                    q1 = round(np.percentile(values, 25), 2)
                    q3 = round(np.percentile(values, 75), 2)
                    iqr = q3 - q1
                    lower_whisker = max(q1 - 1.5 * iqr, min(values))
                    upper_whisker = min(q3 + 1.5 * iqr, max(values))
                    L_Mean.append(round(np.sum(values), 2))
                    L_lower_whisker.append(round(lower_whisker, 2))
                    L_lower_quartile.append(q1)
                    L_Median.append(round(np.median(values), 2))
                    L_upper_quartile.append(q3)
                    L_upper_whisker.append(round(upper_whisker, 2))
            else:
                data, data_au, data_uu = read_files_sizes_g(directory_path, topology_type, failure_type)
                L_lower_whisker = []
                L_lower_quartile = []
                L_Median = []
                L_upper_quartile = []
                L_upper_whisker = []
                L_Mean = []
                for typ in types:
                    values = data[size][typ]
                    q1 = round(np.percentile(values, 25), 2)
                    q3 = round(np.percentile(values, 75), 2)
                    iqr = q3 - q1
                    lower_whisker = max(q1 - 1.5 * iqr, min(values))
                    upper_whisker = min(q3 + 1.5 * iqr, max(values))
                    L_Mean.append(round(np.sum(values), 2))
                    # L_lower_whisker.append(np.percentile(values, 0))
                    L_lower_whisker.append(round(lower_whisker,2))
                    L_lower_quartile.append(q1)
                    L_Median.append(round(np.median(values), 2))
                    L_upper_quartile.append(q3)
                    # L_upper_whisker.append(np.percentile(values, 100))
                    L_upper_whisker.append(round(upper_whisker,2))

            print(0, L_Mean)
            print(1, L_Median)
            print(2, L_lower_quartile)
            print(3, L_upper_quartile)
            data_vectors = {
                'Median': L_Median,
                'Q1': L_lower_quartile,
                'Q4': L_upper_quartile,
                'Low Whisker': L_lower_whisker,
                'High Whisker': L_upper_whisker,
                'Mean': L_Mean  # Rounded values
            }
            latex_code = r'''
            '''
            ep = 0.001
            for idx in range(0, len(L_Median)):
                opacity = 0.7
                latex_code += f'''
                %boxplot {idx}
                \\addplot+[
                    fill,
                    fill opacity={opacity},
                    fill=color, % Set fill color to magenta
                    draw=linecolor,   % Set outline color to black
                    thick,        % Set the thickness of the outline
                boxplot prepared={{
                  median={max(data_vectors['Median'][idx], ep)},
                  upper quartile={max(data_vectors['Q4'][idx], ep)},
                  lower quartile={max(data_vectors['Q1'][idx], ep)},
                  upper whisker={max(data_vectors['High Whisker'][idx], ep)},
                  lower whisker={max(data_vectors['Low Whisker'][idx], ep)}
                }},
                ] coordinates {{}};
                    '''

            print(latex_code)
            # plot_vs_topology(data)


topology_sizes = [20]
size = 20
GEO = 1
iterations = [0] # , 1, 2, 3, 4, 5, 6, 7, 8, 9
# failure_sizes = [1, 3, 10, 20, 30, 40, 50, 60, 70, 80, 90]
types = ['US', 'CN', 'FR', 'RU', 'SG', 'TW', 'DE']
failure_sizes = [1, 40, 80]
failure_size = 80
failure_types = ['random']
topology_types = ['2305']
duration = 100


if __name__ == "__main__":
    main()
