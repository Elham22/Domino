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


import xml.etree.ElementTree as ET
import numpy as np
from sklearn.cluster import KMeans
from pycaida import gen_xml
import random
import pickle
import hashlib
import networkx as nx
from os.path import exists
import sys
from collections import Counter


# ======================== Global Variables ========================
MRAI = (30, 5)
DIVIDE = None
ITERATION = []
TYPES = []
PAIRS = []
PERCENT_O = []
CORE_SIZES = []
NUMBERS = []
DUS = []
EVENT_TIME = 1000
COEFFICIENT = 1
ALPHA1, ALPHA2 = 1.5, 1.5
XM1, XM2 = 3, 3
DESIGN = "IXP"
BACKBONE = []
ONE_ROUTER = 0
PFX2AS = ""
GEO_FOLDER = ""
OUTPUT_FOLDER = ""
TOPOLOGY_FOLDER = ""
FILES_FOLDER = ""
FAILURE_TYPE = 0

IT = 0
TYP = ""
PAIR = 0
PERCENT = 0
CORE_SIZE = 0
NUM = 0
TT = 0
DU = 0
XM = 10
ALPHA = 1.5
WRITE_MAIN_TOPOLOGY = None
WRITE_IXP_TOPOLOGY = None
APPLY_IXP = None

OF = ''
OFB = ''
GOSI = ''
AUX_file = ""
PER_ROUTER = 1


def fail_on(alpha1, alpha2, xm1, xm2, duration, sd):
    """
    Simulate failure and revival times using a Pareto distribution.

    Parameters:
        alpha1: Shape parameter for off-duration.
        alpha2: Shape parameter for on-duration.
        xm1: Scale parameter for off-duration.
        xm2: Scale parameter for on-duration.
        duration: Total simulation time.
        sd: Seed string for reproducibility.

    Returns:
        Tuple of two lists: (failure_times, revival_times)
    """
    cur_t = 0
    failure_times = []
    revival_times = []
    r_c = 0

    def seeded_pareto(alpha, xm, seed_suffix):
        seed = int(hashlib.sha256((sd + seed_suffix).encode('utf-8')).hexdigest(), 16) % (10 ** 8)
        np.random.seed(seed)
        return max(1, round(np.random.pareto(alpha) * xm, 2))

    # Initial on-duration
    r_c += 1
    cur_t += seeded_pareto(alpha2, xm2, "")
    if cur_t <= duration:
        failure_times.append(EVENT_TIME + cur_t)

        while True:
            # Off duration
            r_c += 1
            cur_t += seeded_pareto(alpha1, xm1, str(r_c - 1))
            if cur_t > duration:
                break
            revival_times.append(EVENT_TIME + cur_t)

            # On duration
            r_c += 1
            cur_t += seeded_pareto(alpha2, xm2, str(r_c - 1))
            if cur_t > duration:
                failure_times.append(revival_times[-1] + 0.1)
                break
            failure_times.append(EVENT_TIME + cur_t)

    return failure_times, revival_times


def core_det():
    back = []
    if CORE_SIZE == 15:
        back = [7018, 3356, 3491, 3320, 3257, 6830, 2914, 5511, 1239, 6453, 6762, 1299, 12956, 701, 6461]
    return back


def per_det(percent):
    if FAILURE_TYPE in [5, 6]:
        per = 111
    else:
        per = percent
    return per


def find_ixp_members(asd):
    ixp_members = set()
    for AS_number in asd:
        # if not in BACKBONE and have one neighbor in BACKBONE --> IXP member
        if AS_number not in BACKBONE:
            for rou in asd[AS_number]:
                for neighbor_ in asd[AS_number][rou]:
                    Nei_AS = neighbor_[0]
                    if Nei_AS in BACKBONE:
                        ixp_members.add(AS_number)
    return ixp_members


def write_failure_events(to_fail_comp, output_file, later, ixp_members, not_to_fail, ixp_nodes, ixp_links, ixp):
    """
    Write link failure/up events to configuration files.

    Parameters:
        to_fail_comp: List of components to fail or recover.
        output_file: Base filename for output.
        later: Flag for delayed IXP processing.
        ixp_members: List of IXP member ASes.
        not_to_fail: Pairs of ASes not to fail.
        ixp_nodes: Nodes in the IXP graph.
        ixp_links: Links in the IXP graph.
        ixp: Flag indicating if IXP processing is required.
    """
    ff_e = None
    ff_b_e = None

    # Open the appropriate output file
    if not ixp:
        ff_e = open(output_file + '_e.cfg', 'w')
        print("event rib 999", file=ff_e)
    else:
        ff_b_e = open(output_file + '_e.cfg', 'w')
        print("event rib 999", file=ff_b_e)

    disconnected_ASes = []
    IXP_G = nx.MultiGraph()
    IXP_G.add_nodes_from(ixp_nodes)
    IXP_G.add_edges_from(ixp_links)

    for lf_str in to_fail_comp:
        lf = (int(lf_str[0].split('.')[0]), int(lf_str[1].split('.')[0]))
        sec = lf_str[2]
        s, d = lf_str[0], lf_str[1]

        target_file = ff_e if not ixp else ff_b_e

        # Handle non-IXP events
        if not ixp:
            event_type = "link-down" if lf_str[3] == 1 else "link-up"
            print(f"event {event_type} {s} {d} {sec}", file=target_file)
            continue

        # Handle IXP events involving backbone nodes
        if lf[0] in BACKBONE or lf[1] in BACKBONE:
            if lf_str[3] == 1:
                IXP_G.remove_edge(lf[0], lf[1])
            else:
                IXP_G.add_edge(lf[0], lf[1])

            if later == 0 and not nx.is_connected(IXP_G):
                for i in ixp_members:
                    for j in ixp_members:
                        if i == j or (i, j) in not_to_fail:
                            continue
                        ss, dd = f"{i}.1000", f"{j}.1000"
                        if lf_str[3] == 1 and (i, j) not in disconnected_ASes and not nx.has_path(IXP_G, i, j):
                            disconnected_ASes.extend([(i, j), (j, i)])
                            print(f"event link-down {ss} {dd} {sec}", file=ff_b_e)
                        elif lf_str[3] == 0 and (i, j) in disconnected_ASes and nx.has_path(IXP_G, i, j):
                            disconnected_ASes.remove((i, j))
                            disconnected_ASes.remove((j, i))
                            print(f"event link-up {ss} {dd} {sec}", file=ff_b_e)

            # Always fail the backbone link itself if PAIR != 101
            if PAIR != 101:
                event_type = "link-down" if lf_str[3] == 1 else "link-up"
                print(f"event {event_type} {s} {d} {sec}", file=ff_b_e)
        else:
            # Non-backbone IXP events
            event_type = "link-down" if lf_str[3] == 1 else "link-up"
            print(f"event {event_type} {s} {d} {sec}", file=ff_b_e)

    # Handle late IXP processing
    if ixp == 1 and later == 1 and not nx.is_connected(IXP_G):
        for i in ixp_members:
            for j in ixp_members:
                if i == j or (i, j) in disconnected_ASes or (i, j) in not_to_fail:
                    continue
                if not nx.has_path(IXP_G, i, j):
                    disconnected_ASes.extend([(i, j), (j, i)])
                    ss, dd = f"{i}.1000", f"{j}.1000"
                    print(f"event link-down {ss} {dd} {EVENT_TIME}", file=ff_b_e)

    # Finalize files
    if not ixp:
        print("debug show-final-ribs", file=ff_e)
        ff_e.close()
    else:
        print("debug show-final-ribs", file=ff_b_e)
        ff_b_e.close()


