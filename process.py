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


import numpy as np
import sys
import pickle
import math
import matplotlib.pyplot as plt
from os.path import exists
from collections import defaultdict


GROUP1 = []
GROUP2 = []
GROUP3 = []
COUNTRY = []
PREFIX = []
PER_ROUTER = 1
TRANSLATE = {}


# return Count
def time(filename):
    t1 = 801
    f = open(filename)
    counter = 0
    Count = {}
    for line in f:
        if "down" in line:
            break
    for line in f:
        if "COMM:" in line or "W" in line:
            line = line.strip().split('|')
            timestamp = float(line[0])
            if timestamp <= t1:
                counter += 1
            else:
                Count[t1] = counter
                t1 += 1
                counter = 0
    return Count


def fill_NH(filename):
    Table_NH = {}
    pre_routers = {}
    f = open(filename)
    line = f.readline()
    while 1:
        line = f.readline()
        if "FINISH" in line:
            break
        # print(line)
        # Router: 3257.0. Prefixes length: 15
        if "Router: " in line:
            line_ = line.strip().split(' ')
            router = line_[1][:-1]
            Length = int(line_[4])
            for i in range(0, Length):
                linee = f.readline().strip().split('|')
                prefix = linee[2]
                NH = linee[3].split('/')[1][3:]
                # print(router, prefix, NH)
                Table_NH[(router, prefix)] = NH
                if (NH, prefix) in pre_routers:
                    pre_routers[(NH, prefix)].add(router)
                else:
                    pre_routers[(NH, prefix)] = {router}

    return Table_NH, pre_routers


def find_descendants(pre_routers, router):
    descendants = []

    # Base case: If the node has no children, return an empty list
    if router not in pre_routers:
        return descendants

    # Recursively find descendants for each child
    for child in pre_routers[router]:
        descendants.append(child)
        descendants.extend(find_descendants(pre_routers, child))

    return descendants


def submit(source, prefix, v, v1, v2, v3, vaa, vau, vua, vuu, duration):
    duration = round(duration, 2)
    if (source, prefix) in v:
        v[(source, prefix)] += duration
    else:
        v[(source, prefix)] = duration
    if source in GROUP1:
        if (source, prefix) in v1:
            v1[(source, prefix)] += duration
        else:
            v1[(source, prefix)] = duration
    if source in GROUP2:
        if (source, prefix) in v2:
            v2[(source, prefix)] += duration
        else:
            v2[(source, prefix)] = duration
    if source in GROUP3:
        if (source, prefix) in v3:
            v3[(source, prefix)] += duration
        else:
            v3[(source, prefix)] = duration

    if source in COUNTRY and TRANSLATE[prefix] in PREFIX:
        if (source, prefix) in vaa:
            vaa[(source, prefix)] += duration
        else:
            vaa[(source, prefix)] = duration

    if source in COUNTRY and TRANSLATE[prefix] not in PREFIX:
        if (source, prefix) in vau:
            vau[(source, prefix)] += duration
        else:
            vau[(source, prefix)] = duration

    if source not in COUNTRY and TRANSLATE[prefix] in PREFIX:
        if (source, prefix) in vua:
            vua[(source, prefix)] += duration
        else:
            vua[(source, prefix)] = duration

    if source not in COUNTRY and TRANSLATE[prefix] not in PREFIX:
        if (source, prefix) in vuu:
            vuu[(source, prefix)] += duration
        else:
            vuu[(source, prefix)] = duration

    return v, v1, v2, v3, vaa, vau, vua, vuu


