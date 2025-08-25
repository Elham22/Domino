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


"""
Evaluation pipeline for network topology generation, simulation, and post-processing.

Steps:
1. Generate a topology from the CAIDA dataset.
2. Convert topology to simulator input format.
3. Apply failure events to the topology.
4. Translate failures into the updated topology.
5. Compute metrics for the input topology.
"""

import argparse
from os.path import exists

from configs_generator import generate_configs, output_filename_det
from simulator import simulation
from process import post_process
from pycaida import make_topology, gen_xml


# === Dataset paths ===
TOPO_FULL = "datasets/full_full_geo_rel.txt"
ROUTE_PFX2AS = "datasets/routeviews-rv2-20220127-1200.pfx2as"

FILES_DIR = "files/"
XML_DIR = "xml/"
SIM_OUTPUT_DIR = "output/"


def topology_file_path(size: int, topo_type: int) -> str:
    """Return expected XML topology filename for given size and type."""
    filenames = {
        0: f"{XML_DIR}{size}_geo_rel_3.xml",
        1: f"{XML_DIR}{size}_geo_rel_h.xml",
        2: f"{XML_DIR}{size}_geo_rel_itdk.xml",
        3: f"{XML_DIR}{size}_geo_rel_u.xml",
    }
    return filenames.get(topo_type, "")


def generate_topology(size: int, topo_type: int) -> str:
    """Generate topology XML file (first run only)."""
    xml_file = topology_file_path(size, topo_type)
    if not xml_file:
        raise ValueError(f"Unknown topology type: {topo_type}")

    if exists(xml_file):
        print(f"[INFO] Topology already exists: {xml_file}")
    else:
        source_file = TOPO_FULL if topo_type in (0, 1, 2) else TOPO_UPDATED
        print(f"[INFO] Generating topology: {xml_file}")
        gen_xml(size, topo_type, source_file, xml_file)

    return xml_file


def require_topology(size: int, topo_type: int) -> str:
    """Ensure topology file exists; raise error if missing."""
    xml_file = topology_file_path(size, topo_type)
    if not exists(xml_file):
        raise FileNotFoundError(
            f"Topology file not found: {xml_file}. "
            "Run the pipeline once with --generate-topology to create it."
        )
    return xml_file