def failure_time_det(to_fail, str_links):
    """
    Determine failure and revival times for network links or routers based on FAILURE_TYPE.

    Parameters:
        to_fail: List of links or router neighbors to fail.
        str_links: List of all network links.

    Returns:
        to_fail_comp: Sorted list of failure/revival events.
        later: Flag indicating if failures should be processed later.
    """
    duration = DU
    later = 0
    to_fail_comp = []
    to_fail_cas = []

    # Failure types with direct random or Pareto-based failures
    if FAILURE_TYPE in [1, 5, 7, 9]:
        if DU == 0:
            later = 1
            for lf_str in to_fail:
                to_fail_comp.append((lf_str[0], lf_str[1], EVENT_TIME, 1))
        else:
            for lf_str in to_fail:
                lf = (int(lf_str[0].split('.')[0]), int(lf_str[1].split('.')[0]))
                seed_input = str(lf) + str(IT) if FAILURE_TYPE == 7 else str(lf_str) + str(IT)
                seed = int(hashlib.sha256(seed_input.encode('utf-8')).hexdigest(), 16) % (10**8)
                np.random.seed(seed)
                sec = EVENT_TIME + min(round(np.random.pareto(ALPHA) * XM, 2), 100)
                to_fail_comp.append((lf_str[0], lf_str[1], sec, 1))

    # Failure types that use fail_on patterns
    elif FAILURE_TYPE in [2, 6, 8, 10]:
        Pat_f, Pat_r = {}, {}
        for lf_str in to_fail:
            if FAILURE_TYPE in [6, 10]:
                sd = str(IT)
            else:
                sd = str(lf_str) + str(IT)

            failure, revival = fail_on(ALPHA1, ALPHA2, XM1, XM2, duration, sd)
            de = round(random.uniform(-10, 10), 2) if FAILURE_TYPE in [6, 10] else 0

            if FAILURE_TYPE == 8:
                lf = (int(lf_str[0].split('.')[0]), int(lf_str[1].split('.')[0]))
                if lf in Pat_r:
                    failure, revival = Pat_f[lf], Pat_r[lf]
                else:
                    Pat_f[lf], Pat_r[lf] = failure, revival

            for f in failure:
                val = min(max(f + de, EVENT_TIME), EVENT_TIME + DU) if FAILURE_TYPE in [6, 10] else f
                to_fail_comp.append((lf_str[0], lf_str[1], val, 1))
            for r in revival:
                val = min(max(r + de, EVENT_TIME), EVENT_TIME + DU) if FAILURE_TYPE in [6, 10] else r
                to_fail_comp.append((lf_str[0], lf_str[1], val, 0))

    # Router-based failures (cascading)
    elif FAILURE_TYPE in [3, 4]:
        router_neighbors = to_fail
        all_routers = list(router_neighbors.keys())

        random.seed(str(IT))
        s = random.sample(all_routers, 1)[0]
        random.seed(str(IT))
        d = random.sample(sorted(router_neighbors[s]), 1)[0]

        start = (s, d)
        visited_routers = {start[0], start[1]}
        failed_routers = {start[0], start[1]}
        SEC, DEL = {}, {}

        if FAILURE_TYPE == 3:
            seed = int(hashlib.sha256((str(start) + str(IT)).encode('utf-8')).hexdigest(), 16) % (10**8)
            np.random.seed(seed)
            sec = EVENT_TIME + min(round(np.random.pareto(ALPHA) * XM, 2), 100)
            SEC[start[0]] = sec
            SEC[start[1]] = sec
            to_fail_comp.append((start[0], start[1], sec, 1))
            to_fail_cas.append((start[0], start[1]))

            adjacent_links = {(rou, nei) for rou in failed_routers for nei in router_neighbors[rou] if nei not in visited_routers}
            while adjacent_links:
                for link in adjacent_links:
                    random.seed(str(link) + str(IT))
                    if random.random() <= PERCENT / 100:
                        sec = SEC[link[0]] + round(random.uniform(0, 10), 2)
                        SEC[link[1]] = sec
                        if link[0].split('.')[1] != '1000' and link[1].split('.')[1] != '1000':
                            to_fail_comp.append((link[0], link[1], sec, 1))
                            to_fail_cas.append((link[0], link[1]))
                        failed_routers.update(link)
                    visited_routers.update(link)
                adjacent_links = {(rou, nei) for rou in failed_routers for nei in router_neighbors[rou] if nei not in visited_routers}

        else:  # FAILURE_TYPE == 4
            sd = str(start) + str(IT)
            failure, revival = fail_on(ALPHA1, ALPHA2, XM1, XM2, duration, sd)
            to_fail_cas.append((start[0], start[1]))
            for f in failure:
                to_fail_comp.append((start[0], start[1], f, 1))
            for r in revival:
                to_fail_comp.append((start[0], start[1], r, 0))

            DEL[start[0]] = 0
            DEL[start[1]] = 0
            adjacent_links = {(rou, nei) for rou in failed_routers for nei in router_neighbors[rou] if nei not in visited_routers}

            while adjacent_links:
                for link in adjacent_links:
                    random.seed(str(link) + str(IT))
                    if random.random() <= PERCENT / 100:
                        de = DEL[link[0]] + round(random.uniform(0, 10), 2)
                        DEL[link[1]] = de
                        if link[0].split('.')[1] != '1000' and link[1].split('.')[1] != '1000':
                            to_fail_cas.append((link[0], link[1]))
                            for f in failure:
                                to_fail_comp.append((link[0], link[1], min(max(f + de, EVENT_TIME), EVENT_TIME + DU), 1))
                            for r in revival:
                                to_fail_comp.append((link[0], link[1], min(max(r + de, EVENT_TIME), EVENT_TIME + DU), 0))
                        failed_routers.update(link)
                    visited_routers.update(link)
                adjacent_links = {(rou, nei) for rou in failed_routers for nei in router_neighbors[rou] if nei not in visited_routers}

        # Group routers for analysis
        group1, group2, group3 = set(), set(), set()
        for li in str_links:
            group3.update([li[0], li[1], li[0].split('.')[0] + '.1000', li[1].split('.')[0] + '.1000'])
        for li in to_fail_cas:
            group1.update([li[0], li[1]])
            group2.update(router_neighbors[li[0]])
            group2.update(router_neighbors[li[1]])
        group2 -= group1
        group3 -= group2
        group3 -= group1

        Routers_groups = {0: group1, 1: group2, 2: group3}
        with open(AUX_file + '.pkl', 'wb') as ff:
            pickle.dump(Routers_groups, ff)

    to_fail_comp = sorted(to_fail_comp, key=lambda x: x[2])
    print('num of links =', len(str_links))
    print('num of failed links =', len(to_fail_cas) if FAILURE_TYPE in [3, 4] else len(to_fail))
    print('failure scale =', PERCENT)
    print('num of events =', len(to_fail_comp))

    return to_fail_comp, later