def disconnectivitiy(filename):
    f = open(filename + '.txt')
    Reachability = {}
    V = {}
    V1 = {}
    V2 = {}
    V3 = {}
    Vaa = {}
    Vau = {}
    Vua = {}
    Vuu = {}
    Failures = set()
    Disconnected = set()
    Next_Hop, pre_routers = fill_NH(filename + '_b.txt')
    Full = len(Next_Hop)
    Dis_start = {}
    for i in range(1000-200, 1000, 50):
        Reachability[i] = Full
    for line in f:
        if "Announcing" in line.strip():
            break
    for line in f:
        if line.strip() == '-----======$$$$$$$$ FINISH $$$$$$$$$=======------':
            break
        elif "Announcing" in line:
            continue
        elif "link" in line:
            if 'down' in line:  # 1000.00 link 3356.6(3356) - 12956.2(12956) down
                r1 = line.strip().split(' ')[2]
                r2 = line.strip().split(' ')[4]
                # print(line)
                Failures.add((r1, r2))
            continue
        elif "W" in line:
            line = line.strip().split('|')
            timestamp = float(line[0])
            if timestamp < 1000:
                continue
            Reachability[math.floor(timestamp)] = Full - len(Disconnected)
            source = line[1]
            source_as = int(line[1].split('.')[0])
            prefix = line[2].split(' ')[0]
            if (source, prefix) in Next_Hop:
                NH_previous = Next_Hop[(source, prefix)]
                Next_Hop.pop((source, prefix))
                pre_routers[NH_previous, prefix].remove(source)
                Disconnected.add((source, prefix))  # it is disconnected
                Dis_start[(source, prefix)] = timestamp
                descendants = find_descendants(pre_routers, source)

                for each_router in descendants:
                    Disconnected.add((each_router, prefix))  # all the descendants are disconnected
                    Dis_start[(each_router, prefix)] = timestamp

        elif "COMM:" in line:  # 0.00|3356.1000|4.0.0.0/9|()/NH:3356.1000/COMM:[]|LOCL A
            line = line.strip().split('|')
            # print(line)
            timestamp = float(line[0])
            if timestamp < 1000:
                continue
            Reachability[math.floor(timestamp)] = Full - len(Disconnected)
            source = line[1]
            source_as = int(line[1].split('.')[0])
            prefix = line[2]
            NH = line[3].split('/')[1][3:]

            if (source, prefix) not in Next_Hop:  # if source is not connected at all
                Next_Hop[(source, prefix)] = NH
                if (NH, prefix) in pre_routers:
                    pre_routers[(NH, prefix)].add(source)
                else:
                    pre_routers[(NH, prefix)] = {source}
                if (NH, prefix) not in Disconnected:  # If now it is connected
                    Disconnected.remove((source, prefix))
                    V, V1, V2, V3, Vaa, Vau, Vua, Vuu = submit(source, prefix, V, V1, V2, V3, Vaa, Vau, Vua, Vuu, timestamp - Dis_start[(source, prefix)])
                    descendants = find_descendants(pre_routers, source)
                    for each_router in descendants:
                        Disconnected.remove((each_router, prefix))  # all the descendants are disconnected
                        V, V1, V2, V3, Vaa, Vau, Vua, Vuu = submit(each_router, prefix, V, V1, V2, V3, Vaa, Vau, Vua, Vuu, timestamp - Dis_start[(source, prefix)])
            else:
                NH_previous = Next_Hop[(source, prefix)]
                if NH != NH_previous:
                    Next_Hop[(source, prefix)] = NH
                    if (NH, prefix) in pre_routers:
                        pre_routers[(NH, prefix)].add(source)
                    else:
                        pre_routers[(NH, prefix)] = {source}
                    # print(pre_routers[(NH, prefix)])
                    pre_routers[NH_previous, prefix].remove(source)
                    if (source, prefix) not in Disconnected and (NH, prefix) in Disconnected:  # If connected before and disconnected now
                        Disconnected.add((source, prefix))  # it is disconnected
                        Dis_start[(source, prefix)] = timestamp
                        descendants = find_descendants(pre_routers, source)
                        for each_router in descendants:
                            Disconnected.add((each_router, prefix))  # all the descendants are disconnected
                            Dis_start[(each_router, prefix)] = timestamp
                    if (source, prefix) in Disconnected and (NH, prefix) not in Disconnected:  # If disconnected before and connected now
                        Disconnected.remove((source, prefix))
                        V, V1, V2, V3, Vaa, Vau, Vua, Vuu = submit(source, prefix, V, V1, V2, V3, Vaa, Vau, Vua, Vuu, timestamp - Dis_start[(source, prefix)])
                        descendants = find_descendants(pre_routers, source)
                        for each_router in descendants:
                            Disconnected.remove((each_router, prefix))  # all the descendants are disconnected
                            V, V1, V2, V3, Vaa, Vau, Vua, Vuu = submit(each_router, prefix, V, V1, V2, V3, Vaa, Vau, Vua, Vuu, timestamp - Dis_start[(source, prefix)])

    U = {}
    Uaa = {}
    Uau = {}
    Uua = {}
    Uuu = {}
    for i in Dis_start:
        k = round(timestamp - Dis_start[i], 2)
        U[i] = k
        if i[0] in COUNTRY and TRANSLATE[i[1]] in PREFIX:
            Uaa[i] = k
        if i[0] in COUNTRY and TRANSLATE[i[1]] not in PREFIX:
            Uau[i] = k
        if i[0] not in COUNTRY and TRANSLATE[i[1]] in PREFIX:
            Uua[i] = k
        if i[0] not in COUNTRY and TRANSLATE[i[1]] not in PREFIX:
            Uuu[i] = k
    Rest_time = list(Reachability.keys())[-1]
    Rest = Reachability[Rest_time]
    for i in range(Rest_time, Rest_time+200, 50):
        Reachability[i] = Rest
    # print(Reachability)
    return V, V1, V2, V3, Vaa, Vau, Vua, Vuu, Reachability, Full, U, Uaa, Uau, Uua, Uuu, len(Failures)