def run_pipeline(args: argparse.Namespace) -> None:
    """Run the evaluation pipeline based on user parameters."""
    if args.generate_topology:
        # First run: create topology
        topo_input = generate_topology(args.topology_size, args.topology_type)
        print(f"[INFO] Topology ready: {topo_input}")
        return
    else:
        # Subsequent runs: require existing topology
        topo_input = require_topology(args.topology_size, args.topology_type)

    if args.mode_topology:
        # Regular topology
        config_prefix = f"{args.config_dir}{args.topology_size}_{args.topology_type}_{args.mrai[0]}_{args.mrai[1]}_k_means"
        generate_configs(
            failure_type=None, divide=0, it=None, typ=None,
            pair=None, percent=None, core_size=None, num=args.topology_size, du=None,
            pfx2as=ROUTE_PFX2AS, gen_in=topo_input,
            ratio_file=None, percent_file=None,
            files_folder=FILES_DIR, output_folder=args.config_dir,
            param_1=1, param_2=0, param_3=None,
            xm1=None, xm2=None, alpha1=None, alpha2=None,
            output_file_e=None, gen_out_sim_in=config_prefix,
            tt=args.topology_type, mrai=args.mrai
        )

    elif args.mode_ixp:
        # IXP topology
        pair_suffix = "" if args.ixp_pair == 101 else f"_{args.ixp_pair}"
        config_prefix = (
            f"{args.config_dir}IXP{pair_suffix}_{args.topology_size}_{args.topology_type}_"
            f"{args.mrai[0]}_{args.mrai[1]}_{args.ixp_core}_k_means_b"
        )
        generate_configs(
            failure_type=None, divide=0, it=None, typ=None,
            pair=args.ixp_pair, percent=None, core_size=args.ixp_core,
            num=args.topology_size, du=None,
            pfx2as=ROUTE_PFX2AS, gen_in=topo_input,
            ratio_file=None, percent_file=None,
            files_folder=FILES_DIR, output_folder=args.config_dir,
            param_1=0, param_2=1, param_3=None,
            xm1=None, xm2=None, alpha1=None, alpha2=None,
            output_file_e=None, gen_out_sim_in=config_prefix,
            tt=args.topology_type, mrai=args.mrai
        )

    else:
        # Full pipeline
        pair_suffix = "" if args.ixp_pair == 101 else f"_{args.ixp_pair}"
        topo_input = ensure_topology_file(args.topology_size, args.topology_type)

        ratio_file = f"{FILES_DIR}Ratio_ex_{args.failure_region}.pkl"
        percent_file = f"{FILES_DIR}List_{args.failure_region}.pkl"

        if args.mode_ixp_events == 0:
            config_prefix = f"{args.config_dir}{args.topology_size}_{args.topology_type}_{args.mrai[0]}_{args.mrai[1]}_k_means"
        else:
            config_prefix = (
                f"{args.config_dir}IXP{pair_suffix}_{args.topology_size}_{args.topology_type}_"
                f"{args.mrai[0]}_{args.mrai[1]}_{args.ixp_core}_k_means_b"
            )

        config_event_file = output_filename_det(
            args.failure_type, 0, args.iteration, args.failure_region,
            args.ixp_pair, args.failure_percent, args.ixp_core,
            args.topology_size, args.failure_duration,
            output_folder=args.config_dir, param_3=args.mode_ixp_events,
            xm1=args.xm1, xm2=args.xm2,
            alpha1=args.alpha1, alpha2=args.alpha2,
            tt=args.topology_type, mrai=args.mrai
        )

        sim_input = f"{args.sim_out_dir}{config_event_file.split('/')[-1]}_out_{args.run_id}"
        sim_output = f"{SIM_OUTPUT_DIR}{config_event_file.split('/')[-1]}_{args.run_id}"

        if not exists(sim_output):
            if args.pipeline_mode in (0, 4):
                print("Generating configurations...")
                generate_configs(
                    args.failure_type, 0, args.iteration, args.failure_region,
                    args.ixp_pair, args.failure_percent, args.ixp_core,
                    args.topology_size, args.failure_duration,
                    pfx2as=None, gen_in=topo_input,
                    ratio_file=ratio_file, percent_file=percent_file,
                    files_folder=FILES_DIR, output_folder=args.config_dir,
                    param_1=args.mode_topology, param_2=args.mode_ixp,
                    param_3=args.mode_ixp_events,
                    xm1=args.xm1, xm2=args.xm2,
                    alpha1=args.alpha1, alpha2=args.alpha2,
                    output_file_e=config_event_file, gen_out_sim_in=config_prefix,
                    tt=args.topology_type, mrai=args.mrai
                )

            if args.pipeline_mode in (0, 1, 3):
                print("Running simulation...")
                peri = 0 if args.failure_percent == 0 else 1
                simulation(
                    f"{config_prefix}.cfg",
                    f"{config_prefix}_{args.run_id}.cfg",
                    f"{config_event_file}_e.cfg",
                    sim_input, peri
                )

            if args.pipeline_mode in (0, 1, 2):
                print("Post-processing results...")
                post_process(sim_input, sim_output,
                             aux_file=config_event_file,
                             main_file=config_prefix)



def parse_arguments() -> argparse.Namespace:
    """Parse CLI arguments with argparse for clarity."""
    parser = argparse.ArgumentParser(description="Evaluation pipeline")

    parser.add_argument("mode_topology", type=int, help="Topology mode (1 = topology, 0 = otherwise)")
    parser.add_argument("mode_ixp", type=int, help="IXP mode (1 = IXP, 0 = otherwise)")
    parser.add_argument("mode_ixp_events", type=int, help="IXP event mode")
    parser.add_argument("config_dir", type=str, help="Directory for configuration output")
    parser.add_argument("topology_size", type=int, help="Topology size")
    parser.add_argument("topology_type", type=int, help="Topology type (0=degree, 1=hierarchical, 2=ITDK, 3=updated)")
    parser.add_argument("mrai", type=int, nargs=2, help="MRAI values (two integers)")

    # Optional arguments for extended pipeline
    parser.add_argument("--pipeline-mode", type=int, default=0, help="Pipeline mode (0=all, 1=sim+post, 2=post, 3=sim, 4=configs, 5=detailed post)")
    parser.add_argument("--ixp-pair", type=int, default=101, help="IXP pair")
    parser.add_argument("--ixp-core", type=int, default=15, help="IXP core size")
    parser.add_argument("--iteration", type=int, default=1, help="Iteration number")
    parser.add_argument("--failure-region", type=str, default="US", help="Region for failure")
    parser.add_argument("--failure-percent", type=int, default=0, help="Failure scale percentage")
    parser.add_argument("--failure-duration", type=int, default=0, help="Failure duration")
    parser.add_argument("--failure-type", type=int, default=0, help="Failure type")
    parser.add_argument("--sim-out-dir", type=str, default="results/", help="Simulation output directory")
    parser.add_argument("--xm1", type=int, default=1, help="Failure scale parameter")
    parser.add_argument("--xm2", type=int, default=1, help="Revival scale parameter")
    parser.add_argument("--alpha1", type=float, default=1.0, help="Failure shape parameter")
    parser.add_argument("--alpha2", type=float, default=1.0, help="Revival shape parameter")
    parser.add_argument("--run-id", type=str, default="0", help="Run identifier")

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_arguments()
    run_pipeline(args)