def write_announcements(all_routers, list_of_ases, output_file, ixp):
    """
    Write prefix announcement events for routers and ASes.

    Parameters:
        all_routers: List of router identifiers.
        list_of_ases: List of AS numbers.
        output_file: Base filename for output configuration.
        ixp: Flag indicating if IXP-related rules apply.
    """
    with open(PFX2AS) as f:
        Lines = f.readlines()

    AS_to_prefix = {}
    All_prefixes = set()
    for line in Lines:
        li = line.strip().split('\t')
        prefix = li[0] + '/' + li[1]
        All_prefixes.add(prefix)
        for AS in map(int, li[2].split(',')):
            AS_to_prefix.setdefault(AS, []).append(prefix)

    All_prefixes = list(All_prefixes)
    Translate = {}

    if PER_ROUTER:
        file_handles = {f'ff_e{i}': open(f"{output_file}_{i}.cfg", 'w') for i in range(10)}
        file_handles['ff_e1000'] = open(f"{output_file}_1000.cfg", 'w')

        for ind, i in enumerate(all_routers):
            router_index = i.split('.')[1]
            pref = All_prefixes[ind].split('/')[0] + '/32'
            Translate[pref] = i
            if ixp and PAIR == 101 and i.split('.')[0] in BACKBONE:
                continue
            print(f"event announce-prefix {i} {pref} 0", file=file_handles[f'ff_e{router_index}'])

        for ref in list_of_ases:
            if ref not in AS_to_prefix:
                continue
            pref = AS_to_prefix[ref][0].split('/')[0] + '/32'
            Reflector = f"{ref}.1000"
            print(f"event announce-prefix {Reflector} {pref} 0", file=file_handles['ff_e1000'])

        for handle in file_handles.values():
            handle.close()

    else:
        file_handle = open(f"{output_file}_1000.cfg", 'w')
        for ref in list_of_ases:
            Reflector = f"{ref}.1000"
            print(f"event announce-prefix {Reflector} {Reflector} 0", file=file_handle)
        file_handle.close()

    with open(GOSI + '_translate.pkl', 'wb') as fw:
        pickle.dump(Translate, fw)


def find_failed_links(geo_str_links, str_links, intra_links, geo_percent, geo_ratio_ex, cluster_majority_country):
    """
    Determine which links should fail based on FAILURE_TYPE and geographic/random rules.

    Parameters:
        geo_str_links: Dict of AS pairs to geographic link lists.
        str_links: List of all AS neighbor links.
        intra_links: List of intra-AS links.
        geo_percent: Dict of AS pairs to geographic failure percentages.
        geo_ratio_ex: Dict of ASes to geographic ratios.
        cluster_majority_country: Dict mapping AS to its country code.

    Returns:
        to_fail: List of links to fail.
    """
    Links_to_fail = []

    if FAILURE_TYPE in [9, 10]:
        for as_as in str_links:
            con, con_ = cluster_majority_country[as_as[0]], cluster_majority_country[as_as[1]]
            if con == TYP or con_ == TYP:
                random.seed(str(as_as) + str(IT))
                if random.uniform(0, 1) <= PERCENT / 100:
                    Links_to_fail.append(as_as)

    if FAILURE_TYPE in [5, 6]:
        for as_as in geo_str_links:
            n = len(geo_str_links[as_as])
            if as_as in geo_percent:
                ratio = 1 - geo_percent[as_as]
            elif as_as[0] in geo_ratio_ex and as_as[1] in geo_ratio_ex:
                ratio = 1 - min(COEFFICIENT * geo_ratio_ex[as_as[0]] * geo_ratio_ex[as_as[1]], 1)
            elif as_as[0] in geo_ratio_ex:
                ratio = 1 - min(COEFFICIENT * geo_ratio_ex[as_as[0]], 1)
            elif as_as[1] in geo_ratio_ex:
                ratio = 1 - min(COEFFICIENT * geo_ratio_ex[as_as[1]], 1)
            else:
                ratio = 0
            m = sum(1 for _ in range(n) if random.Random(str(as_as) + str(IT)).uniform(0, 1) <= ratio)
            Links_to_fail.extend(random.Random(str(as_as) + str(IT)).sample(geo_str_links[as_as], m))

    if FAILURE_TYPE in [1, 2]:
        random.seed(IT)
        Links_to_fail = random.sample(str_links, len(str_links))

    if FAILURE_TYPE in [7, 8]:
        for as_as in geo_str_links:
            random.seed(str(as_as) + str(IT))
            if random.uniform(0, 1) <= PERCENT / 100:
                Links_to_fail.extend(geo_str_links[as_as])

    if FAILURE_TYPE in [1, 2]:
        stop = PERCENT * len(Links_to_fail) // 100
        to_fail = Links_to_fail[:stop]
    else:
        to_fail = Links_to_fail

    return to_fail