def disconnectivitiy_before(filename):
    f = open(filename + '.txt')
    Reachability = {}
    V = {}
    Connected = set()
    Next_Hop = {}
    pre_routers = {}
    Connection = {}
    Con = {}
    for line in f:
        if "Announcing" in line.strip():
            break
    for line in f:
        if line.strip() == '-----======$$$$$$$$ FINISH $$$$$$$$$=======------':
            break
        elif "Announcing" in line:
            continue
        elif "link" in line:
            continue
        elif "W" in line:
            line = line.strip().split('|')
            timestamp = float(line[0])
            if timestamp >= 1000:
                continue
            Reachability[round(timestamp, 2)] = len(Connected)
            source = line[1]
            source_as = int(line[1].split('.')[0])
            prefix = line[2].split(' ')[0]
            if (source, prefix) in Next_Hop:
                NH_previous = Next_Hop[(source, prefix)]
                Next_Hop.pop((source, prefix))
                pre_routers[NH_previous, prefix].remove(source)
                Connected.remove((source, prefix))  # it is disconnected
                descendants = find_descendants(pre_routers, source)

                for each_router in descendants:
                    Connected.remove((each_router, prefix))  # all the descendants are disconnected

        elif "COMM:" in line:  # 0.00|3356.1000|4.0.0.0/9|()/NH:3356.1000/COMM:[]|LOCL A
            line = line.strip().split('|')
            # print(line)
            timestamp = float(line[0])
            if timestamp >= 1000:
                continue
            Reachability[round(timestamp, 2)] = len(Connected)
            # print(round(timestamp, 2), len(Connected))
            source = line[1]
            source_as = int(line[1].split('.')[0])
            prefix = line[2]
            NH = line[3].split('/')[1][3:]
            Con[(source, prefix)] = round(timestamp, 2)
            if (source, prefix) not in Next_Hop:  # if source is not connected at all
                Next_Hop[(source, prefix)] = NH
                if (NH, prefix) in pre_routers:
                    pre_routers[(NH, prefix)].add(source)
                else:
                    pre_routers[(NH, prefix)] = {source}

                if source == NH or (NH, prefix) in Connected: # If now it is connected
                    Connected.add((source, prefix))
                    Connection[(source, prefix)] = round(timestamp, 2)
                    # print(timestamp, (source,prefix))
                    descendants = find_descendants(pre_routers, source)
                    for each_router in descendants:
                        Connected.add((each_router, prefix))  # all the descendants are connected now
                        Connection[(each_router, prefix)] = round(timestamp, 2)
            else:  # If the source has the prefix in its table
                NH_previous = Next_Hop[(source, prefix)]
                if NH != NH_previous: # If the new next hop is different
                    Next_Hop[(source, prefix)] = NH
                    if (NH, prefix) in pre_routers:
                        pre_routers[(NH, prefix)].add(source)
                    else:
                        pre_routers[(NH, prefix)] = {source}
                    # print(pre_routers[(NH, prefix)])
                    pre_routers[NH_previous, prefix].remove(source)
                    if (source, prefix) in Connected and (NH, prefix) not in Connected:  # If connected before and disconnected now
                        Connected.remove((source, prefix))  # it is disconnected
                        descendants = find_descendants(pre_routers, source)
                        for each_router in descendants:
                            Connected.remove((each_router, prefix))  # all the descendants are disconnected
                    if (source, prefix) not in Connected and (NH, prefix) in Connected:  # If disconnected before and connected now
                        Connected.add((source, prefix))
                        Connection[(source, prefix)] = round(timestamp, 2)
                        descendants = find_descendants(pre_routers, source)
                        for each_router in descendants:
                            Connected.add((each_router, prefix))  # all the descendants are disconnected
                            Connection[(each_router, prefix)] = round(timestamp, 2)
    Reachability_ = {}
    for t in sorted(set(Con.values())):
        count = sum(1 for prefix_time in Con.values() if prefix_time <= t)
        Reachability_[t] = count
    Reachability__ = {}
    for t in sorted(set(Connection.values())):
        count = sum(1 for prefix_time in Connection.values() if prefix_time <= t)
        Reachability__[t] = count

    return Reachability, Reachability_, Reachability__


