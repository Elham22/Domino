from argparse import ArgumentParser


def parse_args():
    parser = ArgumentParser(
        description="PyCAIDA. A command line tool to create network topologies"
                    "based on the CAIDA dataset. The goal is to enable rapid "
                    "prototyping of simulations of inter-domain routing with "
                    "satellite constellations."
    )

    # Subparsers
    sub = parser.add_subparsers(help="Possible actions.", dest="command")

    numberOfASesPerTier_parser = sub.add_parser("tiers", help= "find tiers, and ASes in each Tier")

    isd_parser = sub.add_parser("isd", help = "Parse and create ISDs")

    parse_parser = sub.add_parser("parse", help="Parse and save an XML topology"
                                                "from a CAIDA dataset file.")
    ann_parser = sub.add_parser("annotate", help="Annotate an existing XML "
                                                 "topology with geographic "
                                                 "information.")
    delay_parser = sub.add_parser("delay", help="Change the delays in the "
                                                "topology.")
    tree_parser = sub.add_parser("subtree", help="Keep only nodes in a subtree."
                                                 " The subtree is specified by "
                                                 "root nodes.")
    sat_parser = sub.add_parser("satellite", help="Add satellite peering links"
                                                  "between the top level "
                                                  "ASes.")
    fluct_parser = sub.add_parser("fluctuate", help="Add fluctuations to "
                                                    "satellite links.")


    numberOfASesPerTier_parser.add_argument("CAIDA", type=str,
                              help="CAIDA AS-relationship file.")

    isd_parser.add_argument("CAIDA", type=str,
                              help="CAIDA AS-relationship file.")
    
    isd_parser.add_argument("CORE", type=str,
                              help="CORE TOPOLOGY")
    # Parse CAIDA parser
    parse_parser.add_argument("CAIDA", type=str,
                              help="CAIDA AS-relationship file.")
    parse_parser.add_argument("OUT", type=str,
                              help="File on which to save the topology")
    parse_parser.add_argument("NODE_NUMBER", type=int,
                              help="number of nodes")
    # Annotate parser
    ann_parser.add_argument("XML", type=str, help="XML topology file.")
    ann_parser.add_argument("GEO", type=str,
                            help="txt File with CAIDA geographic relationships "
                                 "annotations.")
    ann_parser.add_argument("LOC", type=str, help="CAIDA file with"
                                                  "name-location mapping.")
    ann_parser.add_argument("-r", "--remove", action='store_true',
                            help="Remove the edges that are not annotated.")

    ann_parser.add_argument("-o", "--out", type=str,
                            help="File on which to save the topology. If not "
                                 "specified, the topology will overwrite the "
                                 "input file")
    # Delay parser
    delay_parser.add_argument("XML", type=str, help="XML topology file.")
    delay_parser.add_argument("-o", "--out", type=str,
                              help="File on which to save the topology. If not "
                                   "specified, the topology will overwrite the "
                                   "input file")
    delay_parser.add_argument("-c", "--constant", type=float,
                              help="Constant delay for all edges.")
    delay_parser.add_argument("-g", "--geo", action="store_true",
                              help="Delay based on geographic distance. The "
                                   "nodes must have a latitude-longitude "
                                   "attribute.")
    delay_parser.add_argument("--specific_delay", type=float, default=0.1,
                              help="Specific delay of the links. Can be "
                                   "specified in addition to `--geo`. Defaults "
                                   "to 0.1 ms/km")
    delay_parser.add_argument("-r", "--random", nargs=2, type=float,
                              metavar=("DMIN", "DMAX"),
                              help="Randomize the delay. Takes two arguments "
                                   "dmin and dmax. The dealy is then uniformly "
                                   "sampled in the range [dmin, dmax).")
    # Subtree parser
    tree_parser.add_argument("XML", type=str, help="XML topology file.")
    tree_parser.add_argument("-o", "--out", type=str,
                             help="File on which to save the topology. If not "
                                  "specified, the topology will overwrite the "
                                  "input file")
    tree_parser.add_argument("-n", "--nodes", type=str,
                             help="Pointer to a list of nodes from which to "
                                  "start creating the subtree.")
    tree_parser.add_argument("-m", "--manual", type=int, nargs='+',
                             help="Same as `--nodes`, but the as numbers of the"
                                  " nodes are passed as command line args.")
    tree_parser.add_argument("-r", "--random", type=int, metavar="N-NODES",
                             help="The number of randomly selected nodes to be"
                                  " used as roots for the subtree.")
    tree_parser.add_argument("-rm", "--remove_stubs", action="store_true",
                             help="Remove the stubs from the graph.")
    tree_parser.add_argument("--connected", action="store_true",
                             help="Return only the largest connected component")
    # Sat parser
    sat_parser.add_argument("XML", type=str, help="XML topology file.")
    sat_parser.add_argument("-o", "--out", type=str,
                            help="File on which to save the topology. If not "
                                 "specified, the topology will overwrite the "
                                 "input file")
    sat_parser.add_argument("-s", "--sat", type=int, nargs="+",
                            help="The nodes to connect with satellite links.")
    sat_parser.add_argument("-d", "--delay", type=int,
                            help="Constant delay for satellite links.")
    sat_parser.add_argument("-r", "--random", nargs=2, type=float,
                            metavar=("DMIN", "DMAX"),
                            help="Randomize the delay. Takes two arguments "
                                 "dmin and dmax. The dealy is then uniformly "
                                 "sampled in the range [dmin, dmax).")
    sat_parser.add_argument("-c", "--connectivity", nargs=3, type=int,
                            metavar=("CMIN", "CMAX", "NEVENTS"),
                            help="Randomize the conectivity. Takes three "
                                 "arguments. The events are distributed "
                                 "uniformly in the range [CMIN, CMAX).")
    # Fluctuations parser
    fluct_parser.add_argument("XML", type=str, help="XML topology file.")
    fluct_parser.add_argument("-o", "--out", type=str,
                              help="File on which to save the topology. If not "
                                   "specified, the topology will overwrite the "
                                   "input file")
    fluct_parser.add_argument("-p", "--percentage", type=float,
                              help="Percentage of links to fluctuate.")

    fluct_parser.add_argument("-c", "--connectivity", nargs=3, type=int,
                              metavar=("CMIN", "CMAX", "NEVENTS"),
                              help="Randomize the conectivity. Takes three "
                                   "arguments. The events are distributed "
                                   "uniformly in the range [CMIN, CMAX).")
    # Parse the arguments

    args = parser.parse_args()
    return args


def parse_node_list(listfile):
    """Parse list of nodes."""
    with open(listfile, 'r') as ls:
        lines = ls.readlines()

    nodes = []
    for line in lines:
        nodes.append(int(line))
    return nodes