def apply_failure(list_of_ases, geo_str_links, str_links, intra_links, not_to_fail,
                  ixp_members, ixp_links, ixp_nodes, output_file, ratio_file,
                  percent_file, router_neighbors, cluster_majority_country):
    """
    Apply failures to network links or routers and generate corresponding event files.

    Parameters:
        list_of_ases: List of AS numbers.
        geo_str_links: Dict of AS pairs to geographic link lists.
        str_links: List of all AS neighbor links.
        intra_links: List of intra-AS links.
        not_to_fail: Links that should not fail.
        ixp_members: List of IXP member ASes.
        ixp_links: List of IXP links.
        ixp_nodes: List of IXP nodes.
        output_file: Base filename for output configuration.
        ratio_file: File containing geographic ratios.
        percent_file: File containing geographic percentages.
        router_neighbors: Dict of routers to their neighbors.
        cluster_majority_country: Dict mapping AS to its country code.
    """
    geo_ratio_ex = []
    geo_percent = []
    group3 = {li[0] for li in str_links}.union({li[1] for li in str_links})
    for li in str_links:
        group3.add(li[0].split('.')[0] + '.1000')
        group3.add(li[1].split('.')[0] + '.1000')

    if FAILURE_TYPE in [5, 6]:
        with open(ratio_file, 'rb') as ff:
            geo_ratio_ex = pickle.load(ff)
        with open(percent_file, 'rb') as ff:
            geo_percent = pickle.load(ff)

    if FAILURE_TYPE in [3, 4]:
        to_fail = router_neighbors
    else:
        to_fail = find_failed_links(geo_str_links, str_links, intra_links, geo_percent, geo_ratio_ex, cluster_majority_country)
        group1, group2 = set(), set()
        for li in to_fail:
            group1.update([li[0], li[1]])
            group2.update(router_neighbors[li[0]], router_neighbors[li[1]])

        group2 -= group1
        group3 -= group2
        group3 -= group1

        Routers_groups = {0: group1, 1: group2, 2: group3}
        with open(AUX_file + '.pkl', 'wb') as ff:
            print(AUX_file)
            pickle.dump(Routers_groups, ff)

    if not APPLY_IXP:
        if PERCENT != 0:
            to_fail_comp, later = failure_time_det(to_fail, str_links)
            write_failure_events(to_fail_comp, output_file, later, ixp_members, not_to_fail, ixp_nodes, ixp_links, 0)
        else:
            with open(output_file + '_e.cfg', 'w') as ff_e:
                print("event rib 999", file=ff_e)
    else:
        if PERCENT != 0:
            to_fail_comp, later = failure_time_det(to_fail, str_links)
            write_failure_events(to_fail_comp, output_file, later, ixp_members, not_to_fail, ixp_nodes, ixp_links, 1)
        else:
            with open(output_file + '_e.cfg', 'w') as ff_b_e:
                print("event rib 999", file=ff_b_e)


def output_filename_det(failure_type, divide, it, typ, pair, percent, core_size, num, du,
                        output_folder, param_3, xm1, xm2, alpha1, alpha2, tt, mrai):
    """
    Generate a standardized output filename based on failure type and experiment parameters.

    Parameters:
        failure_type: Integer representing the failure scenario.
        divide, it, typ, pair, percent, core_size, num, du, param_3, xm1, xm2, alpha1, alpha2, tt: Experiment parameters.
        output_folder: Base folder for output files.
        mrai: Tuple containing MRAI configuration values.

    Returns:
        output_file: Generated filename string.
    """
    # Determine file suffix based on IXP/non-IXP and router grouping
    if param_3 == 0:  # non-IXP
        if divide == 1:
            part = '_k_means_5'
        else:
            part = '_k_means_org' if ONE_ROUTER == 1 else '_k_means'
    else:  # IXP
        pair_rep = '' if pair == 101 else f'_{pair}'
        if divide == 1:
            part = '_k_means_b_5'
        else:
            part = '_k_means_b_org' if ONE_ROUTER == 1 else '_k_means_b'
        part = f"{part}_{pair_rep}_{core_size}"

    base_params = f"{output_folder}{num}_{it}_{du}_{percent}"
    mrai_str = f"{tt}{mrai[0]}{mrai[1]}"

    # Construct filename based on failure type
    if failure_type == 1:
        output_file = f"{base_params}_random{part}_{mrai_str}"
    elif failure_type == 2:
        output_file = f"{base_params}_random_on_{alpha1}_{alpha2}_{xm1}_{xm2}{part}_{mrai_str}"
    elif failure_type == 3:
        output_file = f"{base_params}_cascaded{part}_{mrai_str}"
    elif failure_type == 4:
        output_file = f"{base_params}_cascaded_on_{alpha1}_{alpha2}_{xm1}_{xm2}{part}_{mrai_str}"
    elif failure_type == 5:
        output_file = f"{base_params}_geo_{typ}{part}_{mrai_str}"
    elif failure_type == 6:
        output_file = f"{base_params}_geo_on_{typ}_{alpha1}_{alpha2}_{xm1}_{xm2}{part}_{mrai_str}"
    elif failure_type == 7:
        output_file = f"{base_params}_severing{part}_{mrai_str}"
    elif failure_type == 8:
        output_file = f"{base_params}_severing_on_{alpha1}_{alpha2}_{xm1}_{xm2}{part}_{mrai_str}"
    elif failure_type == 9:
        output_file = f"{base_params}_au_{typ}{part}_{mrai_str}"
    elif failure_type == 10:
        output_file = f"{base_params}_au_on_{typ}_{alpha1}_{alpha2}_{xm1}_{xm2}{part}_{mrai_str}"
    else:
        output_file = ''

    return output_file


def find_ixp(asd):
    """
    Determine IXP members, intra-AS links, links not to fail, and connected AS pairs.

    Parameters:
        asd: Dict mapping AS numbers to their routers.

    Returns:
        intra_links: List of tuples representing internal router links.
        not_to_fail: Set of AS pairs that should not fail.
        ixp_members: Set of ASes participating in the IXP.
        con_ases: Set of connected AS pairs at the IXP.
    """
    ixp_members = find_ixp_members(asd)
    not_to_fail = set()
    intra_links = []
    con_ases = set()

    for AS_number in asd:
        if PAIR == 101 and AS_number in BACKBONE:
            continue

        Reflector = f"{AS_number}.1000"
        for rou in asd[AS_number]:
            internal_destination_router = f"{AS_number}.{rou}"
            intra_links.append((Reflector, internal_destination_router))

        if AS_number in ixp_members:
            for roi_as in ixp_members:
                if roi_as == AS_number:
                    continue
                seed_str = f"{min(AS_number, roi_as)}_{max(AS_number, roi_as)}_{IT}"
                random.seed(seed_str)
                if PAIR == 101 or random.uniform(0, 1) < PAIR / 100:
                    con_ases.update({(AS_number, roi_as), (roi_as, AS_number)})
                else:
                    not_to_fail.update({(AS_number, roi_as), (roi_as, AS_number)})

    return intra_links, not_to_fail, ixp_members, con_ases