def number_of_messages(filename):
    f = open(filename)
    numb = 0
    for line in f:
        if "all number is" in line.strip():
            numb = int(line.strip().split(' ')[3])
    # print(numb)

    f = open(filename)
    per_r = {}
    Na = {}
    Nu = {}
    for line in f:
        if 'number' in line:
            continue
        else:
            r1, r2, r3 = line.strip().split(' ')
            if r1 in COUNTRY:
                if r1 in Na:
                    Na[r1] += int(r3)
                else:
                    Na[r1] = int(r3)
            else:
                if r1 in Na:
                    Nu[r1] += int(r3)
                else:
                    Nu[r1] = int(r3)
            if r2 in COUNTRY:
                if r2 in Na:
                    Na[r2] += int(r3)
                else:
                    Na[r2] = int(r3)
            else:
                if r2 in Na:
                    Nu[r2] += int(r3)
                else:
                    Nu[r2] = int(r3)
            if r1 in per_r:
                per_r[r1] += int(r3)
            else:
                per_r[r1] = int(r3)
            if r2 in per_r:
                per_r[r2] += int(r3)
            else:
                per_r[r2] = int(r3)

    return numb, list(per_r.values()), Na, Nu


def con_time(filename):
    f = open(filename)
    Start = {}
    End = {}
    Dict = {}
    Con_time = {}
    time = -1
    tt = -1
    for line in f:
        if "Announcing" in line.strip():  # 0.00 47869.0 Announcing prefix 31.171.128.0/22
            line_ = line.strip().split(' ')
            time = float(line_[0])
            prefix = line_[-1]
            dest = line_[1].split('.')[0]
            Dict[prefix] = dest
        elif "link" in line.strip():
            break
        elif line.strip() == '-----======$$$$$$$$ FINISH $$$$$$$$$=======------':
            tt = time - 1000

    for line in f:
        if line.strip() == '-----======$$$$$$$$ FINISH $$$$$$$$$=======------':
            # print("yes")
            tt = time - 1000
            break
        elif "link" in line:
            continue
        elif "W" in line:
            line = line.strip().split('|')
            time = float(line[0])
            source = int(line[1].split('.')[0])
            prefix = line[2].split(' ')[0]
            destination = Dict[prefix]
            if prefix in Start:
                End[prefix] = time
            else:
                Start[prefix] = max(time, 1000)
        else:
            line = line.strip().split('|')
            time = float(line[0])
            prefix = line[2]
            if prefix in Start:
                End[prefix] = time
            else:
                Start[prefix] = max(time, 1000)
    backbone = [7018, 3356, 3491, 3320, 3257, 6830, 2914, 5511, 1239, 6453, 6762, 1299, 12956, 701, 6461]
    for prefix in Dict:
        # if Dict[prefix] in backbone:
        #     continue
        if prefix in Start and prefix in End:
            Con_time[prefix] = round(End[prefix] - Start[prefix], 2)
        else:
            Con_time[prefix] = 0
    # print("tt", tt)
    return list(Con_time.values()), tt


def convergence_time_before(filename):
    f = open(filename)
    Start = {}
    End = {}
    Dict = {}
    Con_time = {}
    for line in f:
        if "Announcing" in line.strip():  # 0.00 47869.0 Announcing prefix 31.171.128.0/22
            line_ = line.strip().split(' ')
            prefix = line_[-1]
            dest = line_[1].split('.')[0]
            Dict[prefix] = dest
        elif "link" in line.strip():
            break
        elif "W" in line:
            line = line.strip().split('|')
            timestamp = float(line[0])
            prefix = line[2].split(' ')[0]
            if prefix in Start:
                End[prefix] = timestamp
            else:
                Start[prefix] = timestamp
        elif "COMM" in line:
            line = line.strip().split('|')
            timestamp = float(line[0])
            prefix = line[2]
            if prefix in Start:
                End[prefix] = timestamp
            else:
                Start[prefix] = timestamp

    for prefix in Dict:
        # if Dict[prefix] in backbone:
        #     continue
        if prefix in Start and prefix in End:
            Con_time[prefix] = round(End[prefix] - Start[prefix], 2)
        else:
            Con_time[prefix] = 0
    # print("tt", tt)
    return list(Con_time.values())


def post_process(input_file, output_file, aux_file, main_file):
    global GROUP1, GROUP2, GROUP3, COUNTRY, PREFIX, PER_ROUTER, TRANSLATE
    with open(main_file + '_translate.pkl', 'rb') as f:
        translate_n = pickle.load(f)
    TRANSLATE = defaultdict(int)
    TRANSLATE.update(translate_n)
    with open(aux_file + '.pkl', 'rb') as f:
        Routers_groups = pickle.load(f)
    if exists(aux_file + '_country.pkl'):
        with open(aux_file + '_country.pkl', 'rb') as f:
            COUNTRY = pickle.load(f)
    else:
        COUNTRY = [0]

    PREFIX = COUNTRY.copy()

    A_num = len(COUNTRY)-1
    U_num = COUNTRY[-1] - A_num
    GROUP1 = Routers_groups[0]
    GROUP2 = Routers_groups[1]
    GROUP3 = Routers_groups[2]

    All = dict()
    All[0], number_vec, Na, Nu = number_of_messages(input_file + '_a.txt')

    V, V1, V2, V3, Vaa, Vau, Vua, Vuu, Reachability, Full, U, Uaa, Uau, Uua, Uuu, ll = disconnectivitiy(input_file)
    print(sum(V.values()))
    All[1] = list(V.values())
    All[2] = list(V1.values())
    All[3] = list(V2.values())
    All[4] = list(V3.values())

    All[5], All[6] = con_time(input_file + '.txt')
    All[7] = ll

    All[15] = Reachability
    All[16] = Full
    All[17] = time(input_file + '.txt')
    All[18] = [len(GROUP1), len(GROUP2), len(GROUP3)]
    All[23] = list(Vaa.values())
    All[24] = list(Vau.values())
    All[25] = list(Vua.values())
    All[26] = list(Vuu.values())

    All[27] = list(U.values())

    All[28] = list(Uaa.values())
    All[29] = list(Uau.values())
    All[30] = list(Uua.values())
    All[31] = list(Uuu.values())

    All[32] = [A_num, U_num]
    All[33] = number_vec
    All[34] = Na
    All[35] = Nu
    with open(output_file + '.pkl', 'wb') as f:
        pickle.dump(All, f)


def main():
    typ = 'US'
    aux_file = 'configs/20_1_100_50_au_{}_k_means_2305'.format(typ)
    input_file = 'results/20_1_100_50_au_{}_k_means_2305_out'.format(typ)
    output_file = 'output/20_1_100_50_au_{}_k_means_2305_out'.format(typ)
    main_file = 'configs/20_2_30_5_k_means'
    post_process(input_file, output_file, aux_file, main_file)


if __name__ == "__main__":
    main()