def write_ixp(asd, relations, gen_out_sim_in_b, ixp_members, con_ases):
    """
    Generate the BGP configuration for routers including IXP reflectors.

    Parameters:
        asd: Dict mapping AS numbers to their routers.
        relations: Dict of AS-AS relationships ('peer', 'customer', 'provider').
        gen_out_sim_in_b: Output configuration file prefix.
        ixp_members: Set of ASes participating in the IXP.
        con_ases: Set of connected AS pairs at the IXP.
    """
    with open(gen_out_sim_in_b + '.cfg', 'w') as ff_b:
        for AS_number in asd:
            if PAIR == 101 and AS_number in BACKBONE:
                continue

            print(f"router bgp {AS_number}", file=ff_b)
            Reflector = f"{AS_number}.1000"
            print(f"\tbgp router-id {Reflector}", file=ff_b)
            print("\t\tbgp cluster-id", file=ff_b)

            # Configure routers in AS
            for rou in asd[AS_number]:
                internal_destination_router = f"{AS_number}.{rou}"
                print(f"\t\tneighbor {internal_destination_router} route-reflector-client", file=ff_b)
                print(f"\t\tneighbor {internal_destination_router} advertisement-interval {MRAI[1]}", file=ff_b)

            # Configure IXP member connections
            if AS_number in ixp_members:
                for roi_as in ixp_members:
                    if roi_as == AS_number:
                        continue
                    roi = f"{roi_as}.1000"
                    if PAIR == 101 or (AS_number, roi_as) in con_ases:
                        Nei_AS = roi_as
                        rel_type = relations.get((AS_number, Nei_AS), 'peer')
                        if rel_type == 'peer':
                            print(f"\t\tneighbor {roi} remote-as {Nei_AS} peer", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map from-peer in", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map no-provider-peer-redistrib out", file=ff_b)
                            print(f"\t\tneighbor {roi} advertisement-interval {MRAI[0]}", file=ff_b)
                        elif rel_type == 'customer':
                            print(f"\t\tneighbor {roi} remote-as {Nei_AS} cust", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map from-cust in", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map community-strip out", file=ff_b)
                            print(f"\t\tneighbor {roi} advertisement-interval {MRAI[0]}", file=ff_b)
                        elif rel_type == 'provider':
                            print(f"\t\tneighbor {roi} remote-as {Nei_AS} prov", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map from-provider in", file=ff_b)
                            print(f"\t\tneighbor {roi} route-map no-provider-peer-redistrib out", file=ff_b)
                            print(f"\t\tneighbor {roi} advertisement-interval {MRAI[0]}", file=ff_b)
                        else:
                            print("Error in relationship", file=ff_b)

            # Configure router-to-reflector and router neighbors
            for rou in asd[AS_number]:
                source_router = f"{AS_number}.{rou}"
                print(f"\tbgp router-id {source_router}", file=ff_b)
                print("\t\tbgp cluster-id", file=ff_b)
                print(f"\t\tneighbor {Reflector} route-reflector-client", file=ff_b)
                print(f"\t\tneighbor {Reflector} route-map from-ibgp in", file=ff_b)
                print(f"\t\tneighbor {Reflector} route-map ibgp-redistrib out", file=ff_b)
                print(f"\t\tneighbor {Reflector} advertisement-interval {MRAI[1]}", file=ff_b)

                for neighbor_ in asd[AS_number][rou]:
                    destination_router = f"{neighbor_[0]}.{neighbor_[1]}"
                    Nei_AS = neighbor_[0]
                    if PAIR == 101 and Nei_AS in BACKBONE:
                        continue

                    rel_type = relations[(AS_number, Nei_AS)]
                    if rel_type == 'peer':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} peer", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map from-peer in", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map no-provider-peer-redistrib out", file=ff_b)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff_b)
                    elif rel_type == 'customer':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} cust", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map from-cust in", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map community-strip out", file=ff_b)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff_b)
                    elif rel_type == 'provider':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} prov", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map from-provider in", file=ff_b)
                        print(f"\t\tneighbor {destination_router} route-map no-provider-peer-redistrib out", file=ff_b)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff_b)
                    else:
                        print("Error in relationship", file=ff_b)

        # Define standard route-maps at the end
        print('route-map from-ibgp permit', file=ff_b)
        print('route-map ibgp-redistrib permit', file=ff_b)
        print('route-map from-cust permit', file=ff_b)
        print('\t set community 1', file=ff_b)
        print('\t set local-preference 100', file=ff_b)
        print('route-map from-peer permit', file=ff_b)
        print('\t set community 2', file=ff_b)
        print('\t set local-preference 75', file=ff_b)
        print('route-map from-provider permit', file=ff_b)
        print('\t set community 3', file=ff_b)
        print('\t set local-preference 50', file=ff_b)
        print('route-map no-provider-peer-redistrib deny', file=ff_b)
        print('\t match community-list 2:3 any', file=ff_b)
        print('route-map community-strip permit', file=ff_b)
        print('\t set community none', file=ff_b)


def write_main(asd, relations, gen_out_sim_in):
    """
    Generate BGP configuration for all routers without IXP-specific logic.

    Parameters:
        asd: Dict mapping AS numbers to their routers and neighbors.
        relations: Dict mapping AS-AS pairs to their relationship type ('peer', 'customer', 'provider').
        gen_out_sim_in: Output file prefix for the configuration.
    """
    with open(gen_out_sim_in + '.cfg', 'w') as ff:
        for AS_number in asd:
            # Configure the AS reflector
            Reflector = f"{AS_number}.1000"
            print(f"router bgp {AS_number}", file=ff)
            print(f"\tbgp router-id {Reflector}", file=ff)
            print("\t\tbgp cluster-id", file=ff)

            for rou in asd[AS_number]:
                internal_destination_router = f"{AS_number}.{rou}"
                print(f"\t\tneighbor {internal_destination_router} route-reflector-client", file=ff)
                print(f"\t\tneighbor {internal_destination_router} advertisement-interval {MRAI[1]}", file=ff)

            # Configure routers in the AS
            for rou in asd[AS_number]:
                source_router = f"{AS_number}.{rou}"
                print(f"\tbgp router-id {source_router}", file=ff)
                print("\t\tbgp cluster-id", file=ff)
                print(f"\t\tneighbor {Reflector} route-reflector-client", file=ff)
                print(f"\t\tneighbor {Reflector} route-map from-ibgp in", file=ff)
                print(f"\t\tneighbor {Reflector} route-map ibgp-redistrib out", file=ff)
                print(f"\t\tneighbor {Reflector} advertisement-interval {MRAI[1]}", file=ff)

                for neighbor_ in asd[AS_number][rou]:
                    destination_router = f"{neighbor_[0]}.{neighbor_[1]}"
                    Nei_AS = neighbor_[0]
                    rel_type = relations[(AS_number, Nei_AS)]

                    if rel_type == 'peer':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} peer", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map from-peer in", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map no-provider-peer-redistrib out", file=ff)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff)
                    elif rel_type == 'customer':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} cust", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map from-cust in", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map community-strip out", file=ff)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff)
                    elif rel_type == 'provider':
                        print(f"\t\tneighbor {destination_router} remote-as {Nei_AS} prov", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map from-provider in", file=ff)
                        print(f"\t\tneighbor {destination_router} route-map no-provider-peer-redistrib out", file=ff)
                        print(f"\t\tneighbor {destination_router} advertisement-interval {MRAI[0]}", file=ff)
                    else:
                        print("Error in relationship", file=ff)

        # Define standard route-maps
        print('route-map from-ibgp permit', file=ff)
        print('route-map ibgp-redistrib permit', file=ff)
        print('route-map from-cust permit', file=ff)
        print('\t set community 1', file=ff)
        print('\t set local-preference 100', file=ff)
        print('route-map from-peer permit', file=ff)
        print('\t set community 2', file=ff)
        print('\t set local-preference 75', file=ff)
        print('route-map from-provider permit', file=ff)
        print('\t set community 3', file=ff)
        print('\t set local-preference 50', file=ff)
        print('route-map no-provider-peer-redistrib deny', file=ff)
        print('\t match community-list 2:3 any', file=ff)
        print('route-map community-strip permit', file=ff)
        print('\t set community none', file=ff)


def map_links_to_routers(list_of_ases, router_clusters_c, link_ids, router2country, n_clusters):
    """
    Maps AS links to routers using k-means clustering and records majority countries per cluster.

    Parameters:
        list_of_ases: List of AS numbers.
        router_clusters_c: Dict mapping AS to router coordinates (numpy arrays).
        link_ids: Dict mapping AS to link information.
        router2country: Dict mapping AS to router country codes.
        n_clusters: Desired number of clusters for k-means.

    Returns:
        link_routers_map: Dict mapping links to router indices.
        cluster_majority_country: Dict mapping AS.cluster to majority country.
    """
    link_routers_map = {}       # (AS#, AS#): (Router#, Router#)
    Routers_geo_Map = {}        # AS#: cluster centers
    km_seed = 110
    cluster_majority_country = {}

    for sa in list_of_ases:
        X = router_clusters_c[sa]
        Y = link_ids[sa]

        # Determine number of clusters
        n_k = min(n_clusters, X.shape[0])
        k_means = KMeans(init='k-means++', n_clusters=n_k, n_init=10, random_state=km_seed)
        k_means.fit(X)
        Routers_geo_Map[sa] = k_means.cluster_centers_

        cluster_labels = k_means.labels_

        # Compute majority country for each cluster if TT == 2
        if TT == 2:
            cluster_countries = {i: [] for i in range(k_means.n_clusters)}
            for idx, label in enumerate(cluster_labels):
                cluster_countries[label].append(router2country[sa][idx])

            for cluster, countries in cluster_countries.items():
                if countries:
                    majority_country, _ = Counter(countries).most_common(1)[0]
                    cluster_majority_country[f"{sa}.{cluster}"] = majority_country
                else:
                    cluster_majority_country[f"{sa}.{cluster}"] = "Unknown"

        # Map links to routers based on cluster labels
        for ind in range(len(Y)):
            link = Y[ind]
            if link in link_routers_map:
                if link[2] == sa:
                    sou = link_routers_map[link][0]
                    link_routers_map[link] = (sou, cluster_labels[ind])
                else:
                    des = link_routers_map[link][1]
                    link_routers_map[link] = (cluster_labels[ind], des)
            else:
                if link[1] == sa:
                    link_routers_map[link] = (cluster_labels[ind], 1000)
                elif link[2] == sa:
                    link_routers_map[link] = (1000, cluster_labels[ind])
                else:
                    print("error")

    # Save affected clusters for AU/Geo failures
    affected = []
    if TT == 2 and FAILURE_TYPE in [9, 10]:
        for cluster_id, country in cluster_majority_country.items():
            if country == TYP:
                affected.append(cluster_id)
        affected.append(len(cluster_majority_country))
        with open(AUX_file + '_country.pkl', 'wb') as f:
            pickle.dump(affected, f)

    return link_routers_map, cluster_majority_country


def neighbor_det(list_of_ases, link_ids, router_clusters_c, router2country):
    """
    Determines neighbor relationships, router links, and geographic link mappings.

    Returns:
        asd: dict mapping AS -> router -> list of neighbor routers
        str_links: list of (source_router, dest_router)
        geo_str_links: dict mapping (AS1, AS2) -> list of (source_router, dest_router)
        ixp_links: list of links involving backbone ASes
        ixp_nodes: set of backbone AS nodes
        router_neighbors: dict mapping router -> set of neighbor routers
        cluster_majority_country: dict mapping AS.cluster -> majority country
    """
    link_routers_map = {}
    cluster_majority_country = {}

    # Map links to routers
    if ONE_ROUTER == 0:
        link_routers_map, cluster_majority_country = map_links_to_routers(
            list_of_ases, router_clusters_c, link_ids, router2country, n_clusters=10
        )
    else:
        for sa in list_of_ases:
            for ind, link in enumerate(link_ids[sa]):
                if link in link_routers_map:
                    if link[2] == sa:
                        sou = link_routers_map[link][0]
                        link_routers_map[link] = (sou, ind)
                    else:
                        des = link_routers_map[link][1]
                        link_routers_map[link] = (ind, des)
                else:
                    if link[1] == sa:
                        link_routers_map[link] = (ind, 1000)
                    elif link[2] == sa:
                        link_routers_map[link] = (1000, ind)
                    else:
                        print("Error")

    # Initialize structures
    asd = {sa: {} for sa in list_of_ases}
    str_links = []
    geo_str_links = {}
    router_neighbors = {f"{i}.1000": set() for i in list_of_ases}
    ixp_links = []
    ixp_nodes = set()
    keep_track = set()

    for link in link_routers_map:
        S, D = link[1], link[2]
        S_R, D_R = link_routers_map[link]

        # Skip duplicates
        if (S, D, S_R, D_R) in keep_track:
            continue
        keep_track.add((S, D, S_R, D_R))

        s_r_id = f"{S}.{S_R}"
        d_r_id = f"{D}.{D_R}"
        str_links.append((s_r_id, d_r_id))

        # Update router neighbors
        for src, dst, src_base, dst_base in [(s_r_id, d_r_id, S, D), (d_r_id, s_r_id, D, S)]:
            if src not in router_neighbors:
                router_neighbors[src] = {dst}
            else:
                router_neighbors[src].add(dst)
            router_neighbors[src].add(f"{src_base}.1000")
            router_neighbors[f"{src_base}.1000"].add(src)

        # Geo link mapping
        SD_ = (S, D) if S < D else (D, S)
        geo_str_links.setdefault(SD_, []).append((s_r_id, d_r_id))

        # IXP tracking
        if S in BACKBONE or D in BACKBONE:
            ixp_links.append((S, D))
            ixp_nodes.update([S, D])

        # AS router neighbor mapping
        for src, src_r, dst, dst_r in [(S, S_R, D, D_R), (D, D_R, S, S_R)]:
            if src_r in asd[src]:
                asd[src][src_r].append((dst, dst_r))
            else:
                asd[src][src_r] = [(dst, dst_r)]

    print('number of nodes', len(list_of_ases))
    print('number of all links', len(str_links))
    return asd, str_links, geo_str_links, ixp_links, ixp_nodes, router_neighbors, cluster_majority_country


def load_topology(input_file):
    """
    Loads topology from XML and extracts ASes, links, router coordinates, and relationships.

    Returns:
        list_of_ases: list of all AS IDs
        link_ids: dict mapping AS -> list of (link_id, source_AS, dest_AS)
        router_clusters_c: dict mapping AS -> numpy array of router coordinates
        relations: dict mapping (AS1, AS2) -> relationship ('peer', 'customer', 'provider')
        router2country: dict mapping AS -> list of countries for routers (TT=2 only)
    """
    tree = ET.parse(input_file)
    root = tree.getroot()

    list_of_ases = []
    list_of_ases_b = []

    # Collect AS IDs
    for node in root.findall('node'):
        AS_id = int(node.attrib['id'])
        list_of_ases.append(AS_id)
        if AS_id not in BACKBONE:
            list_of_ases_b.append(AS_id)

    List_of_Links = []
    relations = {}
    link_id = 0
    Mored = []
    location = {}
    router_clusters_c = {}
    router2country = {}
    link_ids = {}

    # Process links
    for link in root.findall('link'):
        link_id += 1
        S = int(link.find('from').text)
        D = int(link.find('to').text)
        List_of_Links.append((S, D))

        Rel = link.findall('property')[0].text
        if (S, D, Rel) not in Mored:
            Mored.append((S, D, Rel))

        if TT != 2:
            Latitude = float(link.findall('property')[1].text)
            Longitude = float(link.findall('property')[2].text)

            for AS, coords in [(S, (Latitude, Longitude)), (D, (Latitude, Longitude))]:
                if AS not in router_clusters_c:
                    router_clusters_c[AS] = np.array([coords])
                    link_ids[AS] = [(link_id, S, D)]
                else:
                    router_clusters_c[AS] = np.append(router_clusters_c[AS], [coords], axis=0)
                    link_ids[AS].append((link_id, S, D))
        else:  # TT == 2
            Lat, Lon = float(link.findall('property')[3].text), float(link.findall('property')[4].text)
            Lat_, Lon_ = float(link.findall('property')[5].text), float(link.findall('property')[6].text)
            con, con_ = link.findall('property')[7].text, link.findall('property')[8].text

            for AS, coords, country in [(S, (Lat, Lon), con), (D, (Lat_, Lon_), con_)]:
                if AS not in router_clusters_c:
                    router_clusters_c[AS] = np.array([coords])
                    link_ids[AS] = [(link_id, S, D)]
                    router2country[AS] = [country]
                else:
                    router_clusters_c[AS] = np.append(router_clusters_c[AS], [coords], axis=0)
                    link_ids[AS].append((link_id, S, D))
                    router2country[AS].append(country)

        # Map relationships
        relations[(S, D)] = Rel
        if Rel == 'peer':
            relations[(D, S)] = 'peer'
        elif Rel == 'customer':
            relations[(D, S)] = 'provider'

    return list_of_ases, link_ids, router_clusters_c, relations, router2country


def initialization(gen_in):
    list_of_ases, link_ids, router_clusters_c, relations, router2country = load_topology(gen_in)
    asd, str_links, geo_str_links, ixp_links, ixp_nodes, router_neighbors, cluster_majority_country = neighbor_det(list_of_ases, link_ids, router_clusters_c, router2country)
    return list_of_ases, relations, asd, str_links, geo_str_links, ixp_links, ixp_nodes, router_neighbors, cluster_majority_country


def process(gen_in, ratio_file, percent_file, gen_out_sim_in):
    list_of_ases, relations, asd, str_links, geo_str_links, ixp_links, ixp_nodes, router_neighbors, cluster_majority_country = initialization(gen_in)

    all_routers = {router for link in str_links for router in link}

    if WRITE_MAIN_TOPOLOGY:
        write_main(asd, relations, gen_out_sim_in)
        write_announcements(all_routers, list_of_ases, GOSI, ixp=0)
        return

    intra_links, not_to_fail, ixp_members, con_ases = find_ixp(asd)

    if WRITE_IXP_TOPOLOGY:
        write_ixp(asd, relations, gen_out_sim_in, ixp_members, con_ases)
        write_announcements(all_routers, list_of_ases, GOSI, ixp=1)
        return

    apply_failure(
        list_of_ases, geo_str_links, str_links, intra_links, not_to_fail,
        ixp_members, ixp_links, ixp_nodes, OF, ratio_file, percent_file,
        router_neighbors, cluster_majority_country
    )


def generate_configs(failure_type, divide, it, typ, pair, percent, core_size, num, du,
                     pfx2as, gen_in, ratio_file, percent_file, files_folder, output_folder,
                     param_1, param_2, param_3, xm1, xm2, alpha1, alpha2,
                     output_file_e, gen_out_sim_in, tt, mrai):
    global FAILURE_TYPE, MRAI, DIVIDE, BACKBONE, IT, TYP, PAIR, PERCENT, CORE_SIZE, NUM, DU
    global PFX2AS, WRITE_MAIN_TOPOLOGY, WRITE_IXP_TOPOLOGY, APPLY_IXP, OUTPUT_FOLDER, FILES_FOLDER
    global XM1, XM2, ALPHA1, ALPHA2, GOSI, OF, AUX_file, TT

    AUX_file = output_file_e or None
    FAILURE_TYPE = failure_type
    MRAI = mrai
    DIVIDE = divide
    IT = it
    TYP = typ
    PAIR = pair
    PERCENT = per_det(percent)
    CORE_SIZE = core_size
    NUM = num
    TT = tt
    DU = du
    WRITE_MAIN_TOPOLOGY = param_1
    WRITE_IXP_TOPOLOGY = param_2
    APPLY_IXP = param_3
    PFX2AS = pfx2as
    BACKBONE = core_det()
    OUTPUT_FOLDER = output_folder
    FILES_FOLDER = files_folder
    ALPHA1 = alpha1
    ALPHA2 = alpha2
    XM1 = xm1
    XM2 = xm2
    OF = output_file_e
    GOSI = gen_out_sim_in

    return process(gen_in, ratio_file, percent_file, GOSI)


def main():
    # ======================== Datasets ========================
    full_topo = 'datasets/full_full_geo_rel.txt'
    pfx2as = "datasets/routeviews-rv2-20220127-1200.pfx2as"
    files_folder = 'files/'
    gen_in_folder = "xml/"
    sim_out_folder = "configs/"

    # ======================== Config Parameters ========================
    param_1, param_2, param_3 = 0, 0, 0  # main topology, IXP topology, events
    num = 22
    tt = 1  # 0: Degree, 1: Hierarchical, 2: ITDK
    mrai = (30, 5)
    divide = 0
    pair = 101
    core_size = 15
    it = 1
    typ = 'x'
    percent = 1
    du = 100
    failure_type = 2
    xm1, xm2 = 10, 1
    alpha1, alpha2 = 1.5, 3

    # ======================== Generate Topology Input ========================
    gen_in = ''
    if param_1 == 1 or param_2 == 1:
        gen_in = f"{gen_in_folder}{num}_geo_rel"
        if tt == 0:
            gen_in += '_3.xml'
        elif tt == 1:
            gen_in += '_h.xml'
        else:
            gen_in += '_itdk.xml'
        if not exists(gen_in):
            gen_xml(num, tt, full_topo, gen_in)

    # ======================== Generate Configs ========================
    if param_1 == 1:
        gen_out_sim_in = f"{sim_out_folder}{num}_{tt}_{mrai[0]}_{mrai[1]}_k_means"
        generate_configs(
            failure_type=None, divide=divide, it=None, typ=None, pair=None, percent=None,
            core_size=None, num=num, du=None, pfx2as=pfx2as, gen_in=gen_in,
            ratio_file=None, percent_file=None, files_folder=files_folder,
            output_folder=sim_out_folder, param_1=1, param_2=0, param_3=None,
            xm1=None, xm2=None, alpha1=None, alpha2=None, output_file_e=None,
            gen_out_sim_in=gen_out_sim_in, tt=tt, mrai=mrai
        )
    elif param_2 == 1:
        pairri = '' if pair == 101 else f"_{pair}"
        gen_out_sim_in = f"{sim_out_folder}IXP{pairri}_{num}_{tt}_{mrai[0]}_{mrai[1]}_{core_size}_k_means_b"
        generate_configs(
            failure_type=None, divide=divide, it=None, typ=None, pair=pair, percent=None,
            core_size=core_size, num=num, du=None, pfx2as=pfx2as, gen_in=gen_in,
            ratio_file=None, percent_file=None, files_folder=files_folder,
            output_folder=sim_out_folder, param_1=0, param_2=1, param_3=None,
            xm1=None, xm2=None, alpha1=None, alpha2=None, output_file_e=None,
            gen_out_sim_in=gen_out_sim_in, tt=tt, mrai=mrai
        )
    else:
        # ======================== Regular or IXP Event Simulation ========================
        pairri = '' if pair == 101 else f"_{pair}"
        ratio_file = f"{files_folder}Ratio_ex_{typ}.pkl"
        percent_file = f"{files_folder}List_{typ}.pkl"

        gen_in = f"{gen_in_folder}{num}_geo_rel"
        gen_in += '_h.xml' if tt == 1 else '_3.xml' if tt == 0 else '_itdk.xml'
        if not exists(gen_in):
            gen_xml(num, tt, full_topo, gen_in)

        gen_out_sim_in = (f"{sim_out_folder}{num}_{tt}_{mrai[0]}_{mrai[1]}_k_means"
                          if param_3 == 0 else
                          f"{sim_out_folder}IXP{pairri}_{num}_{tt}_{mrai[0]}_{mrai[1]}_{core_size}_k_means_b")

        gen_out_sim_in_e = output_filename_det(
            failure_type, divide, it, typ, pair, percent, core_size, num, du,
            output_folder=sim_out_folder, param_3=param_3, xm1=xm1, xm2=xm2,
            alpha1=alpha1, alpha2=alpha2, tt=tt, mrai=mrai
        )

        generate_configs(
            failure_type, divide, it, typ, pair, percent, core_size, num, du,
            pfx2as=None, gen_in=gen_in, ratio_file=ratio_file, percent_file=percent_file,
            files_folder=files_folder, output_folder=sim_out_folder,
            param_1=param_1, param_2=param_2, param_3=param_3,
            xm1=xm1, xm2=xm2, alpha1=alpha1, alpha2=alpha2,
            output_file_e=gen_out_sim_in_e, gen_out_sim_in=gen_out_sim_in,
            tt=tt, mrai=mrai
        )


if __name__ == "__main__":
    main()

